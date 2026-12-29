"""The notebook itself reads well on GitHub and in Colab (checked by hand on both, 2026-12-28):

* an equation figure is an <img> loaded from the repo, centred with <div align="center"> and given the width it has on
  the website. Colab shows no cell attachments, and GitHub shows a 200-dpi PNG at twice its size;
* every plot output also carries a centred HTML copy of its PNG (GitHub and Colab put plain images on the left).
"""
import base64
import json
import re
import struct
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "website"))
NB = json.loads((ROOT / "training_inference_mismatch.ipynb").read_text(encoding="utf-8"))
CFG = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
text = lambda c: "".join(c["source"])  # noqa: E731
IMG = re.compile(r'<div align="center"><img src="([^"]+)" width="(\d+)" alt="[^"]*"></div>')


def png_width(path: Path) -> int:
    return struct.unpack(">I", path.read_bytes()[16:20])[0]


def test_the_notebook_figures_are_a_little_smaller_than_on_the_website():
    assert 1.0 <= CFG["page"]["notebook_figure_scale"] < CFG["page"]["figure_scale"]


def test_equation_figures_load_from_the_repo_centred_at_their_notebook_size():
    import build_figures
    base = CFG["figure_url"]
    seen = 0
    for i, c in enumerate(NB["cells"]):
        if c["cell_type"] != "markdown":
            continue
        s = text(c)
        assert "](attachment:" not in s and 'src="attachment:' not in s, f"cell {i}: an attachment (Colab hides it)"
        assert not c.get("attachments"), f"cell {i}: unused attachments"
        for src, width in IMG.findall(s):
            if not src.startswith(base):
                continue
            name = src[len(base):]
            png = ROOT / "figures" / "png" / name
            assert png.is_file(), src
            want = round(png_width(png) * 96 / build_figures.PNG_DPI * CFG["page"]["notebook_figure_scale"])
            assert int(width) == want, (name, width, want)
            seen += 1
    assert seen >= 25, seen


def test_the_intro_chart_picture_is_in_the_repo_and_matches_the_chart_output():
    base = CFG["plot_url"]
    hero = next(text(c) for c in NB["cells"] if "hero" in c["metadata"].get("tags", []))
    src = next(s for s, _ in IMG.findall(hero) if s.startswith(base))
    saved = (ROOT / "figures" / "plots" / src[len(base):]).read_bytes()
    chart = next(c for c in NB["cells"] if "hero-chart" in c["metadata"].get("tags", []))
    png = next(o["data"]["image/png"] for o in chart["outputs"] if "image/png" in o.get("data", {}))
    assert saved == base64.b64decode("".join(png))


def test_every_plot_output_has_a_centred_copy():
    n = 0
    for i, c in enumerate(NB["cells"]):
        for o in c.get("outputs", []):
            d = o.get("data", {})
            if "image/png" not in d:
                continue
            png = "".join(d["image/png"]).strip()
            html = "".join(d.get("text/html", ""))
            assert html == f'<div align="center"><img src="data:image/png;base64,{png}" alt="plot"></div>', f"cell {i}"
            n += 1
    assert n >= 35, n


def test_plt_show_adds_the_centred_copy(monkeypatch):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import plot_export
    shown = []
    monkeypatch.setattr(plot_export, "_display", shown.append)
    plt.plot([0, 1], [0, 1])
    plot_export._show()
    (bundle,) = shown
    assert bundle["text/html"] == f'<div align="center"><img src="data:image/png;base64,{bundle["image/png"]}" alt="plot"></div>'


SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.S)


def test_every_markdown_toggle_label_is_bold():
    """GitHub drops <details> and <summary> and shows the hidden part open; a bold label still reads as its title."""
    labels = [(i, m) for i, c in enumerate(NB["cells"]) if c["cell_type"] == "markdown" for m in SUMMARY.findall(text(c))]
    assert len(labels) >= 16, len(labels)
    for i, label in labels:
        assert re.fullmatch(r"<b>(?:(?!</?b>).)+</b>", label, re.S), f"cell {i}: {label!r}"
