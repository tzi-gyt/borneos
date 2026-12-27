"""Measures a minimal Linux in the same emulated machine as BorneOS. Usage: linux.py vmlinuz initramfs.gz disk.img [memory_MiB]
initramfs: init.c compiled statically (`gcc -O2 -static init.c -o init`), tcc and its files, bricks.c. disk.img: 64 MiB, formatted as ext2 by init.
On the BorneOS side, use the terminal command `bench`."""

import os
import subprocess
import sys
import tempfile
import time

K, RD, D = sys.argv[1:4]
M = sys.argv[4] if len(sys.argv) > 4 else "256"
ser = tempfile.mktemp()
t = time.time()
p = subprocess.Popen(
    [
        "qemu-system-x86_64",
        "-m",
        M,
        "-cpu",
        "max",
        "-accel",
        "tcg,thread=multi",
        "-display",
        "none",
        "-serial",
        "file:" + ser,
        "-kernel",
        K,
        "-initrd",
        RD,
        "-append",
        "console=ttyS0 quiet mitigations=off",
        "-drive",
        f"format=raw,file={D},if=ide,cache=writeback",
        "-no-reboot",
    ]
)
first, s = None, ""
while p.poll() is None and time.time() - t < 150 and "DONE" not in s:
    s = open(ser, errors="replace").read() if os.path.exists(ser) else ""
    if first is None and "LINUX READY" in s:
        first = time.time() - t
    time.sleep(0.02)
p.kill()
print("QEMU start -> first program:", first and round(first, 2), "s")
print(s[-1800:])
