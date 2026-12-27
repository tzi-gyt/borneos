"""Turns `borne audit` into the constants shown in the About window."""

import re
import sys

audit = open(sys.argv[1], encoding="utf-8").read()
proofs = sum(int(n) for n in re.findall(r"(\d+) (?:index|overflow|division|slice)", audit.split("\n")[0]))
lines = re.search(r"^Code +: (\d+) lines", audit, re.M).group(1)
trusted = re.search(r"^Trusted zone +: \d+ functions, (\d+) lines", audit, re.M).group(1)
print(f"const PROOFS = {proofs}\nconst TOTAL_LINES = {lines}\nconst TRUSTED_LINES = {trusted}")
