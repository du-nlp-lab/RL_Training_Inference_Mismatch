"""The hero block at the top: a TL;DR box, then the story (the problem, its impact in a live chart of the gap
during GRPO training, the fixes as one loss), with Fig 8 again and the one-family figure, lettered A-C (user's calls)."""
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
OPENING = "so training quietly becomes *off-policy*"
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
    assert hero is not None and "off-policy" in hero.get_text()
    tldr = hero.find("blockquote")
    assert tldr is not None and tldr.get_text().strip().startswith("TL;DR") and "one loss" not in tldr.get_text()
    fig = hero.select_one("figure#hero-04a_rl_system")
    assert fig is not None and "eq-live" in fig["class"] and fig.select_one(".fig-num") is None
    chart = hero.select_one("figure.output-chart")                          # the live chart of the gap (user's call)
    assert chart is not None and chart.select_one("script.chart-spec") is not None
    spec = chart.select_one("script.chart-spec").string
    assert "GRPO with no mismatch" in spec and "GRPO with the mismatch" in spec and "REINFORCE" not in spec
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
    assert md.count("RL for language models repeats one loop") == 1 and md.count("TL;DR") == 1


def test_run_line_opens_part_1_not_the_introduction():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    assert "Run all" not in text(hero_cell(nb))
    setup = next(text(c) for c in nb["cells"] if "To run everything yourself" in text(c))
    assert "open the notebook in Colab or Jupyter" in setup and "#" not in setup.split("(#")[0]


def test_intro_shows_the_one_family_figure_with_its_explanation(site):
    soup, _ = site
    hero = soup.select_one("section.hero-intro")
    fig = hero.select_one("figure#hero-18_one_family")
    assert fig is not None and fig.select_one(".fig-num") is None
    assert "adjusted ratio" in fig.get_text() and "REINFORCE" not in fig.get_text()
    assert "log-probability" not in fig.get_text() and "written" not in fig.get_text()
    assert {d["data-eq-color"] for d in fig.select(".eq-def")} == {"defn", "bad"}      # one colour per choice: ratio, centering
    caps = [f.find_next_sibling().get_text() for f in hero.find_all("figure")]
    assert [c[:9] for c in caps] == ["Figure A.", "Figure B.", "Figure C."]
    heads = [h.get_text(" ", strip=True).split(":")[0] for h in hero.find_all("h3")]
    assert [h.split()[-1] for h in heads] == ["setup", "problem", "fixes"]          # three separate blocks
    after = " ".join(e.get_text(" ", strip=True) for e in fig.find_next_siblings())
    for name in ("Importance Sampling (IS", "Truncated IS (TIS", "CISPO", "IcePop", "Score Centering (SC", "SC + TIS"):
        assert name in after, name
    refs = next(text(c) for c in json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"] if "## References" in text(c))
    cited = {a["href"] for ul in fig.find_next_siblings("ul") for a in ul.select('a[href^="http"]')}
    assert len(cited) == 4 and all(u in refs for u in cited)            # each method links its source, listed in the References
    assert "unbiased per token" in after
    assert soup.select_one("figure#fig-18_one_family") is None          # the summary shows the equation and the table


def test_one_family_cispo_weight_uses_r_in_the_introduction(site):
    soup, _ = site
    for fid in ("hero-18_one_family",):
        tex = " ".join(a.get_text() for a in soup.find(id=fid).find_all("annotation"))
        assert r"\min(r_t,\,1{+}" in tex and r"\rho" not in tex, fid


def test_summary_table_links_every_method_to_its_section(site):
    soup, _ = site
    sec = soup.find(id="part-5-summary")
    table = next(t for t in sec.find_all_next("table") if t.find_parent("figure") is None)
    head = [th.get_text(" ", strip=True) for th in table.select("thead th")]
    assert head[0] == "Method" and head[1].startswith("Adjusted ratio") and head[2].startswith("Centering"), head
    rows = table.select("tbody tr")
    assert len(rows) == 8
    for tr in rows:
        assert tr.find("a", href=lambda h: h and h.startswith("#sec-")), tr.get_text(" ", strip=True)[:40]
    intro = sec.find_next("p").get_text(" ", strip=True)
    assert intro.startswith("Every method in this notebook")


def test_summary_defines_w_above_and_the_ratios_inside_the_table():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    s = next(text(c) for c in nb["cells"] if "Every method in this notebook" in text(c) and "| Method |" in text(c))
    head = s[:s.index("| Method |")]
    assert r"\operatorname{sg}(\tilde r_t)\,\log \pi_{\text{trainer}}(y_t)" in head             # the adjusted ratio in the shared loss
    assert "r_t =" not in head                                               # the ratios are defined in the table rows
    rows = {ln.split("|")[1].strip(): ln for ln in s.splitlines() if ln.startswith("| ")}
    assert r"\dfrac{\pi_{\text{trainer}}(y_t)}{\pi_{\text{old}}(y_t)}" in rows["PPO-Simplified"]
    assert r"r_t = \dfrac{\pi_{\text{trainer}}(y_t)}{\pi_{\text{sampler}}(y_t)}" in rows["IS"]


def test_summary_has_no_numbered_section():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    every = "\n".join(text(c) for c in nb["cells"])
    assert "## 11." not in every and "sec-11-" not in every and "Section 11" not in every


def test_no_rho_anywhere_a_reader_sees():
    """r_t is the only ratio symbol; PPO's ratio is written out as pi_trainer/pi_old (2026-12-28)."""
    root = NB_PATH.parent
    seen = {f"cell {i}": text(c) for i, c in enumerate(json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]) if c["cell_type"] == "markdown"}
    seen |= {p.name: p.read_text(encoding="utf-8") for p in [*(root / "figures" / "src").glob("*.tex"), root / "figures" / "captions.yaml"]}
    assert [k for k, s in seen.items() if "\\rho" in s or "\u03c1" in s] == []


