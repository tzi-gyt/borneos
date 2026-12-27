# BorneOS

**A graphical x86-64 operating system written in [Borne](https://github.com/tzi-gyt/borne), from the disk driver to the web browser.**

![The BorneOS desktop](images/desktop.png)

BorneOS boots straight from the BIOS, without GRUB or Linux. It offers a desktop and twelve applications, including an HTTPS browser and a development environment, in a kernel of about 4 MB. It is extended with small verified programs, in the spirit of eBPF. Before it ever boots, the Borne compiler has proven that its code does not read outside an array, overflow an integer or divide by zero, unless there is a mistake in the 472 trusted lines or in the compiler itself.

> **This is a demonstration, not a replacement for your system.** Version 0.1.0 has only run inside QEMU, never on a real PC. Put nothing sensitive in it.

## Contents

1. [Try it](#1-try-it)
2. [Build it](#2-build-it)
3. [What it contains](#3-what-it-contains)
4. [Architecture](#4-architecture)
5. [Files and durability](#5-files-and-durability)
6. [Studio: programming inside BorneOS](#6-studio-programming-inside-borneos)
7. [Extensions](#7-extensions)
8. [Browser and search engine](#8-browser-and-search-engine)
9. [Performance](#9-performance)
10. [Tests](#10-tests)
11. [Limits](#11-limits)
12. [License](#12-license)

---

## 1. Try it

Take `borneos.img` (from a release, or [built from source](#2-build-it)), install QEMU (`brew install qemu` on macOS, `sudo apt install qemu-system-x86` on Debian and Ubuntu), then:

```sh
qemu-system-x86_64 -m 128 -cpu max -drive format=raw,file=borneos.img,if=ide
```

- Click in the window to capture the mouse. Ctrl+Alt+G releases it (Ctrl+Option+G on a Mac).
- The keyboard is QWERTY. The terminal command `keyboard fr` switches to AZERTY.
- On a Mac, F5 is Fn+F5, or Ctrl+R.
- The last three icons of the dock are the browser, the studio and the extensions (F12).
- The Internet works without any setting; only the browser uses it.
- Files are kept inside `borneos.img`. Taking the original image again resets everything.

## 2. Build it

This needs Python 3.10 or later, clang, lld, LLVM, nasm, QEMU, and the Borne language cloned **next to** this repository:

```sh
sudo apt install clang lld llvm nasm python3 qemu-system-x86
git clone https://github.com/tzi-gyt/borne
git clone https://github.com/tzi-gyt/borneos
cd borneos/os
./build.sh            # writes build/borneos.img, in a few minutes
./run.sh              # starts QEMU
```

If the language is elsewhere, give its folder: `BORNE=/path/to/borne ./build.sh`. With the same versions of the tools, the image is identical byte for byte. It was developed with LLVM 18.

`./build.sh --verify` produces a test kernel that rechecks each of its proofs while running, and stops if one is false.

## 3. What it contains

| Application | Role |
|---|---|
| Terminal | files, arithmetic, measurements, settings |
| Files, Editor | 32 files of 16 KiB, code colouring |
| Monitor | processor, memory, time per application |
| 3D Torus, Snake, Paint | graphical demonstrations |
| Calculator | with the keyboard or the mouse |
| About | size of the system and proofs established |
| [Browser](#8-browser-and-search-engine) | HTTPS, local search engine |
| [Studio](#6-studio-programming-inside-borneos) | Borne editor, compiler and debugger |
| [Extensions](#7-extensions) | attach small programs to the system |

**Terminal commands**

| Command | Effect |
|---|---|
| `help` | list of commands |
| `ls`, `cat F`, `rm F` | list, show, delete |
| `write F text`, `open F` | create or replace, open in the editor |
| `calc 2*(3+4)`, `date` | compute, give the date and time |
| `ps`, `mem`, `borne` | applications, memory, about the system |
| `primes`, `bench` | time the processor, then each part of the system |
| `extensions`, `trace …` | active extensions, [live questions](#7-extensions) |
| `crash` | tries to write into the kernel, to show that it is blocked |
| `keyboard fr`, `keyboard us` | keyboard layout |
| `restart`, `shutdown` | save what is open, then restart or power off |

## 4. Architecture

| Measurement (`borne audit`) | Value |
|---|---:|
| Borne code, library and tables included | 24,305 lines |
| Proofs established at compile time | 23,765 |
| Run-time checks requested by `else` | 317 |
| Trusted zone (`trusted`) | 472 lines, 1.9 % |
| Dynamic allocation | none |

**Two levels of trust.** The supplied applications are compiled with the kernel and isolated by the proofs of the language, not by the processor, as in the Singularity research project. A mistake in the compiler or the trusted zone would therefore affect the whole system. Programs added later, in the studio or as extensions, also run in ring 3 of the processor: without any privilege, and with only their own pages visible. Multitasking is cooperative, around an event loop.

**Protected memory.** Code cannot be modified, data cannot be executed, the null page is absent and a forbidden page bounds the stack. Machine code created on the spot is writable or executable, never both.

**Bounded time.** The interrupt handler carries `within 8`: the compiler proved that it contains no loop and no hidden wait.

**Permissions.** HTML, CSS and image parsing, the search engine and the compiler carry `denies all`: the compiler proved that they reach neither the network, nor the disk, nor raw memory.

**Supported hardware.** BIOS, VBE display at 1280 × 720, PS/2 keyboard and mouse, IDE disk with direct memory access, Intel e1000 network card, real-time clock, serial port. This is the hardware QEMU emulates.

| In `os/` | Role |
|---|---|
| `boot.asm`, `entry.asm` | boot loader, interrupts, memory copies: the only part not in Borne |
| `kernel.bn` | entry point, event loop, screen composition |
| `hw.bn`, `disk.bn`, `nic.bn`, `native.bn` | hardware: nearly all of the trusted zone |
| `fs.bn` | file system |
| `gfx.bn`, `wm.bn`, `input.bn`, `keymaps.bn` | drawing, windows, keyboard and mouse |
| `net.bn`, `http.bn`, `url.bn`, `rng.bn` | ARP, IPv4, DHCP, TCP, HTTPS, encrypted DNS, randomness |
| `html.bn`, `css.bn`, `layout.bn`, `img.bn` | page engine |
| `web.bn`, `search.bn` | browser and search |
| `ide.bn`, `ide_ui.bn` | studio |
| `extensions.bn` | extensions: consents, events, application |
| `term.bn`, `edit.bn`, `apps.bn`, `perf.bn` | other applications, measurements |
| `mk*.py` | fonts, documentation, numbers and disk image, at build time |

TLS, certificates, cryptography, decompression and the studio's compiler come from the repository of the language.

## 5. Files and durability

The disk holds 32 files of at most 16 KiB. New content never overwrites the old: it goes to a free slot, is flushed, and then a single directory sector is rewritten to point to it.

| If… | then |
|---|---|
| the power is cut while a file is saved | the file has its old content or the new one, never a mixture |
| BorneOS says "saved" | the content has been flushed to the disk |
| the disk refuses a write | the old content stays, a message says so, and an open document stays open |
| stored content is damaged | its checksum is wrong: the file is reported as unreadable |
| the directory is damaged, or belongs to something else | nothing is written and nothing is reformatted |
| you type `shutdown` or `restart` | open documents are saved first |

This relies on the disk writing a 512-byte sector entirely or not at all, and on its flush command telling the truth. Closing the QEMU window is a power cut: unsaved text is lost. There is a single copy of everything, so back up `borneos.img` if it matters. A deleted file disappears from the directory, but its bytes stay on the disk until the slot is used again.

## 6. Studio: programming inside BorneOS

![The studio and the Mandelbrot set](images/studio.png)

The studio is the development environment of the system. It contains a second Borne compiler, itself written in Borne (folder `self/` of the [language](https://github.com/tzi-gyt/borne)), which checks the program as you type and runs it with nothing else on the machine.

**Edit.** Tabs, colours, outline, completion with signatures and fields, undo per tab, search, replace, rename, formatting, go to definition. A `.bn` file opens directly in the studio.

**Understand.** Errors are underlined with their code, their explanation and, often, a one-click fix. The mouse over a name shows what the compiler has proven about it.

**Run.** Console, canvas of 400 × 300 points, keyboard and mouse. Debugger: breakpoints, step by step, call stack, live variables, including in an imported file.

| Key | Effect |
|---|---|
| F5 or Ctrl+R, Shift+F5 | run or continue, stop |
| F9, F10, F11, Shift+F11 | breakpoint, step, step in, step out |
| F2, F12 | rename everywhere, go to definition |
| F8 | full screen |
| Tab, Ctrl+Space | accept or ask for a completion |
| Ctrl+S, N, W | save, new file, close the tab |
| Ctrl+Z, Y, X, C, V, A, D | undo, redo, cut, copy, paste, all, duplicate the line |
| Ctrl+F, H, G, I | find, replace, go to line, format |
| Ctrl+/ | comment |
| Escape | give the keyboard back to the editor when a program holds it |

A click in the margin also sets a breakpoint. These functions only exist in the studio:

```text
clear_screen(color)              draw_pixel(x, y, color)
draw_rect(x, y, w, h, color)     draw_disc(x, y, radius, color)
draw_line(x0, y0, x1, y1, c)     draw_text(x, y, text, color)
next_frame()                     sleep(ms)        millis()       random(n)
key_down(Button.Left)            mouse_x()        mouse_y()      mouse_down()
```

Colours are `0xRRGGBB`. `Button` is `Left`, `Right`, `Up`, `Down`, `Space` or `Enter`. `WIDTH` and `HEIGHT` give the size of the canvas.

**Safety.** A program only runs if all its proofs are established. Each function is then translated to machine code, which runs in ring 3 with its own memory: if the translator were wrong, the processor would block the access and the program would stop, not the system. A program hands control back regularly, so an endless loop freezes nothing.

**Limits.** The studio covers the everyday language, not all of Borne: the exact list is in section 22 of its documentation. It cannot rebuild BorneOS. Files of 16 KiB, about 90 KiB of source per program, no version control.

## 7. Extensions

![The Extensions application](images/extensions.png)

An extension is a small Borne program attached to an event of the system. The idea comes from eBPF, in Linux: adding a function to the system without modifying or restarting it. Here is a complete one:

```borne
// Refuses the sites of an advertising network.
import "extension.bn"

var blocked: u64 = 0

fn on_connect(c: Connection) -> Verdict {
    if not is_site(c.site, "doubleclick.net") { return Verdict.Allow }
    blocked = clamp(blocked + 1)
    show(0, "sites refused", blocked)
    return Verdict.Block
}
```

**To try it:** write it in the studio, press F5, then click "Activate…". BorneOS shows what it is allowed to see and waits for your consent.

| Function | Called | It sees | Proven limit |
|---|---|---|---:|
| `on_connect(c: Connection) -> Verdict` | before reaching a site, even its DNS | `site`, `page`, `other_site`, `second` | 400,000 |
| `on_packet(p: Packet) -> Verdict` | for each IPv4 packet | `incoming`, `protocol`, `address`, `port`, `size`, `second`; never the content | 20,000 |
| `on_key(k: Keypress) -> Verdict` | for each key, except F12 | `code`, `ctrl`, `second` | 50,000 |
| `on_file(a: FileAction) -> Verdict` | before writing or deleting a file | `name`, `kind`, `size`, `second` | 400,000 |
| `on_second(second: nat)` | every second | elapsed time | 1,000,000 |
| `on_window(w: Window) -> Place` | when windows move | number, rank, size and place of each window | 20,000 |
| `on_draw(d: Drawing)` | after each displayed frame | duration of the frame, number of points, of windows | 20,000 |

The limit is a number of instructions per event, in the worst case. An extension displays with `show(line, name, value)` (eight lines), `tell(text)`, and a chart with `measure(title, value)` or `bar(title, i, value)`. `on_window` answers where to put a window (`as_is(w)`: leave it). The library provides `same`, `ends`, `has`, `is_site`. A `keep var` variable **survives a restart**.

**What makes it safe**

1. **Nothing is taken on trust.** The system always starts from the source code and redoes the proofs: accesses, overflows, divisions.
2. **Proven time and memory.** A `while` loop, a recursion or a computation that is too long is refused, with the offending line.
3. **No privilege.** The machine code runs in ring 3 of the processor. If the translator is wrong, the access is blocked, the extension is cut off, and BorneOS goes on.
4. **No direct output.** No function can send anything over the network, or read or write a file. The only output of an extension is its verdict and what it displays.
5. **Where your data goes is proven.** The `from` analysis of the language tracks what each decision depends on. An extension whose network verdict depends on what you type or on the names of your files is refused, because a site could guess them from the refusals. The consent card shows, from the proof, where each piece of data goes. A **dry run** ("Try") replays the extension on your latest events, without applying anything.
6. **Your consent holds for one exact text.** It is tied to the SHA-256 digest of the code. If the file changes, the extension is no longer loaded at the next start.

A fault during `on_connect` or `on_file` also refuses the current event: a broken firewall lets nothing through.

**The terminal command `trace`** asks the system a question in one line and turns it into a live chart: `trace d.micros` (duration of each frame), `trace p.size if p.incoming` (size of received packets). The question becomes an extension, proven like the others; `trace stop` ends it.

**Supplied:** `firewall.bn` (advertising sites), `traffic.bn` (throughput, refuses what is not encrypted), `vault.bn` (protected files), `rhythm.bn` (keystroke counter), `tiling.bn` (arranges the windows), `smoothness.bn` (duration of frames).

**Limits**

- Four active extensions, 128 KiB of memory each.
- Safety and data flow are checked, not intentions: an extension may refuse wrongly. The mouse is always enough to disable it.
- The flow proof covers what you type and the names of your files. The refusals of a firewall may depend on earlier visits: the card warns about it, without forbidding it.
- Extensions share one unprivileged area; between them, only the checks in the produced code keep them apart, not the processor.
- This is far from the scope of eBPF, with its thousands of hooks and years of real use.

## 8. Browser and search engine

![A page shown by the browser](images/browser.png)

The browser is written in Borne from the network card to the pixels: TCP, TLS 1.3, HTTP, HTML, CSS, PNG, JPEG and search index. It reuses no existing code.

**Search engine.** It ranks documents with BM25, on the machine: the documentation of Borne, your files and the pages opened during the session. Typing words sends nothing. The results page then offers DuckDuckGo, Mojeek or Wikipedia; nothing leaves before the click.

**Security**

- HTTPS only, over TLS 1.3, with Mozilla's authorities. Chain, dates, name, usage and signatures are checked. No button lets you ignore an error.
- No JavaScript. The HTML, CSS and image parsers and the display carry `denies all`.
- Keys of type `secret`, erased after use. A site cannot open the internal pages, and a public name that points to a local machine is refused.

**Privacy**

- No cookie, no previous page, no language: all users send the same headers.
- Images and styles from other sites are blocked; a click loads the image. Tracking parameters (`utm_…`, `fbclid`, `gclid`…) are removed.
- Names are resolved with DNS over TLS at Quad9, with questions of fixed size, never falling back to clear text. Cloudflare is offered if the network blocks Quad9.
- Nothing is written to the disk. Closing the window erases history, pages, index and keys.

**Limits**

- Without JavaScript or cookies, many modern sites stay empty or incomplete, and signing in to an account is impossible.
- Partial CSS: blocks, text, tables, simple flex and grids. No absolute positioning, floats, animations or site fonts. No SVG, WebP, GIF, video, sound or PDF.
- A single TLS suite (X25519, ChaCha20-Poly1305): the rare servers without it are refused. Certificate revocation is not checked.
- The site sees your IP address, and your internet provider sees the name of the site. Hiding them takes a VPN or Tor.
- The cryptography has not been audited by a third party. **Do not use it for sensitive data.**
- Tried on a few real sites and a fake laboratory Internet. Quad9, Cloudflare and the external search engines could not be reached from the development environment.

## 9. Performance

The terminal command `bench` times each part of the system. The numbers below come from QEMU **without hardware acceleration**, on a shared two-core machine: the median of three runs. A real processor would be much faster. Nothing has been measured on a real PC.

| BorneOS 0.1.0 | Milliseconds |
|---|---:|
| QEMU start → desktop ready | 1,470 |
| Full desktop redrawn, 1280 × 720 | 9.3 |
| Terminal window | 3.1 |
| Studio window | 7.2 |
| Browser window | 6.5 |
| 16 KiB file written and confirmed | 0.94 |
| 16 KiB file read and checked | 0.15 |
| Brick breaker compiled and proven | 20 |
| `traffic.bn` checked, then translated and installed | 8.1, then 17 |
| One packet judged by an extension, trip to ring 3 included | 0.001 |

`bench/linux/` holds the program that takes similar measurements on a minimal Linux in the same emulated machine. Keep in mind that BorneOS does far less than Linux: one IDE disk, 32 files of fixed size, no users, no separate processes, a single core, a handful of drivers.

### Building blocks of the library

Code compiled as in the kernel, without AVX, against the reference C libraries, which choose the best instructions of the processor (`bench/parts.py`).

| Milliseconds | Borne | C reference |
|---|---:|---|
| zlib decompression | 7.4 | 6.0 (zlib) |
| PNG photo 1200×800 | 13.0 | 17.8 (libpng) |
| PNG flat 1200×800 | 2.6 | 4.9 (libpng) |
| JPEG 1200×800 | 10.2 | 6.8 (libjpeg-turbo) |
| JPEG progressive | 15.9 | 14.7 (libjpeg-turbo) |
| SHA-256, 1 MiB | 4.3 | 3.3 (OpenSSL) |
| SHA-512, 1 MiB | 3.6 | 2.3 (OpenSSL) |
| ChaCha20-Poly1305, 1 MiB | 3.4 | 0.6 (OpenSSL) |
| X25519 ×20 | 1.0 | 0.7 (OpenSSL) |
| ECDSA P-256 ×20 | 3.4 | 1.7 (OpenSSL) |
| RSA 2048 ×20 | 1.2 | 0.5 (OpenSSL) |
| HTML parsing | 0.5 | 7.4 (libxml2, which does more) |

On a processor with dedicated SHA instructions, OpenSSL is about seven times faster than Borne for SHA-256.

## 10. Tests

Results obtained on version 0.1.0:

| Test | What it does | Result |
|---|---|---|
| `tests/storage.py` | cuts the power at every sector written by a series of operations, in two write orders, then makes the disk fail, rot or lose its directory | 208 cuts, no mixture and no loss; every failure reported |
| `tests/extensions_vm.py` | consent, effect, restart, modified file, then 16 hostile codes written in place of an extension (write into the kernel, turn interrupts off, talk to the disk, loop…) | all stopped by the processor, extension cut off, system alive |
| `tests/browser.py` | 31 cases against a fake Internet: forged certificates, data modified on the way, trapped DNS, compressed 400 MB archive, loops, a page full of trackers | no failure, no contact with the trackers |
| the same, listening on the wire | what leaves the machine | only DHCP and ports 443 and 853; in the clear, only the name of the site (SNI) |
| `tests/keystroke_leak.py` | an extension that sees the keys tries to spell out the last one by refusing images of a page | refused before it ever runs |
| `tests/pages.py` | random or damaged pages, proofs rechecked | 1,000 pages, no stop |
| `tests/images.py` | comparison with Pillow, then damaged files | 130 images without a difference, 500 damaged without a crash |
| `tests/browser_monkey.py` | random browsing on damaged pages | 292 actions, no crash |
| `tests/studio_monkey.py` | random typing and mouse in the studio, four active extensions, `--verify` kernel | 497 actions, no crash |

The first group runs under Linux, without a virtual machine:

```sh
../borne/borne build tests/storage_bridge.bn -o /tmp/storage
python3 tests/storage.py /tmp/storage
../borne/borne build tests/pages_bridge.bn -o /tmp/pages --verify
python3 tests/pages.py /tmp/pages 1 1000 lab/gazette.html      # seed, number of pages, pages to damage
../borne/borne build tests/images_bridge.bn -o /tmp/images
python3 tests/images.py /tmp/images
```

These drive QEMU and take the folder of a built kernel:

```sh
OUT=/tmp/check os/build.sh --verify
python3 tests/extensions_vm.py os/build                        # about ten minutes
python3 tests/studio_monkey.py /tmp/check 1 60                 # seed, seconds
```

The attacks on the browser need Linux, root privileges and the Python package `cryptography`. `lab/lab.py` creates a fake Internet on a virtual network card and compiles a separate kernel, which trusts the lab's certificate authority. **Never distribute that kernel.**

```sh
sudo python3 lab/lab.py /tmp/lab_kernel
sudo python3 tests/browser.py /tmp/lab_kernel /tmp/wire.pcap
sudo python3 tests/keystroke_leak.py /tmp/lab_kernel
sudo python3 tests/browser_monkey.py /tmp/lab_kernel 1 60
```

## 11. Limits

- No USB, sound, Wi-Fi, UEFI, multiple processors or software from other systems. Many recent PCs could not boot it.
- No hardware separation between the supplied applications: their safety rests on the compiler and the trusted zone.
- Memory is reserved in advance, nearly 128 MiB. There is no disk cache, no users and no encryption of files.
- Neither the cryptography nor the system has been audited by a third party.

The system, its tests and this documentation were written with Claude, an AI by Anthropic, at the request of the author of the repository. No complete human review has taken place yet. Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## 12. License

[MIT](LICENSE). The fonts Inter (SIL OFL 1.1) and DejaVu (Bitstream Vera license) are included as images of characters; the list of certificate authorities comes from the Mozilla project (MPL 2.0). Full texts in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
