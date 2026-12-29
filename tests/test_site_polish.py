"""Layout, accessibility and contents fixes from the web-design review (2026-12-28)."""
import json
import re
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
NB = json.loads((ROOT / "training_inference_mismatch.ipynb").read_text(encoding="utf-8"))
text = lambda c: "".join(c["source"])  # noqa: E731


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    import build
    cfg = build.load_config()
    cfg["output_dir"] = str(tmp_path_factory.mktemp("site") / "docs")
    out, _ = build.build(cfg, quiet=True)
    return BeautifulSoup((out / "index.html").read_text(encoding="utf-8"), "html.parser")


def test_every_heading_keeps_its_words_and_math_together(site):
    """h2/h3 are flex rows: everything after the number sits in one .h-text box, or math floats away on phones."""
    for h in site.select(".notebook h2, .notebook h3"):
        loose = [c for c in h.children if not (getattr(c, "name", None) and set(c.get("class", [])) & {"h-num", "h-text", "anchor"})
                 and str(c).strip()]
        assert not loose, (h.get("id"), [str(c)[:60] for c in loose])


def test_a_chart_is_described_by_its_own_title_in_plain_text(site):
    imgs = site.select("figure.output-chart img")
    assert imgs
    for img in imgs:
        alt = img.get("alt", "")
        assert "\\" not in alt and "{" not in alt and not re.search(r"</?[a-z]+>", alt), alt
        assert not alt.startswith("Plot from"), alt
    alts = [i["alt"] for i in imgs]
    assert any("REINFORCE when every reward is equal" in a for a in alts), alts[:5]
    assert any("π_sampler" in a or "π sampler" in a for a in alts), [a for a in alts if "sampler" in a][:3]


def test_the_sidebar_lists_the_introduction_and_the_citation(site):
    toc = [a["href"][1:] for a in site.select("nav.toc a[href^='#']")]
    groups = [a.get_text(" ", strip=True) for a in site.select("nav.toc .toc-part > a")]
    assert groups[0].endswith("Introduction"), groups[:2]
    for hid in ("roadmap", "notation", "citation"):
        assert hid in toc, hid
    assert toc.index("notation") < toc.index("roadmap")      # symbols right after the introduction that uses them
    assert toc.index("roadmap") < toc.index("part-1-the-dataset-the-task-and-the-tools")
    assert toc[-1] == "citation"


def test_markdown_code_blocks_name_their_language(site):
    pre = next(p for p in site.select(".md-cell pre") if p.find("code", class_="language-bibtex"))
    assert pre.get("data-lang") == "BibTeX"


def test_references_link_arxiv_papers_the_same_way():
    refs = next(text(c) for c in NB["cells"] if "## References" in text(c))
    refs = refs[refs.index("## References"):]
    labels = re.findall(r"\[([^\]]+)\]\(https://arxiv\.org/abs/([\d.]+)\)", refs)
    assert labels
    assert all(label == f"arXiv:{num}" for label, num in labels), [l for l, n in labels if l != f"arXiv:{n}"]


def test_toggle_labels_drop_the_notebooks_bold(site):
    """The notebook wraps each toggle label in <b> for GitHub; on the site the summary's own style does that."""
    toggles = site.select(".notebook details:not(.code-fold):not(.output-fold):not(.outline-fold) > summary")
    assert len(toggles) >= 16, len(toggles)
    for s in toggles:
        assert s.find(["b", "strong"], recursive=False) is None, str(s)[:120]
