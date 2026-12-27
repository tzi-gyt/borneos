"""A monkey browses damaged pages at random, with keyboard and mouse. Usage (root, TAP network): browser_monkey.py lab_kernel_folder seed seconds"""

import io
import os
import random
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H + "/../lab", H + "/../os"]
import lab
import pages
from vm import VM
from PIL import Image

K, seed, secs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = random.Random(seed)
pages.R.seed(seed)

pics = []
for f, kw in (("PNG", {}), ("JPEG", {"progressive": True}), ("JPEG", {})):
    b = io.BytesIO()
    Image.effect_noise((180, 120), 60).convert("RGB").save(b, f, **kw)
    pics.append(b.getvalue())


def answer(s):
    k = random.Random(s.path)
    r = k.random()
    if s.path.endswith(".i"):
        b = bytearray(k.choice(pics))
        for _ in range(k.randrange(4)):
            b[k.randrange(len(b))] = k.randrange(256)
        return 200, bytes(b), "image/png" if b[0] == 0x89 else "image/jpeg"
    if s.path.endswith(".c"):
        return 200, pages.css().encode(), "text/css"
    if r < 0.1:
        return 302, b"", "text/html", [("Location", "/p%d" % k.randrange(9999))]
    if r < 0.15:
        return (
            200,
            bytes(k.randrange(256) for _ in range(5000)),
            k.choice(["text/html", "text/plain", "image/png", "application/x"]),
        )
    p = pages.page()
    extra = b"".join(
        b"<a href='/p%d#a'>link number %d</a> <img src='/%d.i'> <link rel=stylesheet href='/%d.c'><form action='/q%d'><input name=a><button>ok</button></form>"
        % ((k.randrange(9999),) * 5)
        for _ in range(6)
    )
    return 200, b"<!DOCTYPE html>" + extra + p, "text/html; charset=" + k.choice(["utf-8", "latin1"])


lab.base()
lab.site("monkey.test", {"*": answer})
v = VM(K + "/borneos.img", True, lab.NET)
assert v.wait("network: address", 90), v.log()
time.sleep(2)
v.click(640 - 799 // 2 + 24 + 16 + 65 * 9, 675)
t0 = time.time()
acts = 0
while time.time() - t0 < secs and not v.crashed():
    r = R.random()
    acts += 1
    if r < 0.15:
        v.press("l", ["ctrl"])
        v.type(
            R.choice(["monkey.test/p%d", "word%d", "borne:doc/%d", "monkey.test/%d.i", "https://monkey.test/%d"])
            % R.randrange(30)
            + "\n",
            0.01,
        )
    elif r < 0.55:
        v.click(R.randrange(95, 1190), R.randrange(84, 640), 0.08)
    elif r < 0.9:
        v.press(
            R.choice(["pgdn", "pgup", "down", "end", "home", "spc", "backspace", "tab", "ret", "a", "x"]), hold=0.01
        )
    elif r < 0.93:
        v.press("r", ["ctrl"])
    elif r < 0.95:
        v.press("esc")
        time.sleep(0.2)
        v.click(640 - 799 // 2 + 24 + 16 + 65 * 9, 675, 0.1)
    elif r < 0.97:
        v.move(1186, 632, 0.05)
        v.button(1)
        v.move(R.randrange(500, 1270), R.randrange(300, 700), 0.1)
        v.button(0)
    else:
        time.sleep(0.3)
    time.sleep(R.random() * 0.12)
v.shot("/tmp/s.ppm")
Image.open("/tmp/s.ppm").save("/tmp/browser_monkey.png")
print(
    f"seed {seed}: {acts} actions, {len([l for l in lab.log if l[0] != 'DNS'])} requests;",
    "CRASHED " + v.log()[-200:] if v.crashed() else "no crash",
)
v.quit()
