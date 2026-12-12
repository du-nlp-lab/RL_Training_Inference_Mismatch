#!/usr/bin/env python3
"""Embed the equation-figure PNGs into the notebook as cell attachments.

Why: a notebook opened in Colab, or downloaded from the website, does not have the repo's figures/ folder,
so `![...](figures/png/NN.png)` would be a broken image there. Attachments travel inside the .ipynb.

What it does, for every markdown cell:
  ![Title](figures/png/NN_name.png)   →   ![Title](attachment:NN_name.png)  + the PNG stored in the cell
  ![Title](attachment:NN_name.png)    →   attachment refreshed from figures/png/NN_name.png if it changed

So you can keep writing `![Title](figures/png/NN_name.png)` while editing; `make figures` converts it.

    python scripts/embed_figures.py            # update the notebook in place
    python scripts/embed_figures.py --check    # exit 1 if the notebook's figures are missing or out of date (CI)
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PNG = ROOT / "figures" / "png"
SRC = ROOT / "figures" / "src"
REF = re.compile(r"!\[([^\]]*)\]\((?:figures/png/|attachment:)([\w.-]+?)\.png\)")


def notebook_path() -> Path:
    cfg = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8")) or {}
    return ROOT / cfg.get("notebook", "training_inference_mismatch.ipynb")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    path = notebook_path()
    nb = json.loads(path.read_text(encoding="utf-8"))
    changed, problems = 0, []
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "markdown":
            continue
        src = "".join(cell["source"]) if isinstance(cell["source"], list) else cell["source"]
        # only equation figures (a figures/src/NAME.tex exists); ordinary pasted images are left alone
        refs = [m for m in REF.finditer(src)
                if m.group(0).split("(", 1)[1].startswith("figures/") or (SRC / f"{m.group(2)}.tex").exists()]
        names = [m.group(2) for m in refs if (PNG / f"{m.group(2)}.png").exists()]
        missing = [m.group(2) for m in refs if not (PNG / f"{m.group(2)}.png").exists()]
        problems += [f"cell {i}: figures/png/{n}.png does not exist" for n in missing]
        if not names:
            continue
        new_src = REF.sub(lambda m: f"![{m.group(1)}](attachment:{m.group(2)}.png)"
                          if m.group(2) in names else m.group(0), src)
        att = dict(cell.get("attachments") or {})
        for n in names:
            data = base64.b64encode((PNG / f"{n}.png").read_bytes()).decode()
            if att.get(f"{n}.png", {}).get("image/png") != data:
                att[f"{n}.png"] = {"image/png": data}
        # drop figure attachments no longer referenced in this cell
        att = {k: v for k, v in att.items() if k[:-4] in names or not (SRC / f"{k[:-4]}.tex").exists()}
        if new_src != src or att != (cell.get("attachments") or {}):
            changed += 1
            if args.check:
                problems.append(f"cell {i}: embedded figures are out of date ({', '.join(names)})")
                continue
            cell["source"] = new_src.splitlines(keepends=True)
            cell["attachments"] = att
    for p in problems:
        print("  " + p)
    if args.check:
        print("notebook figures: " + ("up to date" if not problems else f"{len(problems)} problem(s); run `make figures`"))
        return 1 if problems else 0
    if changed:
        path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"notebook figures: {changed} cell(s) updated")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
