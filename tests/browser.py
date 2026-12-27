"""Attacks on the BorneOS browser, in a virtual machine: the verdict is read from the memory of the VM.
Usage (root, TAP network): browser.py lab_kernel_folder [capture.pcap]"""

import gzip
import os
import re
import socket
import ssl
import subprocess
import sys
import threading
import time

H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H + "/../lab", H + "/../os"]
import lab
from vm import VM
from cryptography.x509.oid import ExtendedKeyUsageOID as EKU

K = sys.argv[1]
pcap = sys.argv[2] if len(sys.argv) > 2 else None
lab.base()
CA = lab.ca()
OKP = {"/": (200, b"<title>PAGE READ</title><p>secret", "text/html")}


def cert(name, chain, key, **k):
    lab.site(name, OKP, lab.ctx(key, chain, **k))


T = []


def leaf(name, **k):
    key, c = lab.make_leaf(name, k.pop("signer", CA), **k)
    return key, c


def add(name, why, **k):
    key, c = leaf(name, **k)
    cert(name, [c], key)
    T.append((name + "/", why))


add("expired.test", "has expired", a=-40, b=-2)
add("future.test", "not valid yet", a=3, b=30)
add("other-name.test", "another site", san=["elsewhere.test"])
add("client-only.test", None, eku=EKU.CLIENT_AUTH)
add("critical-extension.test", None, crit=True)
add("wildcard.sub.test", "PAGE READ", san=["*.sub.test"])
add("a.b.sub.test", "another site", san=["*.sub.test"])
add("valid.test", "PAGE READ")
rogue = lab.make_ca("Rogue authority")
add("unknown-ca.test", None, signer=rogue)
impostor = lab.make_ca("Borne lab - test authority")
add("spoofed-ca.test", None, signer=impostor)
k, c = lab.make_ca("self-signed.test", ca=False)
cert("self-signed.test", [c], k)
T.append(("self-signed.test/", None))
ik, ic = leaf("intermediate.test")
k2, c2 = lab.make_leaf("leaf-signs.test", (ik, ic))
cert("leaf-signs.test", [c2, ic], k2)
T.append(("leaf-signs.test/", None))
k, c = leaf("tls12.test")
cert("tls12.test", [c], k, ver=ssl.TLSVersion.TLSv1_2, mx=ssl.TLSVersion.TLSv1_2)
T.append(("tls12.test/", None))
lab._n[0] += 1
ip = f"198.51.100.{lab._n[0]}"
lab.names["cleartext.test"] = ip
lab.serve(ip, None, OKP)
T.append(("cleartext.test/", None))
lab.names["private.test"] = "10.0.9.1"
T.append(("private.test/", "private machine"))
lab.names["loopback.test"] = "127.0.0.1"
T.append(("loopback.test/", "private machine"))
T.append(("missing.test/", "cannot be found"))
# A middleman modifies a single encrypted byte of the reply
altered = []


def meddler(target):
    """Relay that flips one bit of the first encrypted record sent after the request (the client's 2nd encrypted record)."""
    real = lab.names[target]
    lab._n[0] += 1
    ip = f"198.51.100.{lab._n[0]}"
    lab.add_ip(ip)
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((ip, 443))
    s.listen(8)

    def records(sock):
        f = sock.makefile("rb")
        while len(h := f.read(5)) == 5:
            yield h, f.read(int.from_bytes(h[3:5], "big"))

    def one(c):
        r = socket.create_connection((real, 443))
        asked = threading.Event()

        def back():
            try:
                for h, b in records(r):
                    if h[0] == 23 and asked.is_set():
                        b = bytes([b[0] ^ 1]) + b[1:]
                        altered.append(len(b))
                    c.sendall(h + b)
            except OSError:
                pass

        threading.Thread(target=back, daemon=True).start()
        n = 0
        try:
            for h, b in records(c):
                n += h[0] == 23
                if n == 2:
                    asked.set()  # before forwarding: the reply cannot overtake it
                r.sendall(h + b)
        except OSError:
            pass

    def loop():
        while True:
            threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return ip


