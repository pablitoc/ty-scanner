"""OBD2 through an ELM327 adapter, for a 2000 Toyota Echo (1NZ-FE) or any 1996+ OBD2 car.

The ELM327 does the protocol work (the Echo speaks ISO 9141-2 on pin 7 [confirm on the car with
ATDPN]); this module sends it text commands and decodes the standard replies (SAE J1979).

Ports:
    auto                    find a USB or Bluetooth ELM327 among the serial ports
    COM5, /dev/ttyUSB0      a USB or Bluetooth (serial port profile) adapter
    tcp:192.168.0.10:35000  a Wi-Fi ELM327 (that address is the usual factory default)
    DEMO                    a simulated Echo, no adapter needed
"""

import math
import random
import socket
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # DEMO and tcp: still work without pyserial
    serial = None
    list_ports = None


class ObdError(Exception):
    pass


# --- parameters (SAE J1979 mode 01) ------------------------------------------------

def _f(c):
    return c * 9 / 5 + 32


class Pid:
    def __init__(self, pid, label, nbytes, decode, key):
        self.pid, self.label, self.nbytes, self.decode, self.key = pid, label, nbytes, decode, key


FUEL_STATUS = {1: "open loop (cold)", 2: "closed loop", 4: "open loop (load/decel)",
               8: "open loop (fault)", 16: "closed loop (sensor fault)"}

PIDS = [
    Pid(0x03, "Fuel system status", 2, lambda d: FUEL_STATUS.get(d[0], f"0x{d[0]:02X}"), "fuel_status"),
    Pid(0x04, "Engine load (%)", 1, lambda d: round(d[0] * 100 / 255, 1), "load"),
    Pid(0x05, "Coolant temp (°F)", 1, lambda d: round(_f(d[0] - 40)), "ect"),
    Pid(0x06, "Short-term fuel trim (%)", 1, lambda d: round((d[0] - 128) * 100 / 128, 1), "stft"),
    Pid(0x07, "Long-term fuel trim (%)", 1, lambda d: round((d[0] - 128) * 100 / 128, 1), "ltft"),
    Pid(0x0B, "MAP (kPa)", 1, lambda d: d[0], "map"),
    Pid(0x0C, "Engine speed (rpm)", 2, lambda d: round((d[0] * 256 + d[1]) / 4), "rpm"),
    Pid(0x0D, "Vehicle speed (mph)", 1, lambda d: round(d[0] * 0.621371, 1), "mph"),
    Pid(0x0E, "Timing advance (deg)", 1, lambda d: d[0] / 2 - 64, "timing"),
    Pid(0x0F, "Intake air temp (°F)", 1, lambda d: round(_f(d[0] - 40)), "iat"),
    Pid(0x10, "MAF (g/s)", 2, lambda d: round((d[0] * 256 + d[1]) / 100, 2), "maf"),
    Pid(0x11, "Throttle position (%)", 1, lambda d: round(d[0] * 100 / 255, 1), "tps"),
    Pid(0x14, "Upstream O2 B1S1 (V)", 2, lambda d: round(d[0] / 200, 3), "o2_up"),
    Pid(0x15, "Downstream O2 B1S2 (V)", 2, lambda d: round(d[0] / 200, 3), "o2_down"),
    Pid(0x1F, "Run time since start (s)", 2, lambda d: d[0] * 256 + d[1], "runtime"),
    Pid(0x21, "Distance with MIL on (mi)", 2, lambda d: round((d[0] * 256 + d[1]) * 0.621371), "mil_dist"),
    Pid(0x24, "Upstream A/F sensor (lambda)", 4, lambda d: round((d[0] * 256 + d[1]) * 2 / 65536, 3), "lambda_up"),
    Pid(0x2F, "Fuel level (%)", 1, lambda d: round(d[0] * 100 / 255, 1), "fuel_level"),
    Pid(0x30, "Warm-ups since codes cleared", 1, lambda d: d[0], "warmups"),
    Pid(0x31, "Distance since codes cleared (mi)", 2, lambda d: round((d[0] * 256 + d[1]) * 0.621371), "clr_dist"),
    Pid(0x33, "Barometric pressure (kPa)", 1, lambda d: d[0], "baro"),
    Pid(0x42, "Control module voltage (V)", 2, lambda d: round((d[0] * 256 + d[1]) / 1000, 2), "ecu_v"),
]
PIDS_BY_ID = {p.pid: p for p in PIDS}

