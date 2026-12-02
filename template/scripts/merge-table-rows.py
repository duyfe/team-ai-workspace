#!/usr/bin/env python3
"""Git merge driver for table files edited row by row (progress.md, plan.md).

Git's built-in merge raises a conflict when two people change *adjacent* lines, e.g. one dev
updates the A-2 row and another the A-3 row right below it. Table rows are independent, so
this driver does a line-level 3-way merge where only changes to the *same* base lines
conflict:

- changes on different lines (adjacent or not)        -> both applied
- both sides made the same change                      -> applied once
- both sides inserted different lines at the same spot -> both kept (ours, then theirs)
- both sides changed the same line(s) differently      -> conflict markers, exit 1

Registered by scripts/share.sh (git config merge.table-rows.driver) and selected per file
in .gitattributes. Usage (called by git): merge-table-rows.py %O %A %B [%L]
  %O base, %A ours (result is written here), %B theirs, %L conflict marker size.
Standard library only.
"""
import difflib
import sys


def read_lines(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().splitlines(keepends=True)


def hunks(base, other, side):
    """Changes of `other` against `base` as (start, end, new_lines, side) over base indices."""
    sm = difflib.SequenceMatcher(None, base, other, autojunk=False)
    return [(i1, i2, other[j1:j2], side) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


def apply(base, start, end, group):
    """Base[start:end] with one side's hunks of `group` applied."""
    out, pos = [], start
    for s, e, new, _ in group:
        out += base[pos:s] + new
        pos = e
    return out + base[pos:end]


def merge(base, ours, theirs, marker_size=7):
    all_hunks = sorted(hunks(base, ours, "ours") + hunks(base, theirs, "theirs"), key=lambda h: (h[0], h[1]))

    # Group hunks that touch the same base lines. Hunks that only meet at a boundary
    # (one ends where the next starts) stay separate, which is what avoids the
    # adjacent-row conflicts. Two insertions at the same point are grouped.
    groups = []
    for h in all_hunks:
        if groups:
            g = groups[-1]
            g_end = max(x[1] for x in g)
            same_insert_point = h[0] == h[1] == g_end and any(x[0] == x[1] == g_end for x in g)
            if h[0] < g_end or same_insert_point:
                g.append(h)
                continue
        groups.append([h])

    out, pos, conflicts = [], 0, 0
    for g in groups:
        start, end = min(x[0] for x in g), max(x[1] for x in g)
        out += base[pos:start]
        pos = end
        mine = [x for x in g if x[3] == "ours"]
        yours = [x for x in g if x[3] == "theirs"]
        if not mine or not yours:
            out += apply(base, start, end, g)
            continue
        a, b = apply(base, start, end, mine), apply(base, start, end, yours)
        if a == b:
            out += a
        elif start == end:  # both only inserted lines at the same point
            out += a + b
        else:
            conflicts += 1
            nl = lambda lines: lines + ["\n"] if lines and not lines[-1].endswith("\n") else lines
            out += ["<" * marker_size + " ours\n"] + nl(a)
            out += ["|" * marker_size + " base\n"] + nl(base[start:end])
            out += ["=" * marker_size + "\n"] + nl(b)
            out += [">" * marker_size + " theirs\n"]
    out += base[pos:]
    return out, conflicts


def main(argv):
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    base_p, ours_p, theirs_p = argv[1:4]
    marker = int(argv[4]) if len(argv) > 4 and argv[4].isdigit() else 7
    result, conflicts = merge(read_lines(base_p), read_lines(ours_p), read_lines(theirs_p), marker)
    with open(ours_p, "w", encoding="utf-8", newline="") as f:
        f.writelines(result)
    return 1 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