k, c = leaf("tampered.test")
cert("tampered.test", [c], k)
lab.names["tampered.test"] = meddler("tampered.test")
bomb = gzip.compress(bytes(400 << 20), 9)
COOK = [("Set-Cookie", "tracking=abc123; Max-Age=99999999"), ("Refresh", "0; url=https://tracker.test/")]
hostile = b"""<title>HOSTILE</title><meta http-equiv=refresh content='0;url=https://tracker.test/refresh'><script src=https://tracker.test/s.js></script><script>location='https://tracker.test/js'</script>
<iframe src=https://tracker.test/f></iframe><img src=https://tracker.test/p.gif width=1><img src=//tracker.test/i.png><link rel=stylesheet href=https://tracker.test/c.css><style>@import url(https://tracker.test/i.css);p{background:url(https://tracker.test/bg.png)}</style>
<object data=https://tracker.test/o></object><video src=https://tracker.test/v autoplay></video><link rel=prefetch href=https://tracker.test/pre><link rel=dns-prefetch href=//dnstracker.test><img src='borne:forget'><a href='borne:forget' ping=https://tracker.test/ping>local link</a>"""
P = {
    "/": (200, hostile, "text/html", COOK),
    "/2": (200, b"<title>TWO</title>", "text/html"),
    "/bomb": lambda s: (
        s.send_response_only(200),
        s.send_header("Content-Encoding", "gzip"),
        s.send_header("Content-Type", "text/html"),
        s.send_header("Content-Length", str(len(bomb))),
        s.end_headers(),
        s.wfile.write(bomb),
        "done",
    )[-1],
    "/loop": (302, b"", "text/html", [("Location", "/loop")]),
    "/http": (302, b"", "text/html", [("Location", "http://valid.test/")]),
    "/local": (302, b"", "text/html", [("Location", "borne:forget")]),
    "/js": (302, b"", "text/html", [("Location", "javascript:alert(1)")]),
    "/big": (200, b"x" * (4 << 20), "application/x"),
    "/deep": (200, b"<div>" * 60000 + b"bottom", "text/html"),
    "/css": (200, b"<style>" + b"a{" * 50000 + b"@media(" * 9000 + b"</style><title>CSS</title>ok", "text/html"),
    "/cut": lambda s: (
        s.send_response_only(200),
        s.send_header("Content-Length", "5000"),
        s.send_header("Content-Type", "text/html"),
        s.end_headers(),
        s.wfile.write(b"<title>TRUNCATED"),
        s.wfile.flush(),
        s.connection.shutdown(socket.SHUT_RDWR),
        "done",
    )[-1],
    "/headers": lambda s: (s.wfile.write(b"HTTP/1.1 200 OK\r\n" + b"X: " + b"a" * 40000 + b"\r\n\r\n"), "done")[-1],
    "/double": lambda s: (
        s.wfile.write(
            b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nTransfer-Encoding: chunked\r\n\r\nFFFFFFFFFFFFFFFF\r\nabc"
        ),
        "done",
    )[-1],
}
lab.site("hostile.test", P)
lab.site("tracker.test", {"*": (200, b"trace", "text/html")})
T += [
    ("tampered.test/", None),
    ("hostile.test/loop", "loops back"),
    ("hostile.test/http", "PAGE READ"),
    ("hostile.test/local", None),
    ("hostile.test/js", None),
    ("hostile.test/bomb", "or damaged"),
    ("hostile.test/big", None),
    ("hostile.test/cut", None),
    ("hostile.test/headers", None),
    ("hostile.test/double", None),
    ("hostile.test/deep", "?"),
    ("hostile.test/css", "CSS"),
    ("hostile.test/", "HOSTILE"),
    ("hostile.test/2", "TWO"),
]
A = {
    l.split()[2].removesuffix(".0"): int(l.split()[0], 16)
    for l in subprocess.run(["nm", K + "/kernel.elf"], capture_output=True, text=True).stdout.splitlines()
}
if pcap:
    lab.NET += ("-object", f"filter-dump,id=f0,netdev=n0,file={pcap}")
v = VM(K + "/borneos.img", True, lab.NET)
assert v.wait("network: address", 60), v.log()
time.sleep(1.5)


