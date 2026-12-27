"""A monkey programs at random in the studio: typing, shortcuts, mouse, running, debugger.
Four of the supplied extensions are active, and their application receives clicks too.
Usage: studio_monkey.py kernel_folder seed seconds"""

import glob
import os
import random
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H + "/../os"]
from vm import VM, KEYS
from PIL import Image, ImageChops

K, seed, secs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = random.Random(seed)
base = [
    open(f, encoding="utf-8").read() for f in glob.glob(os.environ.get("BORNE", H + "/../../borne") + "/programs/*.bn")
]
lines = [l.strip() for s in base for l in s.split("\n") if l.strip()]
extra = [
    "while true { }",
    'for i in 0..=9 { print("{i}") }',
    "let z: u8 = 300",
    'while true { print("x") }',
    "prove 1 < 2",
    "}",
    "{",
    "fn main() {",
    "draw_disc(random(400), random(300), 40, 0xF2A33A)",
    "next_frame()",
    "sleep(500)",
    'import "tools.bn"',
    'import "sort.bn"',
    '"',
    "((((((((((((((((((((((((((((((((((((((((",
    "let t: [100000]u64 = zero",
]
v = VM(K + "/borneos.img", True)
assert v.wait("BorneOS: ready", 90), v.log()
time.sleep(0.6)
v.home()
dock = lambda i: 640 - 799 // 2 + 40 + 65 * i
for row in range(4):
    v.click(dock(11), 675, 0.2)
    time.sleep(0.6)
    v.click(330, 160 + 32 * row, 0.2)
    time.sleep(0.4)
    v.click(946, 142, 0.2)
    time.sleep(0.4)
    v.click(544, 509, 0.2)
    time.sleep(0.6)
assert v.log().count(" is active") == 4, v.log()
v.click(dock(10), 675)
time.sleep(0.8)
t0 = time.time()
acts = runs = 0
shortcuts = [*"zyacxvfhgnisdw", "slash"]
while time.time() - t0 < secs and not v.crashed():
    r = R.random()
    acts += 1
    if r < 0.28:
        v.type("".join(c for c in R.choice(lines if R.random() < 0.7 else extra) + "\n" if c in KEYS), 0.004)
    elif r < 0.46:
        v.press(
            R.choice(
                ["up", "down", "left", "right", "home", "end", "pgup", "pgdn", "backspace", "delete", "ret", "tab"]
            ),
            R.choice([[], [], [], ["shift"], ["ctrl"], ["ctrl", "shift"]]),
            0.01,
        )
    elif r < 0.60:
        v.press(R.choice(shortcuts), ["ctrl"], 0.01)
    elif r < 0.72:
        v.press(
            R.choice(["f5", "f5", "f5", "f9", "f9", "f10", "f11", "f12", "f2"]), R.choice([[], [], ["shift"]]), 0.01
        )
        runs += 1
    elif r < 0.74:
        v.press("f8", hold=0.01)
    elif r < 0.90:
        x, y = R.randrange(22, 1255), R.randrange(74, 636)
        v.click(x, y, 0.04)
        if R.random() < 0.3:
            v.button(1)
            v.move(R.randrange(200, 1200), R.randrange(140, 500), 0.06)
            v.button(0)
    elif r < 0.93:
        v.send({"type": "btn", "data": {"down": True, "button": R.choice(["wheel-up", "wheel-down"])}})
    elif r < 0.935:
        v.click(dock(11), 675, 0.05)
        time.sleep(0.2)
        for _ in range(R.randint(1, 6)):
            v.click(R.randrange(255, 1025), R.randrange(116, 535), 0.05)
            time.sleep(0.05)
        v.click(dock(10), 675, 0.05)
    elif r < 0.94:
        v.click(41, 53, 0.05)
        time.sleep(0.2)
        v.click(dock(10), 675, 0.05)
    elif r < 0.96:
        v.press("esc", hold=0.01)
    else:
        time.sleep(0.4)
    if R.random() < 0.02:
        v.click(dock(10), 675, 0.05)
    time.sleep(R.random() * 0.08)
time.sleep(0.5)
ok = not v.crashed()
if ok:  # does the machine still answer?
    v.shot("/tmp/s1.ppm")
    v.move(640, 15, 0.1)
    time.sleep(0.3)
    v.move(300, 15, 0.1)
    time.sleep(0.3)
    v.shot("/tmp/s2.ppm")
    a, b = Image.open("/tmp/s1.ppm"), Image.open("/tmp/s2.ppm")
    b.save(f"/tmp/studio_monkey_{seed}.png")
    ok = ImageChops.difference(a.crop((280, 0, 320, 30)), b.crop((280, 0, 320, 30))).getbbox() is not None
print(f"seed {seed}: {acts} actions, {runs} run commands;", "no crash" if ok else "CRASHED " + v.log()[-400:])
v.quit()
sys.exit(not ok)
