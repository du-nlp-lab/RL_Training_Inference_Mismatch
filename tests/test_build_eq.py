"""website/build.py: equation figures become live KaTeX figures; the picture stays only as a fallback."""
import shutil
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "website"))
import build  # noqa: E402
import eqfig  # noqa: E402

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="KaTeX renders through Node")


@pytest.fixture
def page(tmp_path):
    (tmp_path / "assets" / "outputs").mkdir(parents=True)
    return build.Page(cfg=build.load_config(), out=tmp_path)


def render(page, stem: str) -> BeautifulSoup:
    soup = BeautifulSoup(f'<div class="cell md-cell"><p><img src="figures/svg/{stem}.svg" alt="Figure {stem}"></p></div>',
                         "html.parser")
    page.figure(soup.find("img"), soup)
    return BeautifulSoup(page.math.substitute(str(soup)), "html.parser")


@needs_node
def test_live_figure_has_math_not_img(page):
    soup = render(page, "09_is_identity")
    fig = soup.find("figure", id="fig-09_is_identity")
    assert "eq-live" in fig["class"]
    assert fig.find(class_="katex") is not None and fig.find("img") is None
    assert len(fig.select("[data-eq-part]")) == 3 and len(fig.select("[data-eq-label]")) == 3
    assert not page.math.errors


@needs_node
def test_live_figure_keeps_caption_and_number(page):
    fig = render(page, "09_is_identity").find("figure")
    cap = fig.find("figcaption")
    assert cap.find(class_="fig-num").get_text() == "Figure 1."
    assert "importance-sampling identity" in cap.get_text()


@needs_node
def test_colors_become_css_vars(page):
    html = str(render(page, "09_is_identity"))
    assert "color:learner" not in html and "color:sampler" not in html
    assert "var(--eq-learner)" in html and "var(--eq-sampler)" in html


@needs_node
def test_definition_boxes(page):
    fig = render(page, "14_sc_definition").find("figure")
    defs = fig.select(".eq-defs.below .eq-def")
    assert [d["data-eq-target"] for d in defs] == ["s", "sbar"]
    assert "average score under the sampler" in defs[1].get_text()
    assert fig.select_one('[data-eq-mark="sbar"]') is not None
    assert not page.math.errors


@needs_node
def test_every_figure_renders_without_katex_errors(page):
    for svg in sorted((build.FIG_DIR / "svg").glob("*.svg")):
        fig = render(page, svg.stem).find("figure")
        assert "eq-live" in fig["class"], svg.stem
    assert not page.math.errors, page.math.errors
    assert not page.problems, page.problems


@needs_node
def test_handmade_figures_render(page):
    fam = render(page, "18_one_family").find("figure")
    assert all(fam.select_one(f'[data-eq-mark="{k}"]') for k in ("w", "c", "t2"))
    assert [d["data-eq-target"] for d in fam.select(".eq-def")] == ["w", "t2", "c"]
    assert "the adjusted ratio" in fam.get_text() and "the switch" in fam.get_text()
    rl = render(page, "04a_rl_system").find("figure")
    assert rl.select_one(".rl-system") is not None
    assert "SAMPLER" in rl.get_text() and "new weights after every update" in rl.get_text()
    assert not page.math.errors


@needs_node
def test_sampling_source_is_side_by_side(page):
    fig = render(page, "06_sampling_source").find("figure")
    cols = fig.select(".eq-compare > .eq-col")
    assert [c.select_one(".eq-col-head").get_text(strip=True) for c in cols] == \
        ["On-Policy (Trainer = Sampler)", "Real RL Systems"]
    assert all(c.select_one(".eq-main .katex") is not None for c in cols)
    assert len(fig.select("[data-eq-part]")) == 2 and "tokens from the sampler" in fig.get_text()
    assert not page.math.errors


@needs_node
def test_score_mean_is_side_by_side(page):
    fig = render(page, "07_score_mean").find("figure")
    cols = fig.select(".eq-compare > .eq-col")
    assert [c.select_one(".eq-col-head").get_text(strip=True) for c in cols] == \
        ["On-Policy (Trainer = Sampler)", "Real RL Systems"]
    assert "cancels" in cols[0].get_text() and "lean toward the sampler" in cols[1].get_text()
    assert len(fig.select("[data-eq-part]")) == 2 and not page.math.errors


