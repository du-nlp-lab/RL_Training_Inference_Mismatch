#!/usr/bin/env python3
"""Make a "blog" version of the notebook that reads like the website.

    training_inference_mismatch.ipynb  ──▶  training_inference_mismatch_blog.ipynb

The main notebook stays the single source; this copy is generated from it, so re-run this script after editing.
What changes in the copy (the same rules the website uses):
  * each equation figure listed in figures/replaces.yaml takes the place of the displayed $$ … $$ equation it
    annotates, and that equation is dropped (the main notebook keeps both);
  * every equation figure gets a "**Figure N.** caption" line (captions from figures/captions.yaml), numbered in
    page order like the website;
  * the hero cell at the top (tag hero) shows its pictures without numbers or captions; Figure 8 is numbered where
    it belongs in the text;
  * cells the website hides (tag remove-cell) are kept, because later cells need them to run, but start collapsed.

Usage:  python scripts/make_blog_notebook.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "training_inference_mismatch.ipynb"
OUT = ROOT / "training_inference_mismatch_blog.ipynb"
FIG = ROOT / "figures"
IMG = re.compile(r"!\[([^\]]*)\]\(attachment:([\w.-]+?)\.png\)")
SCALE = float((yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8")) or {}).get("page", {}).get("figure_scale", 1.3))
MAX_WIDTH = 880                                       # px, about the website's column width


def text_of(c: dict) -> str:
    return "".join(c["source"]) if isinstance(c["source"], list) else c["source"]


def blog(nb: dict) -> dict:
    """The blog version of the notebook `nb` (changed in place and returned)."""
    rules = yaml.safe_load((FIG / "replaces.yaml").read_text(encoding="utf-8")) or []
    captions = yaml.safe_load((FIG / "captions.yaml").read_text(encoding="utf-8")) or {}
    is_eq_figure = lambda stem: (FIG / "src" / f"{stem}.tex").exists()

    replaced = 0
    for cell in nb["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        s = text_of(cell)
        for rule in rules:
            piece, stems = rule["equation"], rule["figures"]
            if piece not in s:
                continue
            # the displayed equation that contains `piece`
            blocks = [m for m in re.finditer(r"\$\$(.+?)\$\$", s, flags=re.S) if piece in m.group(1)]
            if len(blocks) != 1:
                raise SystemExit(f"{stems}: expected one displayed equation containing {piece!r}, found {len(blocks)}")
            # take the figure lines out of their current place (same cell)
            lines = []
            for stem in stems:
                m = re.search(rf"!\[[^\]]*\]\(attachment:{re.escape(stem)}\.png\)", s)
                if m is None:
                    raise SystemExit(f"{stem}: figure is not in the same cell as its equation")
                lines.append(m.group(0))
                s = s[:m.start()] + s[m.end():]
            eq = next(m for m in re.finditer(r"\$\$(.+?)\$\$", s, flags=re.S) if piece in m.group(1))
            s = s[:eq.start()].rstrip(" ") + "\n\n" + "\n".join(lines) + "\n\n" + s[eq.end():].lstrip(" \n")
            replaced += 1
        s = re.sub(r"\n{3,}", "\n\n", s)
        cell["source"] = s.splitlines(keepends=True)

    # captions under every equation figure, numbered in page order
    n = 0
    for cell in nb["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        s = text_of(cell)
        hero = "hero" in cell.get("metadata", {}).get("tags", [])

        def add_caption(m: re.Match) -> str:
            nonlocal n
            stem = m.group(2)
            if not is_eq_figure(stem):
                return m.group(0)
            if not hero:
                n += 1
            # same size as on the website: natural size (from the SVG, in pt) x figure_scale, at most the column width
            svg = (FIG / "svg" / f"{stem}.svg").read_text(encoding="utf-8")[:800]
            w = re.search(r'\swidth="([\d.]+)pt"', svg)
            width = min(MAX_WIDTH, round(float(w.group(1)) * 4 / 3 * SCALE)) if w else MAX_WIDTH
            alt = m.group(1).replace('"', "&quot;")
            # the image is embedded in the <img> tag itself: an "attachment:" URL inside HTML is not resolved by every
            # viewer (nbconvert, Colab), while a data URI is shown everywhere
            data = (cell.get("attachments") or {}).get(f"{stem}.png", {}).get("image/png")
            data = "".join(data) if isinstance(data, list) else data
            if not data:
                raise SystemExit(f"{stem}: no embedded PNG in its cell (run scripts/embed_figures.py)")
            used.add(f"{stem}.png")
            if hero:                                    # the hero shows the picture only
                return (f'<div align="center" style="text-align:center"><img src="data:image/png;base64,{data}" '
                        f'alt="{alt}" width="{width}" style="display:inline-block; margin:0 auto"></div>\n')
            img = (f'<div align="center" style="text-align:center"><img src="data:image/png;base64,{data}" '
                   f'alt="{alt}" width="{width}" style="display:inline-block; margin:0 auto"></div>')
            cap = " ".join(str(captions.get(stem, m.group(1))).split())
            title = re.match(r"\*\*(.+?)\*\*\s*(.*)", cap)           # "**Title.** rest" -> "**Figure N. Title.** rest"
            label = f"**Figure {n}. {title.group(1)}** {title.group(2)}" if title else f"**Figure {n}.** {cap}"
            return f"{img}\n\n{label.rstrip()}\n"

        used: set[str] = set()
        s = IMG.sub(add_caption, s)
        s = re.sub(r"\n{3,}", "\n\n", s)
        cell["source"] = s.splitlines(keepends=True)
        if cell.get("attachments"):                     # these figures now live in their <img> tags
            cell["attachments"] = {k: v for k, v in cell["attachments"].items() if k not in used}
            if not cell["attachments"]:
                del cell["attachments"]

    # formulas in table cells stay on one line, as on the website (Jupyter would break them inside narrow columns)
    nowrap = lambda m: f'<span style="white-space:nowrap">{m.group(0)}</span>'
    for cell in nb["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        lines = text_of(cell).split("\n")
        lines = [re.sub(r"(?<!\\)\$[^$\n]+?(?<!\\)\$", nowrap, ln) if ln.lstrip().startswith("|") else ln
                 for ln in lines]
        cell["source"] = "\n".join(lines).splitlines(keepends=True)

    # cells the website hides: keep (later cells need them) but start collapsed
    hidden = 0
    for cell in nb["cells"]:
        tags = cell.get("metadata", {}).get("tags", [])
        if "remove-cell" in tags:
            cell["metadata"].setdefault("jupyter", {}).update({"source_hidden": True, "outputs_hidden": True})
            hidden += 1
    blog.stats = (replaced, n, hidden)
    return nb


def main() -> int:
    nb = blog(json.loads(SRC.read_text(encoding="utf-8")))
    replaced, n, hidden = blog.stats
    OUT.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{OUT.name}: {replaced} equations replaced by figures, {n} figure captions, {hidden} cells collapsed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
