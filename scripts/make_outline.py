#!/usr/bin/env python3
"""Write the linked outline at the top of the notebook, and the anchors it links to.

For every Part (#) and section (##) heading, except the title:
  * an anchor line `<a id="ID" name="ID"></a>` right above the heading, so `#ID` links work in Jupyter;
    ID is the id the website gives that heading (same rule as website/build.py), so the same link works there;
  * one entry in the outline: a nested list of links between `<!-- outline:start -->` and `<!-- outline:end -->`.

Run it after adding, removing or renaming a Part or a section. It is idempotent, and tests/test_outline.py fails
when the committed notebook is out of date.

Usage:  python scripts/make_outline.py
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
import build  # noqa: E402

NB = ROOT / "training_inference_mismatch.ipynb"
START, END = "<!-- outline:start -->", "<!-- outline:end -->"
HEADING = re.compile(r"^(?:<a id=\"[\w-]+\" name=\"[\w-]+\"></a>\n)?(#{1,2}) +(.+)$", re.M)
text = lambda c: "".join(c["source"]) if isinstance(c["source"], list) else c["source"]  # noqa: E731


def heading_text(md: str) -> str:
    """The heading as the website reads it: rendered inline, tags dropped."""
    return html.unescape(re.sub(r"<[^>]+>", "", build.MD.renderInline(md))).strip()


def site_id(label: str, used: set[str]) -> str:
    slug = build.slugify(label)                      # level 1 and 2: the heading's own slug (build.build, step 3)
    if slug[0].isdigit():
        slug = "sec-" + slug
    return build.unique(slug, used)


def apply(nb: dict) -> dict:
    used: set[str] = set()
    entries, title_seen = [], False
    for cell in nb["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        s = text(cell)

        def anchor(m: re.Match) -> str:
            nonlocal title_seen
            hashes, md = m.group(1), m.group(2)
            if hashes == "#" and not title_seen:          # the title: it becomes the page header, not a section
                title_seen = True
                return f"{hashes} {md}"
            label = heading_text(md)
            hid = site_id(label, used)
            entries.append((len(hashes), label, hid))
            return f'<a id="{hid}" name="{hid}"></a>\n{hashes} {md}'

        new = HEADING.sub(anchor, s)
        if new != s:
            cell["source"] = new.splitlines(keepends=True)

    lines = []
    for level, label, hid in entries:
        link = f"[{label}](#{hid})"
        lines.append(f"- **{link}**" if level == 1 else f"  - {link}")
    block = START + "\n" + "\n".join(lines) + "\n" + END
    cell = next((c for c in nb["cells"] if START in text(c)), None)
    if cell is None:
        raise SystemExit(f"no {START} … {END} block in the notebook: add one where the outline goes")
    s = text(cell)
    s = s[:s.index(START)] + block + s[s.index(END) + len(END):]
    cell["source"] = s.splitlines(keepends=True)
    return nb


def main() -> int:
    raw = NB.read_text(encoding="utf-8")
    nb = apply(json.loads(raw))
    out = json.dumps(nb, ensure_ascii=False, indent=1) + "\n"
    if out != raw:
        NB.write_text(out, encoding="utf-8")
        print(f"{NB.name}: outline and anchors updated")
    else:
        print(f"{NB.name}: outline up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
