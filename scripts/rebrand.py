"""One-off rebrand pass: strip the upstream name from our own code.

Usage: python scripts/rebrand.py [--apply]

Anything pointing at the upstream project (kurocat.org, qianyiai, cnb.cool,
qianyi.one) is deliberately skipped: those are external service endpoints and
update feeds that need a product decision, not a blind rename. Everything else
- identifiers, UI copy, window titles, storage keys, log tags - is renamed so
neither the code nor the interface claims to be KuroCat.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [ROOT / "src", ROOT / "src-tauri" / "src"]
EXTRA = [ROOT / "index.html", ROOT / "src-tauri" / "tauri.conf.json"]

SKIP = ("kurocat.org", "qianyiai", "cnb.cool", "qianyi.one")
SUBS = [
    ("KuroCat Live", "WanZai Live"),
    ("KuroCat Menu", "WanZai Menu"),
    ("KuroCat Wardrobe", "WanZai Wardrobe"),
    ("Kuro Cat", "WanZai"),
    ("KuroCat", "WanZai"),
    ("KUROCAT", "WANZAI"),
    ("kurocat", "wanzai"),
]
PATTERN = re.compile(r"KuroCat Live|KuroCat Menu|KuroCat Wardrobe|Kuro Cat|KuroCat|KUROCAT|kurocat", re.IGNORECASE)


def files():
    for base in TARGETS:
        for p in base.rglob("*"):
            if p.suffix in {".ts", ".tsx", ".rs", ".html", ".css", ".json"} and p.is_file():
                if any(part in {"node_modules", "target", "dist"} for part in p.parts):
                    continue
                yield p
    for p in EXTRA:
        if p.exists():
            yield p


def rebrand_line(line: str) -> str:
    if any(token in line for token in SKIP):
        return line
    out = line
    for old, new in SUBS:
        out = out.replace(old, new)
    # mixed case leftovers such as "kuroCat"
    out = re.sub(r"(?i)kurocat", "WanZai", out)
    return out


def main():
    apply = "--apply" in sys.argv
    changed_files = 0
    changed_lines = 0
    for path in files():
        try:
            with open(path, "r", encoding="utf-8", newline="") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            continue
        if not PATTERN.search(text):
            continue
        lines = text.splitlines(keepends=True)
        new_lines = [rebrand_line(l) for l in lines]
        diff = sum(1 for a, b in zip(lines, new_lines) if a != b)
        if diff == 0:
            continue
        changed_files += 1
        changed_lines += diff
        print(f"  {path.relative_to(ROOT)}: {diff} lines")
        if apply:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write("".join(new_lines))
    print(f"{'applied' if apply else 'dry run'}: {changed_files} files, {changed_lines} lines")


if __name__ == "__main__":
    main()