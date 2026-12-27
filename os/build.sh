#!/bin/sh
# Builds borneos.img. Tools: python3, clang, lld, nasm. Option: --verify (rechecks every proof at run time)
# The Borne language is looked for in $BORNE, otherwise in the folder next to this repository.
set -e
cd "$(dirname "$0")"
OUT=${OUT:-build}; mkdir -p "$OUT"
BORNE=${BORNE:-../../borne}; export BORNE
[ -x "$BORNE/borne" ] || { echo "Borne not found: clone the language next to this repository, or set BORNE to its folder" >&2; exit 1; }
[ -f font_ui.bin ] || python3 mkfonts.py
[ -f web_glyphs.bin ] || python3 mkwebfonts.py
python3 mkdocs.py                          # the documentation becomes the content of the search engine

# Numbers shown by the system are measured by the compiler itself.
[ -f stats.bn ] || echo 'const PROOFS = 0
const TOTAL_LINES = 0
const TRUSTED_LINES = 0' > stats.bn
"$BORNE/borne" audit kernel.bn --freestanding > "$OUT/audit.txt"
python3 mkstats.py "$OUT/audit.txt" > stats.bn

"$BORNE/borne" build kernel.bn --freestanding -o "$OUT/kernel.o" "$@"
nasm -f elf64 entry.asm -o "$OUT/entry.o"
case " $* " in *" --verify "*) RUNTIME=$(clang -print-libgcc-file-name);; esac   # the rechecks may need a 128-bit division
ld.lld -m elf_x86_64 -T linker.ld -o "$OUT/kernel.elf" "$OUT/entry.o" "$OUT/kernel.o" $RUNTIME
"$(command -v llvm-objcopy || command -v llvm-objcopy-18 || command -v objcopy)" -O binary "$OUT/kernel.elf" "$OUT/kernel.bin"
python3 mkimage.py "$OUT"