def test_roadmap_links_every_part_and_no_tab_ate_a_backslash():
    cells = json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]
    for n in range(1, 6):
        assert f"- [Part {n}](#part-{n}-" in text(cells[2])
    assert not [i for i, c in enumerate(cells) if c["cell_type"] == "markdown" and "\t" in text(c)]


def test_introduction_defines_the_candidate_ratio():
    """Figure C uses r_v, so the figure and the text next to it say what it is."""
    intro = text(json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"][1])
    assert r"r_v = \pi_{\text{trainer}}(v)/\pi_{\text{sampler}}(v)" in intro
    assert r"r_v = \pL(v)/\pS(v)" in (NB_PATH.parent / "figures" / "src" / "18_one_family.tex").read_text(encoding="utf-8")


def test_summary_defines_the_candidate_ratio_before_the_shared_loss():
    cells = json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]
    s = next(text(c) for c in cells if "Every method in this notebook" in text(c) and "| Method |" in text(c))
    assert s.index(r"r_v = \pi_{\text{trainer}}(v)/\pi_{\text{sampler}}(v)") < s.index("$$")


def test_tldr_heading_is_bold():
    assert "> **TL;DR**\n" in text(json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"][1])


def test_toy_tables_match_the_code():
    """The toy tables in Sections 2.1 and 3.2.2 are what average_update gives for REINFORCE."""
    import math
    import re
    import pytest
    torch = pytest.importorskip("torch")
    cells = json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]
    ns = {"torch": torch, "math": math}
    for start in ("TOY_REWARDS = ", "def reinforce_loss"):
        exec(next(text(c) for c in cells if c["cell_type"] == "code" and re.search("^" + re.escape(start), text(c), re.M)), ns)
    exec(next(ln for c in cells if c["cell_type"] == "code" for ln in text(c).splitlines() if ln.startswith("TOY_Q = ")), ns)
    R, P, Q = ns["TOY_REWARDS"], ns["TOY_P"], ns["TOY_Q"]
    true, off = (ns["average_update"](ns["reinforce_loss"], x) for x in (P, Q))
    tables = []
    for c in cells:
        rows = re.findall(r"^\| \d \|.*[+−]0\.\d\d \|$", text(c), re.M) if c["cell_type"] == "markdown" else []
        if len(rows) == 6:
            tables.append([[float(x.replace("−", "-")) for x in r.strip("|").split("|")] for r in rows])
    assert len(tables) == 2
    for table, cols in zip(tables, ([R, P, true], [R, P, Q, true, off])):
        for i, r in enumerate(table):
            assert len(r) == len(cols) + 1 and all(abs(a - c[i].item()) <= 0.0051 for a, c in zip(r[1:], cols)), r


def test_part_1_does_not_use_the_mismatch_pictures():
    cells = [text(c) for c in json.loads(NB_PATH.read_text(encoding="utf-8"))["cells"]]
    first = next(i for i, s in enumerate(cells) if "# Part 2 " in s)
    assert not [i for i in range(3, first) if "Picture 1" in cells[i] or "true update" in cells[i] and "def plot" not in cells[i]]
