"""Point every hardcoded upstream endpoint at this project instead.

Usage: python scripts/rebrand_urls.py [--apply]

The rename pass deliberately skipped URLs, because a blind rename would have
produced dead links. This pass decides each one: release/update feeds and the
skin plaza move to this fork's own addresses, so a WanZai install can never be
"updated" into the real KuroCat.

The endpoints do not exist yet (no releases, no plaza), and every consumer in
the app already treats a 404 as "nothing available", which is the intent.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    ROOT / "src-tauri" / "src" / "updater.rs",
    ROOT / "src-tauri" / "src" / "lib.rs",
    ROOT / "src-tauri" / "src" / "mcp.rs",
    ROOT / "src" / "main.ts",
    ROOT / "src" / "menuMain.ts",
    ROOT / "src" / "menuInlineSkills.ts",
    ROOT / "src" / "obsMain.ts",
    ROOT / "src" / "wardrobeCodec.ts",
]

MAP = [
    ("https://kurocat.org/releases/latest.json", "https://panda9589.github.io/wanzai-pet/releases/latest.json"),
    ("https://cnb.cool/kurocat/KuroCat/-/git/raw/main/latest.json", "https://panda9589.github.io/wanzai-pet/releases/latest.json"),
    ("https://qianyi.one/kurocat/releases/latest.json", "https://panda9589.github.io/wanzai-pet/releases/latest.json"),
    ("https://api.github.com/repos/qianyiai/KuroCat/releases/latest", "https://api.github.com/repos/panda9589/wanzai-pet/releases/latest"),
    ("https://github.com/qianyiai/KuroCat/releases/download", "https://github.com/panda9589/wanzai-pet/releases/download"),
    ("https://github.com/qianyiai/KuroCat/releases/latest", "https://github.com/panda9589/wanzai-pet/releases/latest"),
    ("https://github.com/qianyiai/KuroCat/releases/tag", "https://github.com/panda9589/wanzai-pet/releases/tag"),
    ("https://github.com/qianyiai/KuroCat-Skills", "https://github.com/panda9589/wanzai-pet"),
    ("https://github.com/qianyiai/KuroCat", "https://github.com/panda9589/wanzai-pet"),
    ("https://cnb.cool/kurocat/KuroCat/-/releases/download", "https://panda9589.github.io/wanzai-pet/releases"),
    ("https://cnb.cool/kurocat/", "https://panda9589.github.io/wanzai-pet/"),
    ("https://qianyi.one/kurocat/", "https://panda9589.github.io/wanzai-pet/"),
    ("https://kurocat.org/releases", "https://panda9589.github.io/wanzai-pet/releases"),
    ("https://kurocat.org/skins", "https://panda9589.github.io/wanzai-pet/skins"),
    ("https://kurocat.org/skills/", "https://panda9589.github.io/wanzai-pet/skills/"),
    ("https://kurocat.org/changelog", "https://panda9589.github.io/wanzai-pet/changelog"),
    ("https://kurocat.org/", "https://panda9589.github.io/wanzai-pet/"),
    ("https://kurocat.org", "https://panda9589.github.io/wanzai-pet"),
]


def main():
    apply = "--apply" in sys.argv
    total = 0
    for path in FILES:
        if not path.exists():
            continue
        with open(path, "r", encoding="utf-8", newline="") as fh:
            text = fh.read()
        new = text
        hits = 0
        for old, modern in MAP:
            hits += new.count(old)
            new = new.replace(old, modern)
        if hits == 0 or new == text:
            continue
        total += hits
        print(f"  {path.relative_to(ROOT)}: {hits} urls")
        if apply:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
    print(f"{'applied' if apply else 'dry run'}: {total} urls")


if __name__ == "__main__":
    main()