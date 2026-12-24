"""Shared expectations for the G-Shell QEMU tests (no test runs from here).

C-052: the prompt is the current directory followed by "> ", at the start
of a line. A directory over 28 characters shows as "..." and its last 25.
PROMPT_RE needs that path, so it never matches G-Shell's "> cmd" reprint
or the kernel shell's "tanux> ".

C-053: ls lists names in columns on the console. ls_layout() is the same
reference model as tests/test_ls_columns_pyboy.py, at the PC width.
"""
import re

PROMPT_RE = re.compile(r"(?m)^((?:/|\.\.\.)[^\s>]*)> ")
CONSOLE_COLS = 80


def find_prompt(text):
    """Index of the first G-Shell prompt in TEXT, or -1."""
    match = PROMPT_RE.search(text)
    return match.start() if match else -1


def prompt_dirs(text):
    """Directory shown by every G-Shell prompt in TEXT, in order."""
    return PROMPT_RE.findall(text)


def shown_dir(path):
    """How the prompt shows directory PATH: whole up to 28 characters."""
    return path if len(path) <= 28 else "..." + path[-25:]


def ls_layout(names, width=CONSOLE_COLS):
    """Exact ls console output for NAMES (C-053)."""
    if not names:
        return "(empty)\n"
    count = len(names)
    for rows in range(1, count + 1):
        widths = [max(len(n) for n in names[at:at + rows]) + 2
                  for at in range(0, count, rows)]
        if sum(widths) - 2 < width:
            break
    out = []
    for row in range(rows):
        cells = names[row::rows]
        line = "".join(name.ljust(widths[col])
                       for col, name in enumerate(cells[:-1]))
        out.append(line + cells[-1] + "\n")
    return "".join(out)


def ls_names(blob, label="ls"):
    """Names in one console ls output, which must match the column model."""
    if blob is None:
        raise SystemExit("%s was not reprinted" % label)
    blob = blob.replace("\r", "")
    if blob == "(empty)\n":
        return []
    # Names hold no spaces. Read them back in directory order: down each
    # column, then across.
    grid = [line.split() for line in blob.splitlines()]
    names = []
    for col in range(max((len(cells) for cells in grid), default=0)):
        names.extend(cells[col] for cells in grid if col < len(cells))
    if not names or blob != ls_layout(names):
        raise SystemExit("%s is not the C-053 column layout: %r" % (label, blob))
    return names
