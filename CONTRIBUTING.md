# Contributing to BorneOS

The most useful contributions:

- a test on a real PC, which is the biggest gap today; USB and UEFI support;
- a flaw in the trusted zone, the ring 3 isolation, the extensions, the file system or the browser, with the way to reproduce it;
- for a crash, the output of the serial port, which `./run.sh` prints in the terminal.

[Section 2 of the README](README.md#2-build-it) explains how to build. [Section 10](README.md#10-tests) lists the tests: run the ones that cover what you change.

## Rules

- The trusted zone stays small: a new `trusted` function needs a reason.
- A change to the file system passes `tests/storage.py`.
- Comments say why, not what. Python is formatted with `black -l 120`.
- Changes to the compiler, the library or the studio programs go to the repository of the language.
