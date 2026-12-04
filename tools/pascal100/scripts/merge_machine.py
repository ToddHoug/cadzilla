#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Merge a project's machine.toml overlay into a pascal100 machine: one file.

pascal100 refuses a board id used twice in one file, so the overlay can't just
be appended to the machine, as altairsim's is. This writes the machine with
the overlay's settings put in place, as text, so the comments and pascal100's
own value forms (bare hex such as `port = C0`, which is not TOML) survive:

  - an overlay [[board]] whose `id` the machine has: each `key = value` replaces
    that key's line in the board's table, or is added after the table's last
    key; a [board.<sub>] table in the overlay does the same in that sub-table
    of the board, or is added at the end of the board when the board lacks it;
  - an overlay [[board]] with an id the machine lacks is a new board: it must
    have a `type`, and its text is added at the end of the file;
  - [[board.<sub>]] (an array of tables, e.g. [[board.drive]]) can't be merged
    by key: it is refused.

Every line the overlay changed or added ends with `# overlay`. The output
starts with a GENERATED header naming both files.

Usage: merge_machine.py <machine.toml> [<overlay.toml>] [-o <out.toml>]
       (no overlay: the machine with only the header added)
Exit status: 0 ok, 1 an overlay it can't merge, 2 bad usage or file.
"""
import argparse
import re
import sys

HEADER = re.compile(r"^\s*(\[\[?)\s*([A-Za-z0-9_.]+)\s*(\]\]?)\s*(#.*)?$")
KEY = re.compile(r"^(\s*)([A-Za-z0-9_]+)(\s*)=\s*(.*?)\s*$")
TAG = "# overlay"


class MergeError(Exception):
    pass


def strip_comment(value):
    """A value's text without a trailing comment (a # outside quotes)."""
    quote = None
    for i, c in enumerate(value):
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == "#":
            return value[:i].rstrip()
    return value.rstrip()


def sections(lines):
    """Split into (header, name, is_array, start, end) runs; the first has header None."""
    out, start, cur = [], 0, (None, None, False)
    for i, line in enumerate(lines):
        m = HEADER.match(line)
        if m and m.group(1) in ("[", "[[") and len(m.group(1)) == len(m.group(3)):
            out.append((*cur, start, i))
            cur, start = (line, m.group(2), m.group(1) == "[["), i
    out.append((*cur, start, len(lines)))
    return out


def keys_in(lines, start, end):
    """{key: line index} for the key lines in lines[start:end]."""
    found = {}
    for i in range(start, end):
        m = KEY.match(lines[i])
        if m and not lines[i].lstrip().startswith("#"):
            found[m.group(2)] = i
    return found


def boards(lines):
    """[(id, start, end, [(name, is_array, start, end), ...])] for each [[board]] block."""
    out, cur = [], None
    for header, name, is_array, start, end in sections(lines):
        if name == "board" and is_array:
            cur = [None, start, end, []]
            out.append(cur)
            k = keys_in(lines, start + 1, end)
            if "id" in k:
                cur[0] = strip_comment(KEY.match(lines[k["id"]]).group(4)).strip("\"'")
        elif cur is not None and name and name.startswith("board."):
            cur[2] = end
            cur[3].append((name, is_array, start, end))
        else:
            cur = None
    return [tuple(b) for b in out]


def overlay_boards(lines):
    """The overlay as [{id, text, keys: [(key, value)], subs: {name: [(key, value)]}}]."""
    out = []
    for header, name, is_array, start, end in sections(lines):
        body = [(m.group(2), m.group(4)) for line in lines[start + 1:end]
                if not line.lstrip().startswith("#") and (m := KEY.match(line))]
        if header is None:
            if body:
                raise MergeError(f"a key before the first [[board]]: {body[0][0]}")
            continue
        if name == "board" and is_array:
            ids = [v for k, v in body if k == "id"]
            if not ids:
                raise MergeError(f"a [[board]] with no id (line {start + 1})")
            out.append({"id": strip_comment(ids[0]).strip("\"'"), "start": start, "end": end,
                        "keys": [(k, v) for k, v in body if k != "id"], "subs": {}})
        elif name.startswith("board.") and not is_array and out:
            out[-1]["end"] = end
            out[-1]["subs"].setdefault(name, []).extend(body)
        else:
            raise MergeError(f"can't merge {header.strip()} (line {start + 1}): only [[board]] "
                             "and [board.<sub>] tables")
    return out


def tagged(lead, value):
    """`<lead><value>  # overlay`, with the overlay's own comment, if any, after the tag."""
    bare = strip_comment(value)
    note = value[len(bare):].strip().lstrip("#").strip()
    return f"{lead}{bare}  {TAG}" + (f" -- {note}" if note else "")


def set_keys(lines, start, end, pairs):
    """Set each (key, value) in the table lines[start:end]; returns the lines added."""
    have = keys_in(lines, start + 1, end)
    added = []
    last = max(have.values(), default=start)
    indent = KEY.match(lines[last]).group(1) if last in have.values() else ""
    for key, value in pairs:
        if key in have:
            m = KEY.match(lines[have[key]])
            lines[have[key]] = tagged(f"{m.group(1)}{key}{m.group(3)}= ", value)
        else:
            added.append(tagged(f"{indent}{key} = ", value))
    lines[last + 1:last + 1] = added
    return len(added)


def merge(machine_lines, overlay_lines):
    lines = list(machine_lines)
    new_text = []
    for ob in overlay_boards(overlay_lines):
        target = next((b for b in boards(lines) if b[0] == ob["id"]), None)
        if target is None:
            if not any(k == "type" for k, _ in ob["keys"]):
                raise MergeError(f"board {ob['id']!r} isn't in the machine, and the overlay "
                                 "gives it no type")
            new_text += ["", f"{TAG}: a board the machine doesn't have"] + \
                overlay_lines[ob["start"]:ob["end"]]
            continue
        bid, bstart, bend, subs = target
        main_end = subs[0][2] if subs else bend
        set_keys(lines, bstart, main_end, ob["keys"])
        for name, pairs in ob["subs"].items():
            bid, bstart, bend, subs = next(b for b in boards(lines) if b[0] == ob["id"])
            sub = [s for s in subs if s[0] == name]
            if any(s[1] for s in sub):
                raise MergeError(f"[{name}] of board {bid!r} is an array of tables in the machine")
            if sub:
                set_keys(lines, sub[0][2], sub[0][3], pairs)
            else:
                indent = "  "
                while bend > bstart and not lines[bend - 1].strip():
                    bend -= 1
                block = ["", f"{indent}[{name}]  {TAG}"] + \
                        [tagged(f"{indent}{k} = ", v) for k, v in pairs]
                lines[bend:bend] = block
    return lines + new_text


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("machine")
    ap.add_argument("overlay", nargs="?")
    ap.add_argument("-o", "--out")
    args = ap.parse_args()
    try:
        machine = open(args.machine, encoding="utf-8").read().splitlines()
        overlay = open(args.overlay, encoding="utf-8").read().splitlines() if args.overlay else []
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        merged = merge(machine, overlay)
    except MergeError as e:
        print(f"error: {args.overlay}: {e}", file=sys.stderr)
        return 1
    head = ["# GENERATED by tools/pascal100/scripts/sync_pristine.sh -- do not edit.",
            f"# The machine is {args.machine}",
            (f"# with the overlay {args.overlay} merged in: the lines it set end with `{TAG}`."
             if args.overlay else "# (no project overlay)."),
            "# The pristine machine's own comments follow. CONFIG LOAD this file.", ""]
    text = "\n".join(head + merged) + "\n"
    if args.out:
        open(args.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
