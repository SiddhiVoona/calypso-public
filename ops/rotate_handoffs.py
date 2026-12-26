"""Rotate ops/handoffs.md so every unattended run can read all of Open again.

Usage:
    python3 ops/rotate_handoffs.py            # rotate with today's date
    python3 ops/rotate_handoffs.py --today 2026-01-06
    python3 ops/rotate_handoffs.py --dry-run  # print counts, write nothing

What it does (the file keeps its header text, `## Open` and `## Done` headings, one `- ` line per item):
  1. Every line under Done moves to the archive.
  2. Every Open line marked finished moves to the archive. "Marked" means an upper-case DONE, RESOLVED or
     CLOSED right after "[", "-> " or ": ", as in `[DONE evening 18:10: ...]`, `-> DONE 2026-01-04` or
     `[~11:15 evening: RESOLVED, ...]`. Words inside a sentence ("doc marked done", "no DONE yet")
     do not count.
  3. Every Open line older than MAX_AGE_DAYS (7) moves to the archive. A line's date is the first
     YYYY-MM-DD in it; a line with no date takes the date of the dated line above it.
  4. Any Open line left that is longer than MAX_LEN (600) characters is cut to 600 plus " ...[trimmed]".
     The full original goes to the archive first, so nothing is lost.
  5. Handoff lines that strayed into the header (above `## Open`) are treated like Open lines.

The archive is ops/handoffs-archive-<YYYY-MM>.md (month of the run), appended to, never rewritten.
Running it twice in a row changes nothing the second time (idempotent). It never deletes text: every
line it removes from handoffs.md is written to the archive in the same run, archive first.
"""
import datetime
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HANDOFFS = f"{ROOT}/ops/handoffs.md"
MAX_AGE_DAYS = 7
MAX_LEN = 600
TRIM_MARK = " ...[trimmed]"

DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
MARKED = re.compile(r"(\[~?|-> |: )(DONE|RESOLVED|CLOSED)\b")   # upper-case, right after "[", "-> " or ": "
HANDOFF = re.compile(r"^- .*\d{4}-\d{2}-\d{2}.*->")          # a dated "from -> owner" line


def archive_path(today):
    return f"{ROOT}/ops/handoffs-archive-{today:%Y-%m}.md"


def line_date(line):
    m = DATE.search(line)
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def is_marked(line):
    return bool(MARKED.search(line))


def rotate(text, today):
    """Return (new_text, moved, stats). `moved` maps a reason to the list of full original lines."""
    lines = text.split("\n")
    try:
        o = next(i for i, l in enumerate(lines) if l.strip() == "## Open")
        d = next(i for i, l in enumerate(lines) if l.strip() == "## Done" and i > o)
    except StopIteration:
        raise SystemExit("handoffs file needs a '## Open' heading followed by a '## Done' heading")
    cutoff = today - datetime.timedelta(days=MAX_AGE_DAYS)
    moved = {"done": [], "open-marked": [], "open-old": [], "trimmed-original": []}

    header = []
    for l in lines[:o]:
        if HANDOFF.match(l) and (is_marked(l) or (line_date(l) or today) < cutoff):
            moved["open-marked" if is_marked(l) else "open-old"].append(l)
        else:
            header.append(l)

    keep, last = [], None
    for l in lines[o + 1:d]:
        if not l.strip():
            continue
        when = line_date(l) or last
        if line_date(l):
            last = line_date(l)
        if is_marked(l):
            moved["open-marked"].append(l)
        elif when is not None and when < cutoff:
            moved["open-old"].append(l)
        else:
            if len(l) > MAX_LEN and not l.endswith(TRIM_MARK):
                moved["trimmed-original"].append(l)
                l = l[:MAX_LEN] + TRIM_MARK
            keep.append(l)

    moved["done"] = [l for l in lines[d + 1:] if l.strip()]
    while header and not header[-1].strip():
        header.pop()
    new = "\n".join(header + ["", "## Open"] + keep + ["", "## Done", ""])
    stats = {k: len(v) for k, v in moved.items()}
    stats["open-kept"] = len(keep)
    return new, moved, stats


def archive_block(moved, today):
    """Text appended to the archive for one run, or '' when nothing moved."""
    titles = [("done", "Done"), ("open-marked", "Open, marked done/resolved/closed"),
              ("open-old", f"Open, older than {MAX_AGE_DAYS} days"),
              ("trimmed-original", f"Full text of Open lines trimmed to {MAX_LEN} characters")]
    if not any(moved[k] for k, _ in titles):
        return ""
    out = [f"\n## Moved {today.isoformat()} (rotate_handoffs.py)"]
    for k, title in titles:
        if moved[k]:
            out += [f"\n### {title} ({len(moved[k])})"] + moved[k]
    return "\n".join(out) + "\n"


def main(argv):
    today = datetime.date.today()
    if "--today" in argv:
        today = datetime.date.fromisoformat(argv[argv.index("--today") + 1])
    text = open(HANDOFFS, encoding="utf-8").read()
    new, moved, stats = rotate(text, today)
    block = archive_block(moved, today)
    print(f"handoffs: {len(text.encode())} -> {len(new.encode())} bytes; " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    if "--dry-run" in argv or new == text:
        return
    if block:
        path = archive_path(today)
        fresh = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as w:        # archive first, so a crash can't lose lines
            if fresh:
                w.write(f"# Handoffs archive, {today:%Y-%m}\n\nLines moved out of `ops/handoffs.md` by `ops/rotate_handoffs.py`. Full text, never edited.\n")
            w.write(block)
    tmp = HANDOFFS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as w:
        w.write(new)
    os.replace(tmp, HANDOFFS)


if __name__ == "__main__":
    main(sys.argv[1:])