@needs_node
def test_definition_splits_at_qquad_so_it_can_wrap(page, monkeypatch):
    old = (r"\input{preamble}" "\n" r"\begin{tikzpicture}[remember picture]" "\n"
           r"\node[inner sep=0] (eq) {$\displaystyle \operatorname{sg}(\tikzmarknode{r}{\hat r_t})\,A_t$};" "\n"
           r"\node[defbox, above=22pt of eq.north -| r] (box) {$\displaystyle \hat r_t = \operatorname{clip}(r_t), \qquad r_t = \frac{\pL(y_t)}{\pO(y_t)}$};" "\n"
           r"\draw[link] (box.south -| r) -- (r.north);" "\n" r"\end{tikzpicture}" "\n" r"\end{document}")
    convert = eqfig.convert
    monkeypatch.setattr(eqfig, "convert", lambda src: convert(old))
    fig = render(page, "12_cispo_objective").find("figure")
    pieces = fig.select(".eq-def .eq-def-math")
    assert len(pieces) == 2 and pieces[0].parent == pieces[1].parent
    assert "clip" in pieces[0].get_text() and "clip" not in pieces[1].get_text()
    assert not page.math.errors


def test_unconvertible_falls_back_to_svg(page, monkeypatch):
    monkeypatch.setattr(eqfig, "convert", lambda src: None)
    soup = render(page, "09_is_identity")
    fig = soup.find("figure")
    assert "eq-live" not in fig["class"] and fig.find("img") is not None
    assert any("09_is_identity" in p for p in page.problems)


@needs_node
def test_prose_math_is_not_trusted(page):
    ph = page.math.placeholder(r"\htmlData{x=1}{a}", False)
    html = page.math.substitute(ph)
    assert "data-x" not in html


def test_figure_tables_are_not_wrapped_as_page_tables():
    soup = BeautifulSoup('<table id="a"><tr><td>1</td></tr></table>'
                         '<figure class="eq-figure eq-live"><table id="b"><tr><td>2</td></tr></table></figure>',
                         "html.parser")
    build.wrap_tables(soup)
    assert soup.find(id="a").parent.get("class") == ["table-wrap"]
    assert soup.find(id="b").parent.name == "figure"


@needs_node
def test_notebook_math_bold_pi_and_coloured_subscripts(page):
    html = page.math.substitute(page.math.placeholder(
        r"\pi_{\text{trainer}}(y_t)/\pi_{\text{sampler}}(y_t),\ \pi_{\text{old}}", False))
    assert "color:var(--eq-learner)" in html and "color:var(--eq-sampler)" in html
    assert "color:var(--eq-old)" not in html and "boldsymbol" in html     # pi_old: no colour
    assert not page.math.errors


def test_policy_style_is_one_rule_for_text_and_figures():
    assert build.color_policies(r"\frac{\pi_{\text{trainer}}(y_t)}{\pi_{\mathrm{sampler}}(y_t)}\pi_{\text{old}}") == \
        r"\frac{\boldsymbol{\pi}_{\color{learner}\text{trainer}}(y_t)}{\boldsymbol{\pi}_{\color{sampler}\mathrm{sampler}}(y_t)}\boldsymbol{\pi}_{\text{old}}"
    assert eqfig.MACROS[r"\pL"] == r"{\boldsymbol{\pi}_{\color{learner}\text{trainer}}}"
    assert eqfig.MACROS[r"\pS"] == r"{\boldsymbol{\pi}_{\color{sampler}\text{sampler}}}"
    assert eqfig.MACROS[r"\pO"] == r"{\boldsymbol{\pi}_{\text{old}}}"
    pre = (Path(__file__).resolve().parents[1] / "figures" / "preamble.tex").read_text(encoding="utf-8")
    for name, body in (("pL", r"\boldsymbol{\pi}_{\color{learner}\text{trainer}}"), ("pS", r"\boldsymbol{\pi}_{\color{sampler}\text{sampler}}"),
                       ("pO", r"\boldsymbol{\pi}_{\text{old}}")):
        assert r"\newcommand{\%s}{{%s}}" % (name, body) in pre, name
