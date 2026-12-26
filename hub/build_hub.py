"""Check hub/current.json and build CURRENT.md from it.

Usage: python3 hub/build_hub.py
Edit current.json, never CURRENT.md. Standard library only.
"""
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "hub" / "current.json"
OUTPUT = ROOT / "CURRENT.md"
LEVELS = ("now", "soon", "later")
MAX_NOW = 10


def problems(data):
    """Return a list of plain-English problems. An empty list means the data is fine."""
    found = [f"missing section: {k}" for k in ("updated", "rule", "facts", "open") if k not in data]
    if found:
        return found
    for fact in data["facts"]:
        missing = {"area", "name", "value", "as_of"} - set(fact)
        if missing:
            found.append(f"fact {fact.get('name', '?')!r} is missing {sorted(missing)}")
    for item in data["open"]:
        label = item.get("title", "?")
        missing = {"area", "sev", "title", "detail", "added", "due"} - set(item)
        if missing:
            found.append(f"item {label!r} is missing {sorted(missing)}")
            continue
        if item["sev"] not in LEVELS:
            found.append(f"item {label!r} has unknown priority {item['sev']!r}")
        for field in ("added", "due"):
            if field == "due" and item[field] is None:
                continue
            try:
                datetime.date.fromisoformat(item[field])
            except (TypeError, ValueError):
                found.append(f"item {label!r} has a bad {field} date")
    if sum(i.get("sev") == "now" for i in data["open"]) > MAX_NOW:
        found.append(f"more than {MAX_NOW} items are marked 'now'")
    return found


def render(data):
    """Return the text of CURRENT.md."""
    out = ["# Current facts",
           f"*Generated from `hub/current.json` on {data['updated']}. Edit that file, not this one.*",
           "", f"**{data['rule']}**"]
    for area in sorted({f["area"] for f in data["facts"]}):
        out += ["", f"## {area}"]
        out += [f"- **{f['name']}:** {f['value']} *({f['as_of']})*" for f in data["facts"] if f["area"] == area]
    out += ["", "## Open items"]
    for item in sorted(data["open"], key=lambda i: (LEVELS.index(i["sev"]), i["due"] or "9999")):
        due = f" Due {item['due']}." if item["due"] else ""
        out.append(f"- **[{item['sev']}] {item['area']}: {item['title']}.** {item['detail']}{due}")
    return "\n".join(out) + "\n"


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    found = problems(data)
    if found:
        sys.exit("CURRENT.md was not rebuilt:\n- " + "\n- ".join(found))
    OUTPUT.write_text(render(data), encoding="utf-8")
    print(f"Wrote CURRENT.md: {len(data['facts'])} facts, {len(data['open'])} open items")


if __name__ == "__main__":
    main()
