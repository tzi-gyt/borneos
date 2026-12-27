"""Network lab: a fake Internet for BorneOS (TAP card, DHCP, encrypted DNS, sites, attackers).
Real public sites go through the machine's proxy as a plain tunnel: their TLS stays end to end."""

import datetime
import http.server
import os
import random
import socket
import ssl
import struct
import subprocess
import sys
import threading
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as S
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

HERE = os.path.dirname(os.path.abspath(__file__))
BORNE = os.path.abspath(os.environ.get("BORNE", HERE + "/../../borne"))
D = "/tmp/borneos_lab"
os.makedirs(D, exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)
day = datetime.timedelta(days=1)


def name(cn):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def pem(k):
    return k.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption())


def make_ca(cn, signer=None, path=1, key=None, ca=True):
    k = key or ec.generate_private_key(ec.SECP256R1())
    n = name(cn)
    ik, inn = signer or (k, n)
    c = (
        x509.CertificateBuilder()
        .subject_name(n)
        .issuer_name(inn)
        .public_key(k.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - 5 * day)
        .not_valid_after(now + 900 * day)
        .add_extension(x509.BasicConstraints(ca, path if ca else None), True)
        .sign(ik, hashes.SHA256())
    )
    return k, c


def make_leaf(host, signer, a=-2, b=60, key=None, eku=ExtendedKeyUsageOID.SERVER_AUTH, san=None, crit=False):
    k = key or ec.generate_private_key(ec.SECP256R1())
    ik, ic = signer
    c = (
        x509.CertificateBuilder()
        .subject_name(name(host))
        .issuer_name(ic.subject)
        .public_key(k.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now + a * day)
        .not_valid_after(now + b * day)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(s) for s in (san or [host])]), False)
        .add_extension(x509.ExtendedKeyUsage([eku]), False)
    )
    if crit:
        c = c.add_extension(x509.UnrecognizedExtension(x509.ObjectIdentifier("1.2.3.4.5"), b"\x05\x00"), True)
    return k, c.sign(ik, hashes.SHA256())


def ca():
    f = D + "/ca.pem"
    if not os.path.exists(f):
        k, c = make_ca("Borne lab - test authority")
        open(f, "wb").write(c.public_bytes(S.Encoding.PEM))
        open(D + "/ca.key", "wb").write(pem(k))
    return S.load_pem_private_key(open(D + "/ca.key", "rb").read(), None), x509.load_pem_x509_certificate(
        open(f, "rb").read()
    )


def ctx(k, chain, ver=ssl.TLSVersion.TLSv1_3, mx=None):
    p = f"{D}/{random.randrange(1 << 40)}.pem"
    open(p, "wb").write(pem(k) + b"".join(c.public_bytes(S.Encoding.PEM) for c in chain))
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.minimum_version = ver
    if mx:
        c.maximum_version = mx
    c.load_cert_chain(p)
    c.set_alpn_protocols(["http/1.1"])
    os.remove(p)
    return c


sh = lambda c: subprocess.run(c, shell=True, check=True, capture_output=True)
names, log = {}, []  # name -> ip; log of the requests as the servers read them


def setup_net():
    subprocess.run("ip link del tap0", shell=True, capture_output=True)
    sh("ip tuntap add dev tap0 mode tap; ip addr add 10.0.9.1/24 dev tap0; ip link set tap0 up; ip link set lo up")


def add_ip(ip):
    subprocess.run(f"ip addr add {ip}/32 dev lo", shell=True, capture_output=True)


def dhcp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"tap0")
    s.bind(("", 67))
    a = lambda x: socket.inet_aton(x)
    while True:
        d, _ = s.recvfrom(2048)
        t = d[d.index(b"\x35\x01") + 2]
        k = {1: 2, 3: 5}.get(t)
        if k:
            s.sendto(
                b"\2\1\6\0"
                + d[4:8]
                + bytes(8)
                + a("10.0.9.2")
                + a("10.0.9.1")
                + bytes(4)
                + d[28:44]
                + bytes(192)
                + b"\x63\x82\x53\x63"
                + bytes([53, 1, k, 54, 4])
                + a("10.0.9.1")
                + b"\x33\4"
                + struct.pack(">I", 86400)
                + b"\1\4"
                + a("255.255.255.0")
                + b"\3\4"
                + a("10.0.9.1")
                + b"\6\4"
                + a("10.0.9.1")
                + b"\xff",
                ("255.255.255.255", 68),
            )


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    site = {}

    def log_message(s, *a):
        pass

    def reply(s, code, body, ct="text/html; charset=utf-8", extra=()):
        import gzip

        s.send_response_only(code)
        if len(body) > 300 and "gzip" in s.headers.get("Accept-Encoding", "") and ct.startswith("text"):
            body = gzip.compress(body)
            s.send_header("Content-Encoding", "gzip")
        s.send_header("Content-Type", ct)
        s.send_header("Content-Length", str(len(body)))
        for k, v in extra:
            s.send_header(k, v)
        s.end_headers()
        s.wfile.write(body)

    def do_GET(s):
        log.append((s.headers.get("Host"), s.path, dict(s.headers)))
        r = s.site.get(s.path.split("?")[0]) or s.site.get("*")
        if callable(r):
            r = r(s)
        if r is None:
            s.reply(404, "<h1>404</h1><p>This page is not in the lab.</p>".encode())
        elif r != "done":
            s.reply(*r)

    def do_POST(s):
        s.reply(200, resolve(s.rfile.read(int(s.headers["Content-Length"]))), "application/dns-message")


