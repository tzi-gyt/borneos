"""Bombards the page engine (HTML, CSS, layout) with damaged or malicious documents. Usage: pages.py bridge seed count [page.html ...]"""

import random
import subprocess
import sys
import time

R = random.Random()
TAGS = "html head body title style a p div span br hr img ul ol li h1 h3 table thead tbody tr td th b i del code pre form input button textarea select option nav main dl dt dd sup center details summary template noscript svg iframe caption mark font base link meta".split()
PROPS = "color background background-color margin margin-left padding padding-top border border-radius width max-width height display font-size font-weight text-align flex gap grid-template-columns justify-content align-items flex-direction flex-wrap list-style white-space line-height float --x".split()
VAL = "0 1px -5px 1e9px 99999999999px 100% -300% auto none block flex grid inline inline-block table table-cell table-row list-item red #fff #12345 rgb(1,2,3) rgba(300,-1,9%,.5) hsl(9 9% 9%) var(--x) var(--x,var(--x)) calc(1px*(2+3)) repeat(3,1fr) repeat(999999,1fr) 1fr center space-between column wrap bold pre 2em 50vw inherit !important 1px,solid,red".split()
word = lambda: "".join(R.choice("abcdefghijé漢🙂&<;\"'\0\x80 -") for _ in range(R.randrange(1, 12)))


def css():
    return "".join(
        R.choice(["%s{%s}", "@media (max-width:%s){a{%s}}", "%s,%s{", "%s>%s{x}", "}", "/*", "*/", "@import '%s';"])
        .replace("%s", "§")
        .replace(
            "§",
            R.choice(
                [
                    R.choice(TAGS),
                    "." + word(),
                    "#a",
                    "*",
                    ":root",
                    "900px",
                    ";".join(
                        R.choice(PROPS) + ":" + " ".join(R.choice(VAL) for _ in range(R.randrange(1, 5)))
                        for _ in range(R.randrange(4))
                    ),
                ]
            ),
        )
        for _ in range(R.randrange(1, 30))
    )


def page():
    o = []
    for _ in range(R.choice([5, 60, 400])):
        t = R.choice(TAGS)
        r = R.random()
        if r < 0.55:
            o.append(
                "<"
                + t
                + "".join(
                    " "
                    + R.choice(
                        [
                            "id=a",
                            "class='b c'",
                            "href=x",
                            "src=y",
                            "width=%d" % R.choice([-1, 0, 5, 1 << 40]),
                            "colspan=%d" % R.choice([0, 2, 99, 1 << 33]),
                            'style="%s:%s;%s:%s"' % (R.choice(PROPS), R.choice(VAL), R.choice(PROPS), R.choice(VAL)),
                            "hidden",
                            "open",
                            "type=" + R.choice(["checkbox", "hidden", "submit"]),
                            "=",
                            "'",
                            word(),
                        ]
                    )
                    for _ in range(R.randrange(4))
                )
                + R.choice([">", ">", ">", "/>", " ", ""])
            )
        elif r < 0.75:
            o.append("</" + t + ">")
        elif r < 0.8:
            o.append("<style>" + css() + R.choice(["</style>", ""]))
        else:
            o.append(word() * R.choice([1, 1, 5, 80]))
    return "".join(o).encode("utf-8", "replace")


def broken(page):
    b = bytearray(page)
    a = R.randrange(len(b))
    b = b[a : a + R.choice([3000, 40000, len(b)])] if R.random() < 0.7 else b
    for _ in range(R.choice([1, 20, 300])):
        i = R.randrange(max(len(b), 1))
        k = R.random()
        if k < 0.4 and b:
            b[i] = R.randrange(256)
        elif k < 0.7:
            del b[i : i + R.randrange(1, 60)]
        elif k < 0.9:
            b[i:i] = bytes(b[R.randrange(max(len(b), 1)) :][: R.randrange(1, 200)])
        else:
            b[i:i] = R.choice(
                [
                    b"<",
                    b">",
                    b"<table><tr>",
                    b"</div>" * 9,
                    b"<style>",
                    b'"',
                    b"<!--",
                    b"{",
                    b"\0" * 30,
                    b"<div style='display:flex'>" * 40,
                ]
            )
    return bytes(b)


def main():
    exe, seed, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    R.seed(seed)
    real = [open(f, "rb").read() for f in sys.argv[4:]]
    docs = [page() if not real or R.random() < 0.6 else broken(R.choice(real)) for _ in range(n)]
    t = time.time()
    r = subprocess.run([exe], input=b"".join(len(d).to_bytes(4, "little") + d for d in docs), capture_output=True)
    L = r.stdout.decode().split("\n")[:-1]
    slow = max((int(l.split()[4]) + int(l.split()[3]), i) for i, l in enumerate(L)) if L else (0, 0)
    print(
        f"seed {seed}: {len(L)}/{n} pages processed in {time.time()-t:.1f} s; slowest: {slow[0]/1000:.0f} ms; code {r.returncode} {r.stderr.decode()[-200:]}"
    )
    if len(L) < n:
        open(f"/tmp/failure_{seed}.html", "wb").write(docs[len(L)])
        sys.exit(1)


if __name__ == "__main__":
    main()
