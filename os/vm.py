"""Drives a QEMU machine (keyboard, mouse, screenshots) over QMP, for the tests."""

import atexit
import json
import os
import socket
import subprocess
import time

# US layout: character -> (QEMU physical key, shift)
KEYS = {" ": ("spc", False), "\n": ("ret", False)}
PUNCTUATION = [
    "minus",
    "equal",
    "bracket_left",
    "bracket_right",
    "backslash",
    "semicolon",
    "apostrophe",
    "grave_accent",
    "comma",
    "dot",
    "slash",
]
for shift, characters in (
    (False, "1234567890qwertyuiopasdfghjklzxcvbnm-=[]\\;'`,./"),
    (True, '!@#$%^&*()QWERTYUIOPASDFGHJKLZXCVBNM_+{}|:"~<>?'),
):
    for character, key in zip(characters, [*"1234567890qwertyuiopasdfghjklzxcvbnm", *PUNCTUATION]):
        KEYS[character] = (key, shift)


class VM:
    def __init__(self, image, snapshot=False, extra=()):
        """`snapshot` leaves the image file untouched; `extra` holds more QEMU arguments."""
        control, self.serial = f"/tmp/qmp{os.getpid()}", f"/tmp/serial{os.getpid()}.txt"
        drive = f"format=raw,file={image},if=ide,cache=writeback" + (",snapshot=on" if snapshot else "")
        self.process = subprocess.Popen(
            [
                "qemu-system-x86_64",
                "-m",
                "128",
                "-cpu",
                "max",
                "-accel",
                "tcg,thread=multi",
                "-display",
                "none",
                "-serial",
                f"file:{self.serial}",
                "-drive",
                drive,
                "-qmp",
                f"unix:{control},server=on,wait=off",
                "-rtc",
                "base=localtime",
                *extra,
            ]
        )
        atexit.register(self.process.kill)  # a test that fails must not leave a machine behind
        for _ in range(100):
            try:
                self.socket = socket.socket(socket.AF_UNIX)
                self.socket.connect(control)
                break
            except OSError:
                time.sleep(0.05)
        self.stream = self.socket.makefile("rw")
        self.stream.readline()
        self.cmd("qmp_capabilities")
        self.x, self.y = 640, 360

    def cmd(self, name, **arguments):
        self.stream.write(json.dumps({"execute": name, "arguments": arguments}) + "\n")
        self.stream.flush()
        while True:
            answer = json.loads(self.stream.readline())
            if "return" in answer:
                return answer["return"]
            if "error" in answer:
                raise RuntimeError(answer["error"])

    def send(self, *events):
        self.cmd("input-send-event", events=list(events))

    # ---------------------------------------------------------------- keyboard

    def key(self, key, down):
        self.send({"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": key}}})

    def press(self, key, modifiers=(), hold=0.03):
        for m in modifiers:
            self.key(m, True)
        self.key(key, True)
        time.sleep(hold)
        self.key(key, False)
        for m in modifiers:
            self.key(m, False)

    def type(self, text, delay=0.05):
        for character in text:
            key, shift = KEYS[character]
            self.press(key, ["shift"] if shift else [])
            time.sleep(delay)

    # ---------------------------------------------------------------- mouse

    def button(self, down, name="left"):
        self.send({"type": "btn", "data": {"down": bool(down), "button": name}})

    def slide(self, dx, dy):
        self.send(
            {"type": "rel", "data": {"axis": "x", "value": dx}}, {"type": "rel", "data": {"axis": "y", "value": dy}}
        )

    def move(self, x, y, duration=0.45):
        x0, y0 = self.x, self.y
        steps = max(1, int(duration * 45), int(max(abs(x - x0), abs(y - y0)) / 100) + 1)
        for i in range(1, steps + 1):
            u = i / steps
            u = u * u * (3 - 2 * u)
            nx, ny = round(x0 + (x - x0) * u), round(y0 + (y - y0) * u)
            if (nx, ny) != (self.x, self.y):
                self.slide(nx - self.x, ny - self.y)
                self.x, self.y = nx, ny
            time.sleep(duration / steps)

    def click(self, x, y, duration=0.45):
        self.move(x, y, duration)
        time.sleep(0.08)
        self.button(True)
        time.sleep(0.07)
        self.button(False)
        time.sleep(0.08)

    def home(self):
        """Pushes the cursor into the top left corner, where its position is certain."""
        for _ in range(16):
            self.slide(-120, -120)
            time.sleep(0.02)
        self.x = self.y = 0

    # ---------------------------------------------------------------- observation

    def shot(self, path):
        self.cmd("screendump", filename=path)

    def log(self):
        with open(self.serial, errors="replace") as f:
            return f.read()

    def wait(self, text, seconds=60):
        for _ in range(int(seconds * 10)):
            if text in self.log():
                return True
            time.sleep(0.1)
        return False

    def crashed(self):
        return "CRASH" in self.log() or self.process.poll() is not None

    def quit(self):
        try:
            self.cmd("quit")
        except (OSError, ValueError):
            pass  # QEMU may close the connection before answering
        self.process.wait()


class Gdb:
    """Just enough of the GDB protocol to write to memory despite the protections."""

    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.connect(path)
        self.socket.settimeout(20)
        self.received = b""
        self.cmd("?")

    def cmd(self, text):
        self.socket.sendall(b"$%s#%02x" % (text.encode(), sum(text.encode()) & 255))
        while b"#" not in self.received or len(self.received) < self.received.index(b"#") + 3:
            self.received += self.socket.recv(65536)
        start = self.received.index(b"$")
        end = self.received.index(b"#", start)
        answer, self.received = self.received[start + 1 : end], self.received[end + 3 :]
        self.socket.sendall(b"+")
        return answer

    def write(self, address, data):
        for i in range(0, len(data), 1024):
            piece = data[i : i + 1024]
            assert self.cmd(f"M{address + i:x},{len(piece):x}:{piece.hex()}") == b"OK"

    def resume(self):
        self.socket.sendall(b"$c#63")