# Logged every row; the rest of what the car supports takes turns, a couple per row.
FAST = [0x0C, 0x0D, 0x10, 0x11, 0x14, 0x06, 0x04]
SLOW = [0x03, 0x05, 0x07, 0x0E, 0x0F, 0x15, 0x0B, 0x24, 0x2F, 0x33, 0x42]

# --- readiness monitors (mode 01 PID 01) -------------------------------------------

CONTINUOUS = ["Misfire", "Fuel system", "Comprehensive components"]
NON_CONTINUOUS = ["Catalyst", "Heated catalyst", "EVAP system", "Secondary air", "A/C refrigerant",
                  "O2 sensor", "O2 sensor heater", "EGR system"]


def decode_status(d):
    """Mode 01 PID 01: MIL, stored-code count, and each monitor's supported/complete state."""
    a, b, c, e = d[0], d[1], d[2], d[3]
    monitors = []
    for i, name in enumerate(CONTINUOUS):
        if b & (1 << i):
            monitors.append((name, not (b & (1 << (i + 4)))))
    for i, name in enumerate(NON_CONTINUOUS):
        if c & (1 << i):
            monitors.append((name, not (e & (1 << i))))
    return {"mil": bool(a & 0x80), "code_count": a & 0x7F, "monitors": monitors}


def smog_verdict(status, stored_codes, allowed_incomplete):
    """What a plug-in (OBD) smog test looks at. Returns (likely_pass, reasons)."""
    reasons = []
    if status["mil"]:
        reasons.append("Check-engine light is commanded ON")
    if stored_codes:
        reasons.append(f"{len(stored_codes)} stored fault code(s): {', '.join(stored_codes)}")
    incomplete = [n for n, done in status["monitors"] if not done and n not in CONTINUOUS]
    if len(incomplete) > allowed_incomplete:
        reasons.append(f"{len(incomplete)} monitors not ready ({', '.join(incomplete)}); "
                       f"the test allows {allowed_incomplete}")
    return not reasons, reasons, incomplete


# --- fault codes -------------------------------------------------------------------

DTC_TEXT = {
    # Generic SAE text for the codes most often seen on a 1NZ-FE. Toyota-specific meanings and
    # causes are in the factory repair manual; check there before replacing parts.
    "P0100": "MAF sensor circuit", "P0101": "MAF sensor range/performance",
    "P0110": "Intake air temp sensor circuit", "P0115": "Coolant temp sensor circuit",
    "P0116": "Coolant temp sensor range/performance", "P0120": "Throttle position sensor circuit",
    "P0125": "Coolant temp too low for closed-loop fuel", "P0130": "Upstream O2 sensor circuit",
    "P0133": "Upstream O2 sensor slow response", "P0135": "Upstream O2 sensor heater circuit",
    "P0136": "Downstream O2 sensor circuit", "P0141": "Downstream O2 sensor heater circuit",
    "P0171": "System too lean", "P0172": "System too rich",
    "P0300": "Random/multiple cylinder misfire", "P0301": "Cylinder 1 misfire",
    "P0302": "Cylinder 2 misfire", "P0303": "Cylinder 3 misfire", "P0304": "Cylinder 4 misfire",
    "P0325": "Knock sensor circuit", "P0335": "Crankshaft position sensor circuit",
    "P0340": "Camshaft position sensor circuit", "P0420": "Catalyst efficiency below threshold",
    "P0440": "EVAP system malfunction", "P0441": "EVAP incorrect purge flow",
    "P0446": "EVAP vent control", "P0450": "EVAP pressure sensor", "P0500": "Vehicle speed sensor",
    "P0505": "Idle control system", "P1349": "VVT system (Toyota)", "P1656": "OCV (VVT oil control valve) circuit (Toyota)",
}


