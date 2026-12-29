"""The outline at the top is a list of links that works in Jupyter (explicit anchors) and on the website."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
sys.path.insert(0, str(ROOT / "scripts"))
NB_PATH = ROOT / "training_inference_mismatch.ipynb"
text = lambda c: "".join(c["source"]) if isinstance(c["source"], list) else c["source"]  # noqa: E731


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    import build
    cfg = build.load_config()
    cfg["output_dir"] = str(tmp_path_factory.mktemp("site") / "docs")
    out, _ = build.build(cfg, quiet=True)
    return BeautifulSoup((out / "index.html").read_text(encoding="utf-8"), "html.parser")


def outline_links(nb):
    cell = next(text(c) for c in nb["cells"] if "<!-- outline:start -->" in text(c))
    body = cell.split("<!-- outline:start -->")[1].split("<!-- outline:end -->")[0]
    return re.findall(r"\]\(#([\w-]+)\)", body)


def notebook_anchors(nb):
    return [a for c in nb["cells"] if c["cell_type"] == "markdown" for a in re.findall(r'<a id="([\w-]+)"', text(c))]


def test_outline_links_every_section_in_order(site):
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    toc = [a["href"][1:] for a in site.select("nav.toc a[href^='#']")]
    intro = [a["href"][1:] for a in site.select("nav.toc .toc-part:first-child a[href^='#']")]
    assert intro and site.select_one("nav.toc .toc-part:first-child > a").get_text(strip=True) == "Introduction"
    # the Introduction group is in the sidebar only; the notebook's outline starts at Part 1
    assert outline_links(nb) == toc[len(intro):]
    assert not set(intro) & set(outline_links(nb))


def test_every_outline_link_resolves_on_the_site_and_in_the_notebook(site):
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    anchors, ids = set(notebook_anchors(nb)), {el["id"] for el in site.find_all(id=True)}
    for target in outline_links(nb):
        assert target in anchors, f"{target}: no <a id> in the notebook (Jupyter)"
        h = site.find(id=target)
        intro = h is not None and h.name == "h3" and h.find_parent(class_="outline-intro") is not None
        assert h is not None and (h.name in ("h1", "h2") or intro), target   # intro: its ### headings
    for a in re.findall(r"\]\(#([\w-]+)\)", "".join(text(c) for c in nb["cells"] if c["cell_type"] == "markdown")):
        assert a in anchors and a in ids, f"#{a} does not resolve in both"


def test_no_duplicate_ids(site):
    dup = [k for k, n in Counter(el["id"] for el in site.find_all(id=True)).items() if n > 1]
    assert not dup, dup


def test_make_outline_is_idempotent():
    import make_outline
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    once = make_outline.apply(json.loads(json.dumps(nb)))
    assert make_outline.apply(json.loads(json.dumps(once))) == once
    assert once == nb, "the committed notebook is out of date: run python scripts/make_outline.py"


def test_outline_title_is_inside_the_card(site):
    soup = site[0] if isinstance(site, tuple) else site
    card = soup.select_one("nav.outline-card")
    assert card is not None and card.select_one("details:not([open]) > summary.outline-title").get_text(strip=True) == "Full outline"
    assert card.select_one("ul.outline") is not None
    assert not [p for p in soup.select(".notebook p:not(.outline-title)") if p.get_text(strip=True) == "Outline"]   # no loose title left


REF = re.compile(r"\b(?:Section \d+(?:\.\d+)?|Part (?:0|IV|III|II|I)|Appendix [A-E])\b")


def test_section_references_in_the_text_are_links(site):
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    bare = []
    for i, c in enumerate(nb["cells"]):
        if c["cell_type"] != "markdown" or "<!-- outline:start -->" in text(c):
            continue
        for line in text(c).splitlines():
            if line.lstrip().startswith("#"):
                continue                                         # headings name themselves
            linked = re.sub(r"\[[^\]]*\]\(#[\w-]+\)", "", line)  # drop the links, then look for what is left
            bare += [(i, m.group(0)) for m in REF.finditer(linked)]
    assert not bare, bare
    a = next(a for a in site.select(".notebook a[href^='#']") if a.get_text() == "Section 3.2")
    assert a["href"] == "#sec-3-2-what-the-mismatch-does-to-reinforce-ppo-simplified-and"
    a = next(a for a in site.select(".notebook a[href^='#']") if a.get_text() == "Section 3.2.4")
    assert site.find(id=a["href"][1:]).get_text(" ", strip=True).startswith("3.2.4 What the failure looks like")


def test_acknowledgements_is_on_the_page_but_not_in_the_outline_or_sidebar(site):
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    cell = next(c for c in nb["cells"] if "## Acknowledgements" in text(c))
    assert "no-outline" in cell["metadata"].get("tags", [])
    h = next(h for h in site.select(".notebook h2") if h.get_text(" ", strip=True).startswith("Acknowledgements"))
    assert h.get("id")
    assert h["id"] not in outline_links(nb)
    assert not site.select(f"nav.toc a[href='#{h['id']}']")


def test_sections_are_numbered_by_part():
    """Every numbered section starts with its part's number: 1.1 … 2.1 … 3.1 … (2026-12-28)."""
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    part, count = None, 0
    for c in nb["cells"]:
        if c["cell_type"] != "markdown":
            continue
        for ln in text(c).splitlines():
            m = re.match(r"# Part (\d) ", ln)
            if m:
                part, count = m.group(1), 0
            m = re.match(r"## (\d+\S*) ", ln)
            if m:
                count += 1
                assert m.group(1) == f"{part}.{count}", ln


def test_numbered_subsections_count_up_within_their_section():
    """### 1.3.1, 1.3.2 … without gaps, under ## 1.3; Algorithm Details, Code, Compare and Train stay unnumbered."""
    sec, k, seen = None, 0, 0
    for c in json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]:
        if c["cell_type"] != "markdown":
            continue
        for ln in text(c).splitlines():
            if m := re.match(r"## (\d\.\d) ", ln):
                sec, k = m.group(1), 0
            elif m := re.match(r"### (\d\.\d)\.(\d) ", ln):
                k, seen = k + 1, seen + 1
                assert (m.group(1), int(m.group(2))) == (sec, k), ln
    assert seen == 14
