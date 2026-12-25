"""Stepper box host driver (cmc stepper box, firmware 0.5, USB): the same code on the instrument and on its digital
twin (rvzingle cad/twin, rvz_twin). The transport is a serial port (the real box, or the twin's pty) or any object
with query(line) -> reply, sleep(dt) and close() (the twin's TwinTransport runs on virtual time).

Protocol: firmware 0.5 USB text console (cmc okf/hardware/stepper-box.md): ID, MOVE m n, STOP [m], POS, SETPOS m n,
SPEED m v, STATUS, CLEAR. Replies are one line: OK, ERR n, P ..., S ....

MotorAxis adds what the firmware does not do:
- backlash-aware moves: every move ends in the same direction (approach), with an overshoot larger than the lash;
- soft limits in half-steps from the reference position;
- a refusal to move a DOUBTFUL axis until it is referenced (SETPOS) or explicitly allowed.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass


class MotorError(RuntimeError):
    pass


class SerialTransport:
    """a box on a serial port (real /dev/tty.usbmodem*, or the twin's pty)"""

    def __init__(self, port, timeout=1.0):
        import serial

        self.ser = serial.Serial(port, 115200, timeout=timeout)
        self.ser.reset_input_buffer()

    def query(self, line: str) -> str:
        self.ser.write((line.strip() + "\n").encode())
        rep = self.ser.readline().decode(errors="replace").strip()
        if not rep:
            raise MotorError(f"no reply to {line!r}")
        return rep

    def sleep(self, dt):
        time.sleep(dt)

    def close(self):
        self.ser.close()


@dataclass
class BoxStatus:
    status: int
    error: int
    active: int
    waiting: int
    doubtful: int
    supply_mv: int

    @property
    def busy(self):
        return bool(self.active or self.waiting)


class StepperBox:
    NM = 12

    def __init__(self, transport):
        self.t = transport
        ident = self.t.query("ID")
        if not ident.startswith("cmc-stepper-box"):
            raise MotorError(f"not a stepper box: {ident!r}")
        self.firmware = ident.split()[-1]

    def _ok(self, line):
        rep = self.t.query(line)
        if rep != "OK":
            raise MotorError(f"{line!r} -> {rep!r}")

    ERRORS = {
        1: "argument",
        2: "busy",
        3: "supply",
        4: "queue full",
        5: "register",
        6: "shift chain",
        7: "stall",
        8: "supply lost",
        9: "flash",
    }

    def move(self, motor, half_steps, check=True):
        """queue a relative move. 'OK' only means accepted into the queue: the firmware applies it at the next tick
        and refuses it there (BUSY) if that motor is not at rest, so the error register is checked afterwards."""
        if half_steps:
            self._ok(f"MOVE {motor} {int(half_steps)}")
            if check:
                self.t.sleep(0.002)
                self.check()

    def check(self):
        st = self.status()
        if st.error:
            self.clear()
            raise MotorError(f"box error {st.error} ({self.ERRORS.get(st.error, '?')})")
        return st

    def stop(self, motor=None):
        self._ok("STOP" if motor is None else f"STOP {motor}")

    def setpos(self, motor, value):
        self._ok(f"SETPOS {motor} {int(value)}")

    def speed(self, motor, hs_per_s):
        self._ok(f"SPEED {motor} {int(hs_per_s)}")

    def clear(self):
        self._ok("CLEAR")

    def positions(self):
        rep = self.t.query("POS")
        if not rep.startswith("P"):
            raise MotorError(f"POS -> {rep!r}")
        return [int(x) for x in rep.split()[1:]]

    def status(self) -> BoxStatus:
        rep = self.t.query("STATUS")
        kv = dict(re.findall(r"(\w+)=(\S+)", rep))
        if not kv:
            raise MotorError(f"STATUS -> {rep!r}")
        return BoxStatus(
            int(kv["status"], 16),
            int(kv["error"]),
            int(kv["active"], 16),
            int(kv["waiting"], 16),
            int(kv["doubtful"], 16),
            int(kv["supply_mV"]),
        )

    def wait(self, timeout=120.0, poll=0.05):
        t = 0.0
        while t < timeout:
            st = self.check()
            if not st.busy:
                self.t.sleep(0.03)  # the 20 ms hold after the last step
                return st
            self.t.sleep(poll)
            t += poll
        raise MotorError("box still moving after timeout")


@dataclass
class MotorAxis:
    """one named axis. approach = +1: every move ends with a positive run of at least `overshoot` half-steps"""

    name: str
    box: StepperBox
    motor: int
    approach: int = +1
    overshoot: int = 120  # raised by the alignment when it measures more lash on this axis
    lash_hs: float | None = None  # lash measured by a forward / backward scan (None: not yet)
    speed_hs_s: int = 400  # firmware default; lowered for a stiff axis
    lo: int = -40000
    hi: int = 40000
    allow_doubtful: bool = False
    _preloaded: bool = False  # the lash is taken up in the approach direction (after our own move)

    def position(self):
        return self.box.positions()[self.motor - 1]

    def doubtful(self):
        return bool(self.box.status().doubtful >> (self.motor - 1) & 1)

    def reference(self, value=0):
        """declare the current position (clears DOUBTFUL)"""
        self.box.setpos(self.motor, value)
        self.box.t.sleep(0.01)  # requests are applied at the next 250 us tick

    def move_to(self, target, wait=True):
        """backlash-aware absolute move (half-steps)"""
        if not self.allow_doubtful and self.doubtful():
            raise MotorError(f"{self.name}: position DOUBTFUL; reference it first")
        target = int(target)
        if not (self.lo <= target <= self.hi):
            raise MotorError(f"{self.name}: {target} outside soft limits [{self.lo}, {self.hi}]")
        cur = self.position()
        d = target - cur
        if d == 0:
            return target
        if d * self.approach > 0 and self._preloaded:
            # the last move ended in the approach direction, so the lash is already taken up: one straight run
            self.box.move(self.motor, d)
        else:
            # two legs: past the target against the approach, then back in the approach direction. The firmware
            # refuses a MOVE for a motor that is not at rest, so the first leg has to finish first.
            self.box.move(self.motor, d - self.approach * self.overshoot)
            self.box.wait()
            self.box.move(self.motor, self.approach * self.overshoot)
        self._preloaded = True
        if wait:
            self.box.wait()
        return target

    def move_by(self, d, wait=True):
        return self.move_to(self.position() + int(d), wait)

    def set_speed(self, hs_per_s):
        """step rate of this motor: lower is more torque (a 28BYJ-48 loses steps on stiff, old grease when fast)"""
        self.box.speed(self.motor, int(hs_per_s))
        self.speed_hs_s = int(hs_per_s)

    def raw_move(self, d, wait=True):
        """a plain relative move, no anti-backlash detour (forward / backward scans that measure the lash).
        Afterwards the lash is preloaded only if the move ran in the approach direction."""
        if not self.allow_doubtful and self.doubtful():
            raise MotorError(f"{self.name}: position DOUBTFUL; reference it first")
        d = int(d)
        t = self.position() + d
        if not (self.lo <= t <= self.hi):
            raise MotorError(f"{self.name}: {t} outside soft limits [{self.lo}, {self.hi}]")
        if d:
            self.box.move(self.motor, d)
            self._preloaded = d * self.approach > 0
            if wait:
                self.box.wait()
        return t


def axes_from_map(boxes: dict, axis_map: dict, **kw):
    """MotorAxis per entry of an axis map {name: {"box": id, "motor": n}} (the instrument profile)"""
    return {k: MotorAxis(k, boxes[v["box"]], v["motor"], **kw) for k, v in axis_map.items()}
