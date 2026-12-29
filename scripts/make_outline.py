#!/usr/bin/env python3
"""Write the linked outline at the top of the notebook, and the anchors it links to.

For every Part (#) and section (##) heading, except the title:
  * an anchor line `<a id="ID" name="ID"></a>` right above the heading, so `#ID` links work in Jupyter;
    ID is the id the website gives that heading (same rule as website/build.py), so the same link works there;
  * one entry in the outline: a nested list of links between `<!-- outline:start -->` and `<!-- outline:end -->`;
  * the same anchor above each numbered sub-section (### 5.2 …), so the text can link to it;
  * cross-references in the text ("Section 5", "Section 0.4", "Part II", "Appendix A") become links to them.

A cell tagged `no-outline` (the Acknowledgements) gets no anchor and no entry. The ### headings of cells tagged
`outline-intro` (the introduction) get an anchor only: the website lists them in the sidebar as the "Introduction"
group (build.INTRO_LABEL), and the outline here, which sits inside the introduction, leaves them out.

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
HEADING = re.compile(r"^(?:<a id=\"[\w-]+\" name=\"[\w-]+\"></a>\n)?(#{1,2}|###) +(.+)$", re.M)
NUMBERED = re.compile(r"\d+\.\d+ ")
REF = re.compile(r"(?<!\[)\b(Section (\d+(?:\.\d+)?)|Part (0|IV|III|II|I)|Appendix ([A-E]))\b(?![^\[]*\]\(#)")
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
        if cell["cell_type"] != "markdown" or "no-outline" in cell.get("metadata", {}).get("tags", []):
            continue                                   # a cell tagged no-outline (Acknowledgements) is left out
        s = text(cell)
        intro = "outline-intro" in cell.get("metadata", {}).get("tags", [])

        def anchor(m: re.Match) -> str:
            nonlocal title_seen
            hashes, md = m.group(1), m.group(2)
            if hashes == "#" and not title_seen:          # the title: it becomes the page header, not a section
                title_seen = True
                return f"{hashes} {md}"
            label = heading_text(md)
            if hashes == "###" and intro and title_seen and not NUMBERED.match(md):   # the introduction group
                hid = site_id(label, used)
                first = not any(e[3] for e in entries)
                entries.append((1, build.INTRO_LABEL, hid, True) if first else (2, label, hid, True))
                return f'<a id="{hid}" name="{hid}"></a>\n{hashes} {md}'
            if hashes == "###" and not NUMBERED.match(md):
                return m.group(0)       # other sub-headings ("Code", "Algorithm Details", …): no anchor
            if hashes == "###":         # a numbered sub-section: the website prefixes its section's number
                hid = build.unique("sec-" + label.split(".")[0] + "-" + build.slugify(label), used)
                return f'<a id="{hid}" name="{hid}"></a>\n{hashes} {md}'
            hid = site_id(label, used)
            entries.append((len(hashes), label, hid, False))
            return f'<a id="{hid}" name="{hid}"></a>\n{hashes} {md}'

        new = HEADING.sub(anchor, s)
        if new != s:
            cell["source"] = new.splitlines(keepends=True)

    # cross-references in the text: "Section 5" -> the section numbered 5, "Part II" -> Part II, "Appendix A" -> A
    targets = {}
    for cell in nb["cells"]:
        for hid, hashes, md in re.findall(r'<a id="([\w-]+)" name="[\w-]+"></a>\n(#+) +(.+)', text(cell)):
            label = heading_text(md)
            m = re.match(r"(Part (?:0|IV|III|II|I)|Appendix|\d+(?:\.\d+)?|[A-E])\b", label)
            if m:
                key = m.group(1)
                key = f"Section {key}" if key[0].isdigit() else f"Appendix {key}" if len(key) == 1 else key
                targets.setdefault(key, hid)

    def link(m: re.Match) -> str:
        hid = targets.get(m.group(1))
        if hid is None:
            raise SystemExit(f"{m.group(1)!r} is referred to in the text, but no heading has that number")
        return f"[{m.group(1)}](#{hid})"

    for cell in nb["cells"]:
        if cell["cell_type"] != "markdown" or START in text(cell):
            continue
        lines = text(cell).split("\n")
        new = [ln if ln.lstrip().startswith(("#", "<a id=")) else REF.sub(link, ln) for ln in lines]
        if new != lines:
            cell["source"] = "\n".join(new).splitlines(keepends=True)

    lines = []
    for level, label, hid, intro_entry in entries:
        if intro_entry:
            continue                    # sidebar only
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
