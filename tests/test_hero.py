"""The hero block at the top: the opening paragraph (the problem and what the notebook covers), Fig 8 again
(unnumbered), no chart and no "TL;DR" label (user's calls)."""
import json
import re
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
sys.path.insert(0, str(ROOT / "scripts"))
NB_PATH = ROOT / "training_inference_mismatch.ipynb"
OPENING = "So the model learns from answers it did not quite write: training quietly becomes *off-policy*"
text = lambda c: "".join(c["source"]) if isinstance(c["source"], list) else c["source"]  # noqa: E731


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    import build
    cfg = build.load_config()
    cfg["output_dir"] = str(tmp_path_factory.mktemp("site") / "docs")
    out, page = build.build(cfg, quiet=True)
    return BeautifulSoup((out / "index.html").read_text(encoding="utf-8"), "html.parser"), page


def hero_cell(nb):
    cells = [c for c in nb["cells"] if "hero" in c.get("metadata", {}).get("tags", [])]
    assert len(cells) == 1
    return cells[0]


def test_hero_cell_comes_right_after_the_title():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    assert text(nb["cells"][0]).lstrip().startswith("# When the Sampler Is Not the Trainer")
    assert nb["cells"][1] is hero_cell(nb) and OPENING in text(nb["cells"][1])


def test_site_hero_has_opening_and_live_fig8(site):
    soup, page = site
    hero = soup.select_one("section.hero-intro")
    assert hero is not None and "off-policy" in hero.get_text() and "TL;DR" not in soup.get_text()
    fig = hero.select_one("figure#hero-04a_rl_system")
    assert fig is not None and "eq-live" in fig["class"] and fig.select_one(".fig-num") is None
    assert hero.select_one(".output-chart, .output-image") is None          # no chart in the hero (user's call)
    first_h1 = soup.select_one(".notebook h1")
    assert hero.sourceline < first_h1.sourceline if hero.sourceline and first_h1.sourceline else True


def test_figure_numbers_unchanged(site):
    soup, _ = site
    nums = [int(re.search(r"Figure (\d+)", f.get_text()).group(1)) for f in soup.select("figure.eq-figure .fig-num")]
    assert nums == list(range(1, 24))
    assert "Figure 8." in soup.select_one("figure#fig-04a_rl_system .fig-num").get_text()


def test_opening_paragraph_is_said_once():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    md = "\n".join(text(c) for c in nb["cells"] if c["cell_type"] == "markdown")
    assert md.count("RL for language models repeats one loop") == 1 and "TL;DR" not in md


def test_intro_has_a_plain_run_line_and_no_audience_note():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    intro = text(nb["cells"][2])
    assert "Who this is for" not in intro and "Run it yourself" not in intro
    assert intro.startswith("To run it, open the notebook in Colab or Jupyter")


def test_blog_hero_is_unnumbered():
    import make_blog_notebook
    nb = make_blog_notebook.blog(json.loads(NB_PATH.read_text(encoding="utf-8")))
    assert "Figure" not in re.sub(r'alt="[^"]*"', "", text(hero_cell(nb)))
    md = "\n".join(text(c) for c in nb["cells"] if c["cell_type"] == "markdown")
    assert [int(n) for n in re.findall(r"\*\*Figure (\d+)\.", md)] == list(range(1, 24))


def test_intro_shows_the_one_family_figure_with_its_explanation(site):
    soup, _ = site
    hero = soup.select_one("section.hero-intro")
    fig = hero.select_one("figure#hero-18_one_family")
    assert fig is not None and fig.select_one(".fig-num") is None
    assert "correction factor" in fig.get_text() and "REINFORCE" not in fig.get_text()
    after = " ".join(e.get_text(" ", strip=True) for e in fig.find_next_siblings())
    assert after.startswith("The second term is the centering term")      # then one paragraph: what v ranges over
    assert "tokens whose log-probabilities the sampler returns" in after and "whole vocabulary" in after
    assert soup.select_one("figure#fig-18_one_family") is None          # the summary shows the table only (user's call)


def test_one_family_cispo_weight_uses_rho_in_both_copies(site):
    soup, _ = site
    for fid in ("hero-18_one_family",):
        tex = " ".join(a.get_text() for a in soup.find(id=fid).find_all("annotation"))
        assert r"\min(\rho_t" in tex and r"\min(r_t,\,1{+}" not in tex, fid


def test_summary_table_links_every_method_to_its_section(site):
    soup, _ = site
    sec = soup.find(id="sec-11-all-methods-side-by-side")
    table = sec.find_next("table")
    head = [th.get_text(" ", strip=True) for th in table.select("thead th")]
    assert head[0] == "Method" and head[1].startswith("Correction factor") and head[2].startswith("Centering"), head
    rows = table.select("tbody tr")
    assert len(rows) == 8
    for tr in rows:
        assert tr.find("a", href=lambda h: h and h.startswith("#sec-")), tr.get_text(" ", strip=True)[:40]
    intro = sec.find_next("p").get_text(" ", strip=True)
    assert intro.startswith("Every method in this notebook")


def test_summary_defines_w_above_and_r_rho_inside_the_table():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    s = next(text(c) for c in nb["cells"] if "## 11. All methods side by side" in text(c))
    head = s[:s.index("| Method |")]
    assert r"\operatorname{sg}(\kappa_t)\,\log \pi_{\text{trainer}}(y_t)" in head             # kappa_t: the correction factor in the shared loss
    assert "r_t =" not in head and r"\rho_t =" not in head                 # r and rho are defined in the table rows
    rows = {ln.split("|")[1].strip(): ln for ln in s.splitlines() if ln.startswith("| ")}
    assert r"\rho_t = \dfrac{\pi_{\text{trainer}}(y_t)}{\pi_{\text{old}}(y_t)}" in rows["PPO-Simplified"]
    assert r"r_t = \dfrac{\pi_{\text{trainer}}(y_t)}{\pi_{\text{sampler}}(y_t)}" in rows["IS"]
