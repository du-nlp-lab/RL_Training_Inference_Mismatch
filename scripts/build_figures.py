#!/usr/bin/env python3
"""Compile the annotated equation figures.

    figures/src/NN_name.tex  --(pdflatex)-->  figures/svg/NN_name.svg  (used by the website)
                                              figures/png/NN_name.png  (used by the notebook)

A figure is rebuilt when the hash of its .tex + figures/preamble.tex differs from the one recorded in
figures/build-hashes.json (content hashes, not file times, so a fresh clone is not "all stale"):

    python scripts/build_figures.py            # changed figures only
    python scripts/build_figures.py --all
    python scripts/build_figures.py 12_cispo   # any figure whose name contains "12_cispo"
    python scripts/build_figures.py --check    # no LaTeX needed: fail if any figure is out of date (used by CI)

After building, run scripts/embed_figures.py (`make figures` does both) so the notebook carries the new PNGs.

Needs: pdflatex (TeX Live with tikz + standalone), pdftocairo and pdftoppm (poppler-utils), Pillow.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
SRC, SVG, PNG = FIG / "src", FIG / "svg", FIG / "png"
PREAMBLE = FIG / "preamble.tex"
MANIFEST = FIG / "build-hashes.json"
PNG_DPI = 200          # resolution of the notebook PNGs
BBOX_DPI = 300         # resolution used to measure the tight bounding box
PAD_PT = 6             # white margin kept around every figure, in points


def run(cmd: list[str], cwd: Path, env: dict | None = None, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr.strip()[:300]}")
    return r


def digest(tex: Path) -> str:
    """Hash of a figure's source and the shared preamble, line endings normalised: a Windows checkout (CRLF) and
    CI (LF) must agree on whether a figure is up to date."""
    text = lambda p: p.read_bytes().replace(b"\r\n", b"\n")  # noqa: E731
    return hashlib.sha1(text(tex) + b"\0" + text(PREAMBLE)).hexdigest()


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def save_manifest(m: dict) -> None:
    MANIFEST.write_text(json.dumps(dict(sorted(m.items())), indent=1) + "\n")


def tight_bbox_pt(pdf: Path, workdir: Path) -> tuple[float, float, float, float]:
    """Bounding box of the ink on the page, in PDF points (x0, y0, x1, y1 from the top-left)."""
    stem = workdir / "bbox"
    run(["pdftoppm", "-r", str(BBOX_DPI), "-png", "-singlefile", str(pdf), str(stem)], workdir, check=True)
    im = Image.open(f"{stem}.png").convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    if box is None:
        raise RuntimeError(f"{pdf.name}: the page is empty")
    s = 72.0 / BBOX_DPI
    return box[0] * s, box[1] * s, box[2] * s, box[3] * s


def crop_svg(svg_text: str, bbox: tuple[float, float, float, float]) -> str:
    x0, y0, x1, y1 = bbox
    x0, y0, x1, y1 = x0 - PAD_PT, y0 - PAD_PT, x1 + PAD_PT, y1 + PAD_PT
    w, h = x1 - x0, y1 - y0
    svg_text = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', rf'\1 width="{w:.2f}pt"', svg_text, count=1)
    svg_text = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', rf'\1 height="{h:.2f}pt"', svg_text, count=1)
    svg_text = re.sub(r'(<svg[^>]*?)\sviewBox="[^"]*"', rf'\1 viewBox="{x0:.2f} {y0:.2f} {w:.2f} {h:.2f}"',
                      svg_text, count=1)
    return svg_text


def crop_png(png: Path) -> None:
    im = Image.open(png).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    pad = round(PAD_PT * PNG_DPI / 72)
    im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0),
             min(box[2] + pad, im.width), min(box[3] + pad, im.height))).save(png, optimize=True)


def build_one(tex: Path) -> None:
    name = tex.stem
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy(tex, work / tex.name)
        env = dict(os.environ, TEXINPUTS=f"{FIG}{os.pathsep}{os.environ.get('TEXINPUTS', '')}")
        for _ in range(2):  # tikzmark needs two passes
            r = run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex.name], work, env)
        if r.returncode != 0:
            errors = [line for line in r.stdout.splitlines() if line.startswith("!")][:5]
            raise RuntimeError(f"{name}: LaTeX failed\n  " + "\n  ".join(errors or r.stdout.splitlines()[-15:]))
        pdf = work / f"{name}.pdf"
        bbox = tight_bbox_pt(pdf, work)
        run(["pdftocairo", "-svg", str(pdf), str(work / f"{name}.svg")], work, check=True)
        (SVG / f"{name}.svg").write_text(crop_svg((work / f"{name}.svg").read_text(), bbox))
        run(["pdftoppm", "-r", str(PNG_DPI), "-png", "-singlefile", str(pdf), str(PNG / name)], work, check=True)
        crop_png(PNG / f"{name}.png")


def is_stale(tex: Path, manifest: dict) -> bool:
    outs = [SVG / f"{tex.stem}.svg", PNG / f"{tex.stem}.png"]
    return manifest.get(tex.stem) != digest(tex) or not all(o.exists() for o in outs)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="only rebuild figures whose name contains one of these")
    ap.add_argument("--all", action="store_true", help="rebuild every figure")
    ap.add_argument("--check", action="store_true", help="only report out-of-date figures (exit 1 if any)")
    args = ap.parse_args()
    manifest = load_manifest()
    if args.check:
        stale = [t.stem for t in sorted(SRC.glob("*.tex")) if is_stale(t, manifest)]
        orphans = sorted({p.stem for p in SVG.glob("*.svg")} - {t.stem for t in SRC.glob("*.tex")})
        for s in stale:
            print(f"  out of date: {s}  (run `make figures` and commit figures/)")
        for o in orphans:
            print(f"  orphan output without a source: figures/svg/{o}.svg")
        print("figures: " + ("up to date" if not stale else f"{len(stale)} out of date"))
        return 1 if stale else 0
    for tool in ("pdflatex", "pdftocairo", "pdftoppm"):
        if shutil.which(tool) is None:
            print(f"error: '{tool}' not found. Install TeX Live and poppler-utils.", file=sys.stderr)
            return 1
    SVG.mkdir(exist_ok=True)
    PNG.mkdir(exist_ok=True)
    sources = sorted(SRC.glob("*.tex"))
    if args.names:
        sources = [s for s in sources if any(n in s.stem for n in args.names)]
    elif not args.all:
        sources = [s for s in sources if is_stale(s, manifest)]
    if not sources:
        print("figures: up to date")
        return 0
    failed = 0
    for tex in sources:
        try:
            build_one(tex)
            manifest[tex.stem] = digest(tex)
            save_manifest(manifest)
            print(f"  built {tex.stem}")
        except RuntimeError as e:
            failed += 1
            print(f"  FAILED {e}", file=sys.stderr)
    print(f"figures: {len(sources) - failed} built, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