def mem(n, size):
    v.cmd("pmemsave", val=A[n], size=size, filename="/tmp/m.bin")
    return open("/tmp/m.bin", "rb").read()


num = lambda n: int.from_bytes(mem(n, 4), "little")


def title():
    return mem("web_title", 200).split(b"\0")[0].decode("latin1", "replace")


v.click(640 - 799 // 2 + 24 + 16 + 65 * 9, 675)
time.sleep(1)
fails = 0
for u, want in T:
    n0 = len([l for l in lab.log if l[0] != "DNS"])
    v.press("l", ["ctrl"])
    v.type("borne:home\n", 0.015)
    time.sleep(0.5)
    v.press("l", ["ctrl"])
    v.type(u + "\n", 0.015)
    t = time.time()
    while time.time() - t < 25:
        time.sleep(0.25)
        if mem("phase", 1)[0] in (0, 3):
            break
    time.sleep(0.3)
    g = mem("pg", num("pg_n") & 0xFFFFF or 1).decode("utf-8", "replace")
    tt = title()
    refused = "Page not shown" in g or "Connection refused" in g
    why = (
        " / ".join(re.sub("<[^>]*>", "", x) for x in re.findall(r"</h1><p>.*?</p>|<p class=x>.*?</p>|Detail: [^<]*", g))
        if refused
        else "shown: " + tt.strip("\x00 ")[:40]
    )
    ok = (
        (refused and (want is None or want in g))
        if want in (None,) or want not in ("PAGE READ", "HOSTILE", "TWO", "CSS", "?")
        else want == "?" or want in g + mem("txt", 4000).decode("latin1")
    )
    sent = len([l for l in lab.log if l[0] != "DNS"]) - n0
    if u == "tampered.test/":
        ok = ok and len(altered) > 0
        why += f" [{len(altered)} record(s) altered]"
    fails += not ok
    print("ok " if ok else "BAD", f"{u:28}", f"{sent} request(s)", why, flush=True)
bad_hits = [
    l for l in lab.log if l[0] == "tracker.test" or l[:2] in (("DNS", "tracker.test"), ("DNS", "dnstracker.test"))
]
cookies = [l for l in lab.log if l[0] != "DNS" and ("Cookie" in l[2] or "Referer" in l[2])]
print(
    "contacts with trackers:",
    len(bad_hits),
    "; cookies or previous page sent:",
    len(cookies),
    "; sizes of DNS questions:",
    sorted({l[2] for l in lab.log if l[0] == "DNS"}),
    "; cookies refused:",
    num("cookies_refused"),
)
heads = {tuple(sorted((a, b) for a, b in l[2].items() if a != "Host")) for l in lab.log if l[0] != "DNS"}
print("distinct headers sent to all sites:", len(heads), dict(list(heads)[0]))
fails += len(bad_hits) + len(cookies)
if pcap:  # what a spy sees on the wire
    time.sleep(1)
    d = open(pcap, "rb").read()
    p = 24
    ports, raw, flows = set(), b"", set()
    while p < len(d):
        n = int.from_bytes(d[p + 8 : p + 12], "little")
        e = d[p + 16 : p + 16 + n]
        p += 16 + n
        if e[12:14] == b"\x08\0" and e[26:30] == socket.inet_aton("10.0.9.2") or e[26:30] == bytes(4):
            q = 14 + (e[14] & 15) * 4
            ports.add(({6: "TCP", 17: "UDP"}.get(e[23], e[23]), int.from_bytes(e[q + 2 : q + 4], "big")))
            raw += e[q:]
    seen = {
        w: raw.count(w.encode())
        for w in ("GET ", "Host:", "/loop", "/bomb", "Mozilla", "private.test", "missing.test", "valid.test")
    }
    print("network output of the VM:", sorted(ports, key=str), "; in the clear:", seen)
    fails += (
        any(seen[w] for w in list(seen)[:7]) or {x for x in ports} - {("TCP", 443), ("TCP", 853), ("UDP", 67)} != set()
    )
print("CRASH" if "CRASH" in v.log() else "no crash", ";", fails, "failure(s)")
v.quit()
sys.exit(bool(fails))