def decode_dtcs(lines, mode_reply):
    """Codes from mode 03/07 reply lines. Each line is '43' then pairs of code bytes, 0000 = padding."""
    codes = []
    for line in lines:
        if not line.startswith(mode_reply):
            continue
        body = line[len(mode_reply):]
        if len(body) % 4 == 2:  # CAN-style count byte; not used by ISO 9141, harmless to drop
            body = body[2:]
        for i in range(0, len(body) - 3, 4):
            v = int(body[i:i + 4], 16)
            if v == 0:
                continue
            code = "PCBU"[v >> 14] + str((v >> 12) & 3) + f"{v & 0xFFF:03X}"
            if code not in codes:
                codes.append(code)
    return codes


def describe_dtc(code):
    return DTC_TEXT.get(code, "see the factory repair manual")


# --- transports --------------------------------------------------------------------

class SerialTransport:
    def __init__(self, port, baud):
        if serial is None:
            raise ObdError("pyserial is not installed: pip install -r pc/requirements.txt")
        self.s = serial.Serial(port, baud, timeout=0.1)

    def write(self, data):
        self.s.write(data)

    def read(self):
        return self.s.read(256)

    def close(self):
        self.s.close()


class TcpTransport:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=5)
        self.s.settimeout(0.1)

    def write(self, data):
        self.s.sendall(data)

    def read(self):
        try:
            return self.s.recv(256)
        except socket.timeout:
            return b""

    def close(self):
        self.s.close()