def resolve(q):
    p = 12
    lab = []
    while q[p]:
        lab.append(q[p + 1 : p + 1 + q[p]].decode())
        p += 1 + q[p]
    h = ".".join(lab)
    ip = names.get(h)
    log.append(("DNS", h, len(q)))
    e = p + 5
    a = (
        q[:2]
        + (b"\x81\x80" if ip else b"\x81\x83")
        + b"\0\1"
        + (b"\0\1" if ip else b"\0\0")
        + bytes(4)
        + q[12:e]
        + (b"\xc0\x0c\0\1\0\1\0\0\1\x2c\0\4" + socket.inet_aton(ip) if ip else b"")
    )
    return a


def dot(ip, context):
    """DNS over TLS, port 853 (RFC 7858)"""
    add_ip(ip)
    l = socket.socket()
    l.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    l.bind((ip, 853))
    l.listen(8)

    def one(c):
        try:
            c.settimeout(60)
            t = context.wrap_socket(c, server_side=True)
            f = t.makefile("rb")
            while n := f.read(2):
                a = resolve(f.read(int.from_bytes(n, "big")))
                t.sendall(len(a).to_bytes(2, "big") + a)
        except (OSError, ssl.SSLError):
            pass

    def loop():
        while True:
            threading.Thread(target=one, args=(l.accept()[0],), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()


def serve(ip, context, site, handler=H):
    add_ip(ip)
    h = type("S", (handler,), {"site": site})

    class Srv(http.server.ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 32

        def finish_request(s, r, a):
            try:
                r.settimeout(60)
                r = context.wrap_socket(r, server_side=True) if context else r
                s.RequestHandlerClass(r, a, s)
            except (OSError, ssl.SSLError):
                pass

        def handle_error(s, *a):
            pass

    v = Srv((ip, 443), h)
    threading.Thread(target=v.serve_forever, daemon=True).start()
    return v


def tunnel(ip, host):
    """Opaque TCP relay to a real site, through the machine's configured proxy (which decides on the allowed sites)."""
    add_ip(ip)
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((ip, 443))
    s.listen(16)
    sys.path.insert(0, BORNE + "/tests")
    from tls_fetch import dial

    def pipe(a, b):
        try:
            while d := a.recv(65536):
                b.sendall(d)
        except OSError:
            pass
        for x in (a, b):
            try:
                x.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def one(c):
        try:
            r = dial(host)
        except OSError as e:
            print("tunnel", host, e)
            c.close()
            return
        threading.Thread(target=pipe, args=(c, r), daemon=True).start()
        pipe(r, c)

    def loop():
        while True:
            c, _ = s.accept()
            threading.Thread(target=one, args=(c,), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()


REAL = ["pypi.org", "raw.githubusercontent.com", "registry.npmjs.org"]
_n = [10]


def site(host, pages, context=None, signer=None):
    _n[0] += 1
    ip = f"198.51.100.{_n[0]}"
    names[host] = ip
    serve(ip, context or ctx(*[(k, [c]) for k, c in [make_leaf(host, signer or ca())]][0]), pages)
    return ip


def base():
    setup_net()
    threading.Thread(target=dhcp, daemon=True).start()
    k, c = make_leaf("dns.quad9.net", ca())
    [dot(ip, ctx(k, [c])) for ip in ("9.9.9.9", "149.112.112.112")]
    k, c = make_leaf("cloudflare-dns.com", ca())
    serve("1.1.1.1", ctx(k, [c]), {})
    for i, h in enumerate(REAL):
        names[h] = f"203.0.113.{10+i}"
        tunnel(names[h], h)


def lab_tree():
    """Copy of both repositories whose trusted authorities include the lab's (never in a shipped version)."""
    ca()
    t = "/tmp/labsrc"
    import shutil

    shutil.rmtree(t, ignore_errors=True)
    ig = shutil.ignore_patterns("__pycache__", ".git", "build", "bench")
    shutil.copytree(HERE + "/..", t + "/borneos", ignore=ig)
    shutil.copytree(BORNE, t + "/borne", ignore=ig)
    subprocess.run(
        [sys.executable, "-W", "ignore", t + "/borne/std/mkroots.py", t + "/borne/std/roots.bin", D + "/ca.pem"],
        check=True,
        capture_output=True,
    )
    return t


NET = ("-netdev", "tap,id=n0,ifname=tap0,script=no,downscript=no", "-device", "e1000,netdev=n0")
if __name__ == "__main__":  # `python3 lab/lab.py folder` builds the lab kernel
    t = lab_tree()
    subprocess.run(
        [t + "/borneos/os/build.sh", *sys.argv[2:]],
        check=True,
        env={**os.environ, "OUT": os.path.abspath(sys.argv[1]), "BORNE": t + "/borne"},
    )
