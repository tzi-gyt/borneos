"""Assembles the boot loader and the kernel into a bootable disk image."""

import subprocess
import sys

SECTOR = 512
KERNEL_SECTOR = 64  # boot.asm reads the kernel from here
FILES_SECTOR = 12288  # fs.bn keeps the user's files from here on
IMAGE_SIZE = 16 * 1024 * 1024

out = sys.argv[1]
kernel = open(out + "/kernel.bin", "rb").read()
sectors = (len(kernel) + SECTOR - 1) // SECTOR
if KERNEL_SECTOR + sectors >= FILES_SECTOR:
    sys.exit("kernel too large")
subprocess.run(["nasm", "-f", "bin", f"-DKSECT={sectors}", "boot.asm", "-o", out + "/boot.bin"], check=True)
boot = open(out + "/boot.bin", "rb").read()
if len(boot) > KERNEL_SECTOR * SECTOR:
    sys.exit("boot loader too large")

image = bytearray(IMAGE_SIZE)
image[: len(boot)] = boot
image[KERNEL_SECTOR * SECTOR : KERNEL_SECTOR * SECTOR + len(kernel)] = kernel
with open(out + "/borneos.img", "wb") as f:
    f.write(image)
print(f"{out}/borneos.img: kernel {len(kernel) // 1024} KiB")
