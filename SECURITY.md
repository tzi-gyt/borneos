# Security

BorneOS is a demonstration. It has had no external security review and has never run on a real PC: put nothing sensitive in it.

## What counts as a vulnerability

- A web page, an image or a network packet that crashes the system, reads memory or gets around a certificate check.
- A studio program or an extension that leaves its area, exceeds its proven duration, or lets a site learn what you type or the names of your files.
- A request to a third party that the browser should have blocked, or anything that identifies a user.
- A file lost or mixed in a way [section 5 of the README](README.md#5-files-and-durability) rules out.

A program accepted by the Borne compiler although it breaks a guarantee belongs to the repository of the language.

## Reporting

Open a private security advisory on the GitHub repository, with the steps to reproduce and the output of the serial port.

## Known weaknesses

- The supplied applications share the privileges of the kernel. Only the compiler keeps them apart.
- Extensions and studio programs share one unprivileged area.
- The files are not encrypted.
- Certificate revocation is not checked.