class DemoTransport:
    """A pretend ELM327 on a warm 2000 Echo: idles, then drives around."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.out = b""
        self.codes = ["P0420"]

    SUPPORTED = {0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x13, 0x14, 0x15,
                 0x1C, 0x21, 0x2F, 0x30, 0x31, 0x33}

    def _state(self):
        t = time.monotonic() - self.t0
        mph = max(0.0, 35 + 25 * math.sin(t / 20)) if t > 10 else 0.0
        rpm = 750 + mph * 45 + random.uniform(-15, 15)
        tps = 0 if mph == 0 else 12 + 8 * math.sin(t / 7)
        maf = 2.4 + rpm / 1000 * 1.1 + tps * 0.25
        o2 = 0.45 + 0.4 * math.sin(t * 4)
        return t, mph, rpm, tps, maf, o2

    def _reply(self, cmd):
        cmd = cmd.upper().replace(" ", "")
        if cmd.startswith("AT"):
            if cmd == "ATZ" or cmd == "ATI":
                return "ELM327 v1.5"
            if cmd == "ATRV":
                return "14.1V"
            if cmd == "ATDPN":
                return "A3"
            return "OK"
        t, mph, rpm, tps, maf, o2 = self._state()
        if cmd in ("0100", "0120"):
            base = int(cmd[2:], 16)
            have = self.SUPPORTED | ({0x20} if base == 0 else set())
            bits = sum(1 << (31 - (p - base - 1)) for p in have if base < p <= base + 32)
            return f"41{base:02X}{bits:08X}"
        if cmd == "0101":
            mil = 0x81 if self.codes else 0x00
            return f"4101{mil:02X}076504"  # catalyst, EVAP, O2, O2 heater; EVAP not ready
        if cmd == "03":
            return "43" + "".join(f"{int(c[1:], 16):04X}" for c in self.codes).ljust(12, "0")
        if cmd == "07":
            return "47000000000000"
        if cmd == "04":
            self.codes = []
            return "44"
        if cmd == "0902":
            return "NO DATA"
        if not cmd.startswith("01") or len(cmd) != 4:
            return "?"
        pid = int(cmd[2:], 16)
        raw = {
            0x03: [2, 0], 0x04: [int(20 + tps * 1.5)], 0x05: [90 + 40], 0x06: [128 + random.randint(-6, 6)],
            0x07: [131], 0x0C: list(divmod(int(rpm * 4), 256)), 0x0D: [int(mph / 0.621371)],
            0x0E: [int((12 + tps / 3 + 64) * 2)], 0x0F: [30 + 40], 0x10: list(divmod(int(maf * 100), 256)),
            0x11: [int(tps * 255 / 100)], 0x14: [int(o2 * 200), 0x80], 0x15: [150, 0xFF],
            0x1C: [0x01], 0x21: [0, 0], 0x2F: [140], 0x30: [12], 0x31: [0, 200], 0x33: [100],
        }.get(pid)
        if raw is None:
            return "NO DATA"
        return f"41{pid:02X}" + "".join(f"{b:02X}" for b in raw)

    def write(self, data):
        for cmd in data.decode().split("\r"):
            if cmd.strip():
                self.out += (self._reply(cmd.strip()) + "\r\r>").encode()

    def read(self):
        time.sleep(0.02)
        out, self.out = self.out, b""
        return out

    def close(self):
        pass


# --- the link ----------------------------------------------------------------------

BAUDS = [38400, 115200, 9600, 230400, 500000]
PORT_HINTS = ("elm", "obd", "ch340", "ftdi", "cp210", "usb serial", "usb-serial", "bluetooth", "pl2303")


class Elm:
    def __init__(self, transport, on_info=print):
        self.t = transport
        self.info = on_info
        self.supported = set()
        self.protocol = None

    # Raw command: returns the reply lines without spaces, prompt and echo.
    def cmd(self, text, timeout=5.0):
        self.t.write((text + "\r").encode())
        buf = b""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            buf += self.t.read()
            if b">" in buf:
                break
        else:
            raise ObdError(f"no prompt after '{text}' (got {buf!r})")
        lines = []
        for raw in buf.decode(errors="replace").replace("\n", "\r").split("\r"):
            line = raw.replace(" ", "").replace(">", "").strip().upper()
            if not line or line == text.replace(" ", "").upper() or line.startswith("SEARCHING"):
                continue
            lines.append(line)
        return lines

    def setup(self):
        self.t.write(b"ATZ\r")
        buf, end = b"", time.monotonic() + 3
        while b">" not in buf and time.monotonic() < end:
            buf += self.t.read()
        ident = " ".join(x.strip() for x in buf.decode(errors="replace").replace(">", "").splitlines()
                         if x.strip() and x.strip().upper() != "ATZ")
        if "ELM" not in ident and "OBD" not in ident and "STN" not in ident:
            raise ObdError(f"that port did not answer like an ELM327 (got '{ident}')")
        for c in ("ATE0", "ATL0", "ATS1", "ATH0", "ATAT1", "ATSP0"):
            self.cmd(c)
        self.info(f"Adapter: {ident}")
        reply = self.cmd("0100", timeout=15)  # the first request makes it search for the car's protocol
        if not any(line.startswith("4100") for line in reply):
            raise ObdError(f"the car did not answer (got {' '.join(reply) or 'nothing'}). "
                           "Key ON? Adapter fully seated in the plug under the dash?")
        self.protocol = " ".join(self.cmd("ATDPN"))
        self._read_supported(reply)
        self.info(f"Car is talking. Protocol {self.protocol} ({PROTOCOLS.get(self.protocol.lstrip('A'), '?')}), "
                  f"battery {self.battery()}")
        return self

    def _read_supported(self, first):
        base, lines = 0x00, first
        while True:
            data = self._data(lines, 0x41, base)
            if not data:
                break
            bits = int.from_bytes(bytes(data[:4]), "big")
            for i in range(32):
                if bits & (1 << (31 - i)):
                    self.supported.add(base + i + 1)
            if base + 0x20 not in self.supported or base >= 0xC0:
                break
            base += 0x20
            lines = self.cmd(f"01{base:02X}")

    @staticmethod
    def _data(lines, mode_reply, pid):
        head = f"{mode_reply:02X}{pid:02X}"
        for line in lines:
            if line.startswith(head):
                try:
                    return list(bytes.fromhex(line[len(head):]))
                except ValueError:
                    return None
        return None

    def battery(self):
        return " ".join(self.cmd("ATRV"))

    def read_pid(self, pid):
        """Decoded value, or None if the car gave no answer."""
        data = self._data(self.cmd(f"01{pid:02X}"), 0x41, pid)
        p = PIDS_BY_ID.get(pid)
        if data is None or p is None or len(data) < p.nbytes:
            return None
        return p.decode(data)

    def status(self):
        data = self._data(self.cmd("0101"), 0x41, 0x01)
        if not data or len(data) < 4:
            raise ObdError("the car did not return its monitor status (mode 01 PID 01)")
        return decode_status(data)

    def stored_codes(self):
        return decode_dtcs(self.cmd("03"), "43")

    def pending_codes(self):
        return decode_dtcs(self.cmd("07"), "47")

    def freeze_frame(self):
        """Values the computer saved when the code in its freeze frame was set (mode 02, frame 0)."""
        out = {}
        trigger = self._data(self.cmd("020200"), 0x42, 0x02)
        if trigger and len(trigger) >= 3:
            out["trigger"] = decode_dtcs(["43" + bytes(trigger[1:3]).hex().upper()], "43")
        for pid in [0x03, 0x04, 0x05, 0x06, 0x07, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11]:
            if pid not in self.supported:
                continue
            data = self._data(self.cmd(f"02{pid:02X}00"), 0x42, pid)
            if data and len(data) > 1:
                out[PIDS_BY_ID[pid].label] = PIDS_BY_ID[pid].decode(data[1:])
        return out

    def clear_codes(self):
        return any(line.startswith("44") for line in self.cmd("04", timeout=10))

    def close(self):
        try:
            self.t.close()
        except OSError:
            pass


PROTOCOLS = {"1": "SAE J1850 PWM", "2": "SAE J1850 VPW", "3": "ISO 9141-2", "4": "ISO 14230-4 KWP 5-baud",
             "5": "ISO 14230-4 KWP fast", "6": "CAN 11-bit 500k", "7": "CAN 29-bit 500k",
             "8": "CAN 11-bit 250k", "9": "CAN 29-bit 250k"}


def open_link(port, on_info=print):
    if port.upper() == "DEMO":
        return Elm(DemoTransport(), on_info).setup()
    if port.lower().startswith("tcp:"):
        _, host, tcp_port = port.split(":")
        return Elm(TcpTransport(host, int(tcp_port)), on_info).setup()
    if serial is None:
        raise ObdError("pyserial is not installed: pip install -r pc/requirements.txt")
    candidates = [port] if port != "auto" else find_ports()
    if not candidates:
        raise ObdError("no serial ports found. Is the adapter plugged in (or paired, for Bluetooth)?")
    last = None
    for dev in candidates:
        for baud in BAUDS:
            try:
                elm = Elm(SerialTransport(dev, baud), on_info)
            except (OSError, serial.SerialException) as e:
                last = e
                break
            try:
                elm.cmd("", timeout=0.5)
            except ObdError:
                pass
            try:
                elm.cmd("ATZ", timeout=2)
                on_info(f"ELM327 found on {dev} at {baud} baud")
                return elm.setup()
            except ObdError as e:
                last = e
                elm.close()
                if "did not answer like" not in str(e) and "no prompt" not in str(e):
                    raise
    raise ObdError(f"no ELM327 answered on {', '.join(candidates)} ({last})")


def find_ports():
    ports = list(list_ports.comports())
    hinted = [p.device for p in ports if any(h in f"{p.description} {p.manufacturer}".lower() for h in PORT_HINTS)]
    return hinted + [p.device for p in ports if p.device not in hinted]
