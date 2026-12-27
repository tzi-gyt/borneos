#!/bin/sh
# Starts BorneOS in QEMU.
cd "$(dirname "$0")"
[ -f build/borneos.img ] || ./build.sh
exec qemu-system-x86_64 -m 128 -cpu max -drive format=raw,file=build/borneos.img,if=ide -serial stdio "$@"
