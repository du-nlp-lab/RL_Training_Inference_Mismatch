#!/usr/bin/env python3
"""Make the notebook's pictures show on GitHub, in Colab and in Jupyter (the website does not depend on this).

What it does:
  * an equation figure in a markdown cell, written while editing as  ![Title](figures/png/NN_name.png)
    (or an older  ![Title](attachment:NN_name.png)), becomes
        <div align="center"><img src="FIGURE_URL/NN_name.png" width="W" alt="Title"></div>
    FIGURE_URL is site.yaml `figure_url` (the PNGs on GitHub); W is its LaTeX size times `notebook_figure_scale`.
    Why: Colab shows no cell attachments, and GitHub shows a 200-dpi PNG at twice its size, on the left.
  * the intro's plot picture (impact_gap) is written from the output of the cell tagged hero-chart to
    figures/plots/impact_gap.png and loaded from site.yaml `plot_url` the same way;
  * every saved plot output (image/png) also gets a centred HTML copy, which GitHub and Colab show instead of the
    plain image (website/plot_export.py adds the same copy when the notebook runs).

The figures load from GitHub, so offline Jupyter shows the plain equation above each figure, not the figure.

    python scripts/embed_figures.py            # update the notebook in place
    python scripts/embed_figures.py --check    # exit 1 if the notebook is out of date (CI)
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import struct
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PNG = ROOT / "figures" / "png"
PLOTS = ROOT / "figures" / "plots"
SRC = ROOT / "figures" / "src"
HERO_PLOT = "impact_gap"
# a markdown image of a figure, or the HTML this script writes
REF = re.compile(r'!\[([^\]]*)\]\((?:figures/png/|attachment:)([\w.-]+?)\.png\)'
                 r'|<div align="center"><img src="[^"]*/([\w.-]+?)\.png" width="\d+" alt="([^"]*)"></div>')
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "website"))


def config() -> dict:
    return yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8")) or {}


def png_width(raw: bytes) -> int:
    return struct.unpack(">I", raw[16:20])[0]


def centred(src: str, width: int, alt: str) -> str:
    return f'<div align="center"><img src="{src}" width="{width}" alt="{html.escape(alt, quote=True)}"></div>'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    import build_figures
    from plot_export import centred as centred_plot
    cfg = config()
    path = ROOT / cfg.get("notebook", "training_inference_mismatch.ipynb")
    nb = json.loads(path.read_text(encoding="utf-8"))
    page = cfg.get("page") or {}
    scale = float(page.get("notebook_figure_scale", page.get("figure_scale", 1.0)))
    fig_url, plot_url = cfg["figure_url"], cfg["plot_url"]
    changed, problems = 0, []

    # the intro's plot picture: the PNG of the hero-chart cell's output
    hero_png = None
    for cell in nb["cells"]:
        if cell["cell_type"] == "code" and "hero-chart" in cell.get("metadata", {}).get("tags", []):
            hero_png = next((base64.b64decode("".join(o["data"]["image/png"])) for o in cell.get("outputs", [])
                             if "image/png" in o.get("data", {})), None)
    if hero_png is not None:
        out = PLOTS / f"{HERO_PLOT}.png"
        if not out.exists() or out.read_bytes() != hero_png:
            if args.check:
                problems.append(f"figures/plots/{HERO_PLOT}.png is out of date")
            else:
                PLOTS.mkdir(parents=True, exist_ok=True)
                out.write_bytes(hero_png)

    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":                     # plot outputs: add the centred copy
            for o in cell.get("outputs", []):
                d = o.get("data", {})
                if "image/png" in d:
                    want = centred_plot("".join(d["image/png"]).strip())
                    if "".join(d.get("text/html", "")) != want:
                        changed += 1
                        if args.check:
                            problems.append(f"cell {i}: plot output without its centred copy")
                        else:
                            d["text/html"] = want
            continue
        if cell["cell_type"] != "markdown":
            continue
        src = "".join(cell["source"]) if isinstance(cell["source"], list) else cell["source"]

        def repl(m: re.Match) -> str:
            name = m.group(2) or m.group(3)
            alt = m.group(1) if m.group(2) else html.unescape(m.group(4))
            if name == HERO_PLOT and hero_png is not None:
                return centred(f"{plot_url}{name}.png", png_width(hero_png), alt)
            if not (SRC / f"{name}.tex").exists() and not (PNG / f"{name}.png").exists():
                return m.group(0)                            # not one of ours: left alone
            png = PNG / f"{name}.png"
            if not png.exists():
                problems.append(f"cell {i}: figures/png/{name}.png does not exist")
                return m.group(0)
            width = round(png_width(png.read_bytes()) * 96 / build_figures.PNG_DPI * scale)
            return centred(f"{fig_url}{name}.png", width, alt)

        new_src = REF.sub(repl, src)
        if new_src != src or cell.get("attachments"):
            changed += 1
            if args.check:
                problems.append(f"cell {i}: figures not in the GitHub/Colab form (run scripts/embed_figures.py)")
                continue
            cell["source"] = new_src.splitlines(keepends=True)
            cell.pop("attachments", None)                    # the pictures load from the repo now
    for p in problems:
        print("  " + p)
    if args.check:
        print("notebook figures: " + ("up to date" if not problems else f"{len(problems)} problem(s); run `make figures`"))
        return 1 if problems else 0
    if changed:
        path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"notebook figures: {changed} cell(s)/output(s) updated")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
