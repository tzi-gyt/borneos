"""PNG and JPEG decoding against Pillow, then damaged files. Usage: images.py bridge   (bridge: images_bridge.bn)"""

import io
import random
import subprocess
import sys
import numpy as np
from PIL import Image

exe = sys.argv[1]
R = random.Random(4)
rng = np.random.default_rng(4)


def go(b):
    r = subprocess.run([exe], input=b, capture_output=True, timeout=30)
    o = r.stdout
    if r.returncode or len(o) < 12:
        return r.returncode or -99, None
    ok, w, h = np.frombuffer(o[:12], "<u4")
    return 0, np.frombuffer(o[12:], np.uint8).reshape(h, w, 4) if ok else None


def photo(w, h):
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack(
        [128 + 90 * np.sin(x / 17 + y / 40), 128 + 90 * np.cos(y / 23), 128 + 90 * np.sin((x + y) / 31)], -1
    ) + rng.normal(0, 6, (h, w, 3))
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


n = bad = 0
for w, h in ((1, 1), (7, 5), (64, 48), (333, 211), (899, 60)):
    p = photo(w, h)
    for mode in ("RGB", "RGBA", "L", "LA", "P", "1", "I;16"):
        im = Image.fromarray(np.array(p.convert("L")).astype(np.uint16) * 256) if mode == "I;16" else p.convert(mode)
        if mode == "RGBA":
            im.putalpha(p.convert("L"))
        for kw in ({}, {"optimize": True}):
            f = io.BytesIO()
            im.save(f, "PNG", **kw)
            rc, o = go(f.getvalue())
            n += 1
            want = np.array((p.convert("L") if mode == "I;16" else im).convert("RGBA"))
            g = None if o is None else o[..., [2, 1, 0, 3]]
            if (
                g is None
                or g.shape != want.shape
                or np.abs(np.where(want[..., 3:] > 0, g.astype(int) - want, 0)).max() > 1
            ):
                bad += 1
                print("PNG", w, h, mode, rc, None if g is None else np.abs(g.astype(int) - want).max())
    for sub in (0, 1, 2):
        for prog in (False, True):
            for gray in (False, True):
                f = io.BytesIO()
                (p.convert("L") if gray else p).save(
                    f,
                    "JPEG",
                    quality=R.choice([50, 85, 95]),
                    subsampling=sub,
                    progressive=prog,
                    **({"restart_marker_blocks": 3} if w == 333 else {}),
                )
                rc, o = go(f.getvalue())
                n += 1
                want = np.array(Image.open(io.BytesIO(f.getvalue())).convert("RGB")).astype(int)
                e = (
                    99
                    if o is None or o.shape[:2] != want.shape[:2]
                    else np.abs(o[..., [2, 1, 0]].astype(int) - want).mean()
                )
                if e > 4:
                    bad += 1
                    print("JPEG", w, h, sub, prog, gray, rc, e)
rc, o = go((lambda f: (photo(1800, 1200).save(f, "JPEG"), f.getvalue())[1])(io.BytesIO()))
print("reduction 1800x1200 ->", o.shape[1], "x", o.shape[0])
crash = 0
src = []
for prog in (False, True):
    f = io.BytesIO()
    photo(120, 90).save(f, "JPEG", progressive=prog)
    src.append(f.getvalue())
for m in ("RGB", "P"):
    f = io.BytesIO()
    photo(80, 60).convert(m).save(f, "PNG")
    src.append(f.getvalue())
for i in range(500):
    b = bytearray(R.choice(src))
    for _ in range(R.randint(1, 12)):
        b[R.randrange(2, len(b) if R.random() < 0.5 else min(700, len(b)))] = R.randrange(256)
    rc, _ = go(bytes(b[: R.randint(30, len(b))] if R.random() < 0.3 else b))
    crash += rc != 0
print(n, "images,", bad, "difference(s); 500 damaged images,", crash, "crash(es)")
