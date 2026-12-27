"""Extensions inside BorneOS, end to end, then attacked. Usage: extensions_vm.py kernel_folder
1. consent, effect, restart, modified file; 2. the machine code of an extension is replaced by hostile code (as a bug in the translator
would do): the processor must stop it, the extension must be cut off and BorneOS must go on."""

import os
import shutil
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H + "/../os")
from vm import VM, Gdb

K = sys.argv[1]
IMG = "/tmp/ext_vm.img"
bad = 0
X, Y = 250, 114
S = {
    l.split()[2].removesuffix(".0"): int(l.split()[0], 16)
    for l in subprocess.run(["nm", K + "/kernel.elf"], capture_output=True, text=True).stdout.splitlines()
    if len(l.split()) == 3
}


def check(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "BAD  ") + name, flush=True)


def boot(extra=()):
    v = VM(IMG, False, extra)
    assert v.wait("BorneOS: ready", 90), v.log()
    time.sleep(1.2)
    v.home()
    return v


def pick(v, row):
    v.press("f12")
    time.sleep(0.8)
    v.click(X + 80, Y + 34 + 32 * row + 12, 0.3)
    time.sleep(0.5)


def allow(v, row, hooks=1):
    pick(v, row)
    v.click(X + 780 - 84, Y + 28, 0.3)
    time.sleep(0.6)  # Enable
    v.click(544, 509, 0.3)
    time.sleep(0.9)  # Allow (bottom of the consent panel)


def term(v, t):
    v.click(120, 85, 0.3)
    time.sleep(0.3)
    v.type(t + "\n", 0.04)
    time.sleep(0.5)


shutil.copy(K + "/borneos.img", IMG)
v = boot()
allow(v, 2)
check("vault.bn active after consent", "vault.bn is active" in v.log())
term(v, "write vault.txt secret")
check("writing a protected file is refused", "protects from writing: vault.txt" in v.log())
term(v, "write other.txt hello")
check("other files go through", v.log().count("protects from") == 1)
allow(v, 1, 2)
check("traffic.bn active", "traffic.bn is active" in v.log())
time.sleep(1)
v.quit()
v = boot()
check("reloaded at startup, checked again", v.log().count("proofs, loaded") == 2)
term(v, "write vault.txt again")
check("the protection holds after a restart", "vault.txt" in v.log())
term(v, "write firewall.bn x")
term(v, "write traffic.bn // empty")
v.quit()
v = boot()
check("modified file: not loaded without new consent", v.log().count("proofs, loaded") == 1)
v.quit()
# --- hostile code, in ring 3
nop = b"\x90"
k = S["fb_addr"]
txt = 0x100400
T = [
    ("write into the kernel code", "outside its memory", b"\xc6\x04\x25" + txt.to_bytes(4, "little") + b"\xcc"),
    ("read kernel data", "outside its memory", b"\x48\x8b\x04\x25" + k.to_bytes(4, "little")),
    ("jump into the kernel", "outside its memory", b"\x68" + txt.to_bytes(4, "little") + b"\xc3"),
    ("turn interrupts off", "reserved for the system", b"\xfa"),
    ("halt the processor", "reserved for the system", b"\xf4"),
    ("talk to the disk", "reserved for the system", b"\x66\xba\xf7\x01\xec"),
    ("change the page table", "reserved for the system", b"\x0f\x22\xd8"),
    ("endless loop", "exceeds its time", b"\xeb\xfe"),
    ("rewrite itself", "outside its memory", b"\xc6\x05\x00\x00\x00\x00\x90"),
    ("overflow the stack", "outside its memory", b"\x50\xeb\xfd"),
    ("invalid instruction", "forbidden instruction", b"\x0f\x0b"),
    ("system call", "forbidden instruction", b"\x0f\x05"),
    ("kernel interrupt", "reserved for the system", b"\xcd\x20"),
    ("division by zero", "division", b"\x31\xc9\xf7\xf1"),
    ("null page", "outside its memory", b"\xc6\x04\x25\0\0\0\0\1"),
    ("exit without finishing", "did not finish", b"\xcd\x30"),
]
shutil.copy(K + "/borneos.img", IMG)
for name, why, code in T:
    g = "/tmp/ext_vm.gdb"
    os.path.exists(g) and os.remove(g)
    v = boot(("-gdb", f"unix:{g},server=on,wait=off"))
    allow(v, 3, 2)
    assert "rhythm.bn is active" in v.log(), v.log()
    q = Gdb(g)
    body = (
        code + b"\xeb\xfe" if name != "endless loop" else code
    )  # if the attack got through, it would spin: out of time
    q.write(S["xcode"], nop * (65536 - 64) + body.ljust(48, nop))
    q.resume()
    time.sleep(1.6)
    cut = "is cut off" in v.log() and why in v.log()
    n = v.log().count("CRASH")
    term(v, "write alive.txt yes")
    term(v, "cat alive.txt")
    v.shot("/tmp/ext_vm.ppm")
    check(f"{name}: `{why}`, extension cut off, system alive", cut and not n and "CRASH" not in v.log())
    v.press("f12")
    time.sleep(0.5)
    v.click(X + 780 - 84, Y + 28, 0.3)
    time.sleep(0.6)
    v.quit()
    shutil.copy(K + "/borneos.img", IMG)
print(f"{bad} failure(s)")
sys.exit(bad > 0)
