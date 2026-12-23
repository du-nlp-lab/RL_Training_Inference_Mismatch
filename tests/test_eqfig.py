"""website/eqfig.py: the equation figures (figures/src/*.tex) as KaTeX-ready TeX for the live website figures."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
import eqfig  # noqa: E402

SRC = ROOT / "figures" / "src"
HANDMADE = {"18_one_family", "04a_rl_system"}


def wrap(body: str, extra: str = "") -> str:
    return ("\\input{preamble}\n\\begin{tikzpicture}[remember picture]\n"
            f"\\node[inner sep=0] (eq) {{$\\displaystyle {body}$}};\n{extra}\\end{{tikzpicture}}\n\\end{{document}}\n")


def test_ub_becomes_marked_underbrace():
    fig = eqfig.convert(wrap(r"a = \ub{defn}{x}{importance ratio}"))
    assert r"\htmlData{eq-part=1, eq-color=defn}{" in fig.main
    assert r"\underbrace{" in fig.main and r"\text{\scriptsize importance ratio}" in fig.main
    assert fig.parts == [eqfig.Part(1, "defn", "importance ratio")]


def test_ob_and_colored_variants():
    fig = eqfig.convert(wrap(r"\ob{learner}{a}{top} + \ubc{bad}{b}{low} + \obc{tip}{c}{up}"))
    assert fig.main.count(r"\overbrace{") == 2 and fig.main.count(r"\underbrace{") == 1
    assert [p.color for p in fig.parts] == ["learner", "bad", "tip"]
    assert [p.n for p in fig.parts] == [1, 2, 3]


def test_multiline_label_uses_array_and_keeps_math():
    fig = eqfig.convert(wrap(r"\ub{signal}{R(y)}{its reward\\($\pm 1$)}"))
    assert r"\begin{array}{c}\text{\scriptsize its reward}\\\text{\scriptsize ($\pm 1$)}\end{array}" in fig.main


def test_tikzmarknode_becomes_mark():
    fig = eqfig.convert(wrap(r"\min(\tikzmarknode{rho}{\rho_t}\,A_t)"))
    assert r"\htmlData{eq-mark=rho}{\rho_t}" in fig.main


def test_plain_text_is_the_equation_without_annotations():
    src = (SRC / "09_is_identity.tex").read_text(encoding="utf-8")
    assert eqfig.convert(src).plain == (
        r"\mathbb{E}_{y\sim\pL}\big[R(y)\big] \;=\; \mathbb{E}_{y\sim\pS}\Bigg[\,\frac{\pL(y)}{\pS(y)}"
        r"\cdot R(y)\,\Bigg]")
    src = (SRC / "11_tis_loss.tex").read_text(encoding="utf-8")
    assert eqfig.convert(src).plain == (
        r"\mathcal{L}_{\text{TIS}} \;=\; -\,\mathbb{E}_{y\sim\pS}\Bigg[\sum_{t=1}^{T}A_t\,\operatorname{sg}\big(\min(r_t,\,C)\big)"
        r"\,\log \pL(y_t)\Bigg]")


def test_defbox_parsed():
    src = (r"\input{preamble}\begin{tikzpicture}[remember picture]" "\n"
           r"\node[inner sep=0] (eq) {$\displaystyle \min(\tikzmarknode{rho}{\rho_t}\,A_t)$};" "\n"
           r"\node[defbox, above=28pt of eq.north -| rho] (box) {$\displaystyle \rho_t = \frac{\pL(y_t)}{\pO(y_t)}$};" "\n"
           r"\draw[link, shorten >=3pt] (box.south) -- (rho.north);" "\n"
           r"\end{tikzpicture}\end{document}")
    fig = eqfig.convert(src)
    assert len(fig.defs) == 1
    d = fig.defs[0]
    assert (d.target, d.side, d.color, d.label) == ("rho", "above", "defn", None)
    assert d.tex == r"\rho_t = \frac{\pL(y_t)}{\pO(y_t)}"


def test_defbox_with_labels():
    fig = eqfig.convert((SRC / "14_sc_definition.tex").read_text(encoding="utf-8"))
    assert [(d.target, d.side, d.color) for d in fig.defs] == [("s", "below", "score"), ("sbar", "below", "bad")]
    assert [d.label for d in fig.defs] == ["score of the token $y_t$", "average score under the sampler"]
    fig = eqfig.convert((SRC / "17_sc_tis_loss.tex").read_text(encoding="utf-8"))
    assert fig.defs[0].label == "capped ratio of the candidate $v$" and fig.defs[0].target == "w"


def test_all_sources_convert_except_handmade():
    for f in sorted(SRC.glob("*.tex")):
        fig = eqfig.convert(f.read_text(encoding="utf-8"))
        if f.stem in HANDMADE:
            assert fig is None, f.stem
        else:
            assert fig is not None, f.stem


def test_every_label_survives():
    for f in sorted(SRC.glob("*.tex")):
        if f.stem in HANDMADE:
            continue
        src = f.read_text(encoding="utf-8")
        fig = eqfig.convert(src)
        labels = [p.label for p in fig.parts]
        assert len(labels) == len(re.findall(r"\\[uo]bc?\{", src)), f.stem
        for lab in labels:
            for line in lab.split("\\\\"):
                assert line.strip() in fig.main, (f.stem, line)


def test_unknown_construct_returns_none():
    assert eqfig.convert(wrap("a", r"\fill[red] (0,0) rectangle (1,1);" + "\n")) is None
    assert eqfig.convert("no tikz here") is None


def test_colors_map_to_css_variables():
    assert eqfig.KATEX_COLORS["learner"] == "var(--eq-learner)"
    assert eqfig.KATEX_COLORS["black"] == "var(--eq-ink)"
    html = '<span style="color:learner;">x</span><span style="color:black">y</span>'
    assert eqfig.css_colors(html) == ('<span style="color:var(--eq-learner);">x</span>'
                                      '<span style="color:var(--eq-ink)">y</span>')


HEADS = ["On-Policy (Trainer = Sampler)", "Real RL Systems"]


def test_side_by_side_columns_from_the_source():
    # 06 and 07 are drawn side by side in the notebook too: a row of \colhead headings over a row of equations
    for stem, labels in (("06_sampling_source", ("tokens from the trainer", "tokens from the sampler")),
                         ("07_score_mean", ("cancels", "lean toward the sampler"))):
        cols = eqfig.columns(eqfig.marked_main((SRC / f"{stem}.tex").read_text(encoding="utf-8")))
        assert [h for h, _ in cols] == HEADS, stem
        for (_, tex), lab, n in zip(cols, labels, (1, 2)):
            assert lab in tex and f"eq-part={n}," in tex and "colhead" not in tex and "&" not in tex, stem
    assert eqfig.columns(r"x + y") is None


def test_over_labels_stand_clear_of_the_brace():
    # an over-label carries a depth strut, so it sits above tall neighbours (the sum's upper limit in Fig. 14)
    main = eqfig.convert(wrap(r"\sum^{M}\ob{bad}{x}{importance weight}\ub{signal}{y}{advantage}")).main
    over, under = main.split(r"\underbrace")
    assert r"\rule[" in over and r"\rule[" not in under
