"""Building blocks of BorneOS (compiled as in the kernel, without AVX) against reference C libraries, on the host processor. Results: parts.json"""

import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import time
import zlib
import numpy as np
from PIL import Image
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa, padding, x25519, utils
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from lxml import etree

os.chdir(os.path.dirname(os.path.abspath(__file__)))
exe = "/tmp/parts"
subprocess.run(
    [os.environ.get("BORNE", "../../borne") + "/borne", "build", "parts.bn", "-o", exe, "--cpu", "x86-64-v2"],
    check=True,
    stdout=subprocess.DEVNULL,
)
rng = np.random.default_rng(4)
w, h = 1200, 800
y, x = np.mgrid[0:h, 0:w]
photo = Image.fromarray(
    (
        np.stack([128 + 90 * np.sin(x / 17 + y / 40), 128 + 90 * np.cos(y / 23), 128 + 90 * np.sin((x + y) / 31)], -1)
        + rng.normal(0, 6, (h, w, 3))
    )
    .clip(0, 255)
    .astype(np.uint8)
)
flat = Image.fromarray(((np.stack([x // 40 * 9, y // 30 * 8, (x + y) // 50 * 5], -1)) % 256).astype(np.uint8))


def enc(im, f, **k):
    b = io.BytesIO()
    im.save(b, f, **k)
    return b.getvalue()


doc = open(os.environ.get("BORNE", "../../borne") + "/README.md", "rb").read()
text = doc * 60
page = open("../lab/gazette.html", "rb").read()
i = page.index(b"<body")
big = page[:i] + page[i:].replace(b"</body>", b"") * 60
msg = b"borne"
k = ec.generate_private_key(ec.SECP256R1())
n = k.public_key().public_numbers()
sg = k.sign(msg, ec.ECDSA(hashes.SHA256()))
r, s = utils.decode_dss_signature(sg)
B = lambda v: v.to_bytes(32, "big")
H = hashlib.sha256(msg).digest()
rk = rsa.generate_private_key(65537, 2048)
rs = rk.sign(msg, padding.PKCS1v15(), hashes.SHA256())
xk = x25519.X25519PrivateKey.generate()
xp = x25519.X25519PrivateKey.generate().public_key()
aead = ChaCha20Poly1305(bytes(32))
blk = bytes(16384)
Mo = bytes(1 << 20)
z = zlib.compress(text, 6)
png, png2, jpg, pjpg = (
    enc(photo, "PNG"),
    enc(flat, "PNG"),
    enc(photo, "JPEG", quality=85),
    enc(photo, "JPEG", quality=85, progressive=True),
)


def rep(f, n):
    def g():
        for _ in range(n):
            f()

    return g


load = lambda b: (lambda: Image.open(io.BytesIO(b)).convert("RGB").load())
sha = lambda: k.public_key().verify(sg, msg, ec.ECDSA(hashes.SHA256()))
rv = rk.public_key()
T = [
    ("zlib decompression", 1, z, len(text), "zlib", lambda: zlib.decompress(z)),
    ("PNG photo 1200×800", 2, png, 0, "libpng", load(png)),
    ("PNG flat 1200×800", 2, png2, 0, "libpng", load(png2)),
    ("JPEG 1200×800", 3, jpg, 0, "libjpeg-turbo", load(jpg)),
    ("JPEG progressive", 3, pjpg, 0, "libjpeg-turbo", load(pjpg)),
    ("SHA-256, 1 MiB", 4, Mo, 1 << 20, "OpenSSL", lambda: hashlib.sha256(Mo).digest()),
    ("SHA-512, 1 MiB", 5, Mo, 1 << 20, "OpenSSL", lambda: hashlib.sha512(Mo).digest()),
    ("ChaCha20-Poly1305, 1 MiB", 6, b"", 1 << 20, "OpenSSL", rep(lambda: aead.encrypt(bytes(12), blk, b""), 64)),
    ("X25519 ×20", 7, b"", 0, "OpenSSL", rep(lambda: xk.exchange(xp), 20)),
    ("ECDSA P-256 ×20", 8, B(n.x) + B(n.y) + H + B(r) + B(s), 0, "OpenSSL", rep(sha, 20)),
    (
        "RSA 2048 ×20",
        9,
        rk.public_key().public_numbers().n.to_bytes(256, "big") + H + rs,
        0,
        "OpenSSL",
        rep(lambda: rv.verify(rs, msg, padding.PKCS1v15(), hashes.SHA256()), 20),
    ),
    ("HTML parsing", 10, big, len(big), "libxml2", lambda: etree.HTML(big)),
    ("styles and layout", 11, b"", 0, "", None),
]
out = (
    subprocess.run(
        [exe], input=b"".join(bytes([op]) + struct.pack("<I", len(d)) + d for _, op, d, *_ in T), capture_output=True
    )
    .stdout.decode()
    .split("\n")
)
res = {}
for (name, op, d, size, ref, f), o in zip(T, out):
    _, ns, chk = o.split()
    best = 1e18
    t0 = time.time()
    while f and time.time() - t0 < 0.7:
        t = time.perf_counter_ns()
        f()
        best = min(best, time.perf_counter_ns() - t)
    res[name] = [int(ns) / 1e6, best / 1e6 if f else None, ref, chk]
    print(
        f"{name:28} {int(ns)/1e6:9.3f} ms"
        + (f"   {ref:14} {best/1e6:9.3f} ms   ×{int(ns)/best:5.2f}" if f else "")
        + (f"   {size/int(ns)*1e3:7.0f} MB/s" if size else "")
        + f"   [{chk}]"
    )
json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else "parts.json", "w"), indent=1, ensure_ascii=False)
