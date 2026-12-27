"""Cuts the power at every single sector write, in two write orders: after the restart, every file must be exactly as it was before
or after the operation in progress, and an operation reported as done must have survived. Then: a disk that fails, that rots, or that
was damaged. Usage: storage.py bridge   (bridge: storage_bridge.bn)"""

import struct
import subprocess
import sys

NEVER = 0xFFFFFFFF
FULL = 16384


def run(bridge, operations, cut=NEVER, flags=0):
    """(answers of the operations, state after the restart as a set of lines, sectors written)"""
    data = struct.pack("<IB", cut, flags) + b"".join(struct.pack("<cBHB", *operation) for operation in operations)
    done = subprocess.run([bridge], input=data, capture_output=True, timeout=60)
    assert done.returncode == 0, done
    before, after = done.stdout.decode().split("--- restart\n")
    *answers, sectors = before.strip().split("\n")
    return answers, frozenset(after.strip().split("\n")), int(sectors.split()[1])


def write(who, size, letter):
    return (b"w", who, size, ord(letter))


def erase(who):
    return (b"d", who, 0, 0)


STORY = [
    write(1, FULL, "a"),  # new file
    write(2, 5000, "b"),
    write(1, 9000, "c"),  # shorter than before
    write(1, FULL, "d"),  # longer
    erase(2),
    write(3, 700, "e"),  # takes the place of the deleted file
    write(3, 700, "f"),  # same size
]


def power_cuts(bridge):
    states = [run(bridge, STORY[:k])[1] for k in range(len(STORY) + 1)]
    total, bad = run(bridge, STORY)[2], 0
    for flags in (0, 1):
        for cut in range(total + 1):
            answers, state, _ = run(bridge, STORY, cut, flags)
            done = sum(a in ("written", "deleted") for a in answers)
            if state not in states[done : done + 2]:
                bad += 1
                print(f"BAD  cut after {cut} sectors, {done} operations confirmed: {sorted(state)}")
    print(f"{2 * (total + 1)} power cuts, {bad} mixture(s) or loss(es)")
    return bad


def first_start(bridge):
    bad, cuts = 0, range(0, 700, 7)
    for cut in cuts:
        _, state, _ = run(bridge, [], cut, 2)
        bad += "disk true" not in state or any("unreadable" in line for line in state)
    print(f"{len(cuts)} power cuts during the first start, {bad} unusable disk(s)")
    return bad


def main():
    bridge = sys.argv[1]
    bad = power_cuts(bridge) + first_start(bridge)

    def check(name, ok):
        nonlocal bad
        bad += not ok
        print("ok  " if ok else "BAD ", name)

    answers, state, _ = run(
        bridge, [write(1, 100, "a"), (b"f", 0, 0, 1), write(1, 200, "b"), erase(1), (b"f", 0, 0, 0)]
    )
    check(
        "a failing disk is reported, the old content stays",
        answers[1:] == ["refused"] * 2 and "file1 100 97 whole" in state,
    )
    _, state, _ = run(bridge, [write(1, 100, "a"), *((b"x", slot, 0, 0) for slot in range(33))])
    check("rotten content is detected, never shown as sound", "file1 unreadable" in state)
    _, state, _ = run(bridge, [write(1, 100, "a"), (b"z", 0, 0, 0)])
    check("a damaged directory is not reformatted", state == {"disk false"})
    _, state, _ = run(bridge, [write(n, 10, "a") for n in range(1, 40)] + [write(5, 20, "b")])
    check("a full disk can still rewrite its files", "file5 20 98 whole" in state)
    print(bad, "failure(s)")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
