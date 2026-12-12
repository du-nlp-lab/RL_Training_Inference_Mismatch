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
        r"\mathbb{E}_{a\sim\pL}\big[R(a)\big] \;=\; \mathbb{E}_{a\sim\pS}\Bigg[\,\frac{\pL(a)}{\pS(a)}"
        r"\cdot R(a)\,\Bigg]")
    src = (SRC / "11_tis_loss.tex").read_text(encoding="utf-8")
    assert eqfig.convert(src).plain == (
        r"\mathcal{L}_{\text{TIS}} \;=\; -\frac{1}{M}\sum_{t=1}^{M}\operatorname{sg}\big(\min(r_t,\,C)\big)"
        r"\,A_t\,\log \pL(y_t)")


def test_defbox_parsed():
    fig = eqfig.convert((SRC / "03_ppo_simplified_loss.tex").read_text(encoding="utf-8"))
    assert len(fig.defs) == 1
    d = fig.defs[0]
    assert (d.target, d.side, d.color, d.label) == ("rho", "above", "defn", None)
    assert d.tex == r"\rho_t = \frac{\pL(y_t)}{\pO(y_t)}"


def test_defbox_with_labels():
    fig = eqfig.convert((SRC / "14_sc_definition.tex").read_text(encoding="utf-8"))
    assert [(d.target, d.side, d.color) for d in fig.defs] == [("s", "below", "score"), ("sbar", "below", "bad")]
    assert [d.label for d in fig.defs] == ["score of token $v$", "average score under the sampler"]
    fig = eqfig.convert((SRC / "17_sc_tis_loss.tex").read_text(encoding="utf-8"))
    assert fig.defs[0].label == "TIS weight, on both terms" and fig.defs[0].target == "w"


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


def test_array_rows_split_heading_and_math():
    main = eqfig.marked_main((SRC / "06_sampling_source.tex").read_text(encoding="utf-8"))
    rows = eqfig.array_rows(main)
    assert [h for h, _ in rows] == ["On-Policy (Trainer = Sampler)", "Real RL Systems"]
    assert "tokens from the learner" in rows[0][1] and "eq-part=1," in rows[0][1]
    assert "tokens from the sampler" in rows[1][1] and "eq-part=2," in rows[1][1]
    assert all("\\text{On" not in t and "\\qquad" not in t for _, t in rows)
    assert eqfig.array_rows(r"x + y") is None


def test_over_labels_stand_clear_of_the_brace():
    # an over-label carries a depth strut, so it sits above tall neighbours (the sum's upper limit in Fig. 14)
    main = eqfig.convert(wrap(r"\sum^{M}\ob{bad}{x}{importance weight}\ub{signal}{y}{advantage}")).main
    over, under = main.split(r"\underbrace")
    assert r"\rule[" in over and r"\rule[" not in under


def test_aligned_rows_give_each_line_whole():
    main = eqfig.marked_main((SRC / "07_score_mean.tex").read_text(encoding="utf-8"))
    rows = eqfig.aligned_rows(main)
    assert len(rows) == 2 and all("&" not in r and "aligned" not in r for r in rows)
    assert "cancels" in rows[0] and "eq-part=1," in rows[0]
    assert "lean toward the sampler" in rows[1] and r"\neq 0" in rows[1]
    assert eqfig.aligned_rows(r"x = y") is None
