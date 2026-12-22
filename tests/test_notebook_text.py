"""Notebook wording rules from the professor's feedback (2026-12-16)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = json.loads((ROOT / "training_inference_mismatch.ipynb").read_text(encoding="utf-8"))
SRC = ROOT / "figures" / "src"
text = lambda c: "".join(c["source"]) if isinstance(c["source"], list) else c["source"]  # noqa: E731
CELLS = [text(c) for c in NB["cells"]]

# sg around the sampler's probability alone: q has no gradient, so the sg is not needed there
SG_ON_Q = re.compile(r"\\operatorname\{sg\}\s*(\\big)?\(\s*(\\pS\(v\)|q_t\(v\)|q\(v\))\s*(\\big)?\)"
                     r"|\\operatorname\{sg\}\\big\(\s*(\\pS\(v\)|q_t\(v\))\s*\\,"
                     r"|sg\(q(_t)?(\(v\))?\)")      # sg(q), sg(q_t(v)); not sg(q*w - alpha*p), which holds p


def test_no_sg_on_the_sampler_probability():
    for f in sorted(SRC.glob("*.tex")):
        assert not SG_ON_Q.search(f.read_text(encoding="utf-8")), f.stem
    for i, s in enumerate(CELLS):
        assert not SG_ON_Q.search(s), f"cell {i}"


def test_sc_tis_keeps_sg_on_the_weight_only():
    f17 = (SRC / "17_sc_tis_loss.tex").read_text(encoding="utf-8")
    assert r"\sum_{y_v\in\mathcal{H}}\operatorname{sg}(" in f17 and r"\,\pS(y_v)\,\log\pL(y_v)" in f17   # kappa_v first
    assert "operatorname{sg}" not in (SRC / "18_one_family.tex").read_text(encoding="utf-8")   # the map shows no sg (user's call)
    sc_tis = next(s for s in CELLS if r"\mathcal L_{\text{SC+TIS}}" in s)
    assert r"\sum_{y_v\in\mathcal H} \operatorname{sg}(\kappa_v)\,\pi_{\text{sampler}}(y_v)" in sc_tis and r"\operatorname{sg}(\kappa_t)" in sc_tis


def test_centering_sums_run_over_y_v():
    """The centering term sums over tokens y_v in H (like y_t), never over a bare v."""
    import re
    bare = re.compile(r"\\sum_\{v\\in|\(v\)|(?<!y_)v\\sim")
    for f in ("14_sc_definition", "15_sc_logit_values", "16_sc_loss", "17_sc_tis_loss", "18_one_family"):
        assert not bare.search((SRC / f"{f}.tex").read_text(encoding="utf-8")), f
    for s in CELLS:
        if r"\mathcal L_{\text{SC" in s or "centering term" in s:
            assert not bare.search(s), s[:80]


def test_sg_defined_where_it_is_first_used():
    md = [(i, s) for i, s in enumerate(CELLS) if NB["cells"][i]["cell_type"] == "markdown"]
    notation = next(i for i, s in md if "Notation" in s)
    first = next(s for i, s in md if i > notation and r"\operatorname{sg}" in s)
    assert "stop-gradient" in first.lower()


def test_score_centering_names_the_token_y_t():
    """Section 10 and its figures write the token at position t as y_t, never a bare y (user's call)."""
    import re
    bare = re.compile(r"(?<![\\a-zA-Z])y(?![_a-zA-Z])")
    sec = next(s for s in CELLS if 'id="sec-10-score-function-centering"' in s)
    for m in re.finditer(r"\$\$?[^$]+\$\$?", sec):
        assert not bare.search(m.group(0)), m.group(0)
    for f in ("14_sc_definition", "15_sc_logit_values", "16_sc_loss", "17_sc_tis_loss"):
        assert not bare.search((SRC / f"{f}.tex").read_text(encoding="utf-8").split("(eq)", 1)[1]), f


# ── notebook-wide notation rules (notes/2026-12-21-consistency-and-sc-design.md) ──
MD = [text(c) for c in NB["cells"] if c["cell_type"] == "markdown"]
FIG_TEXT = ([p.read_text(encoding="utf-8") for p in sorted(SRC.glob("*.tex"))]
            + [(ROOT / "figures" / "captions.yaml").read_text(encoding="utf-8")]
            + [p.read_text(encoding="utf-8") for p in sorted((ROOT / "website" / "templates" / "figures").glob("*.j2"))])
LABELS = [m.group(0) for c in NB["cells"] if c["cell_type"] == "code"
          for m in re.finditer(r'r"[^"\n]*\$[^"\n]*"', text(c))]          # matplotlib math labels
MATH = re.compile(r"\$\$?[^$]+\$\$?")
BARE_RATIO = re.compile(r"(?<![\\a-zA-Z_{.])r(?![_a-zA-Z(.])|\\rho(?![_a-zA-Z(])")   # not the r of w.r.t.


def test_no_written():
    """The word "written" is not used anywhere a reader sees (user's call): the token at position t is y_t."""
    for s in MD + FIG_TEXT:
        assert not re.search(r"\bwritten\b", s), re.search(r".{0,60}\bwritten\b.{0,40}", s).group(0)


def test_ratios_carry_their_token():
    """Per-token ratios are r_t and rho_t, never a bare r or rho; Appendix B's sequence ratio is rho(y)."""
    for s in MD + FIG_TEXT + LABELS:
        for m in MATH.finditer(s):
            assert not BARE_RATIO.search(m.group(0)), m.group(0)[:120]


def test_harsher_sampler_is_appendix_c_with_every_method():
    heads = [(i, l) for i, c in enumerate(NB["cells"]) if c["cell_type"] == "markdown"
             for l in text(c).splitlines() if re.match(r"#{1,2} ", l)]
    names = [l for _, l in heads]
    appendix = [l for l in names if re.match(r"## [A-Z]\. ", l)]
    assert [l[3] for l in appendix] == list("ABCDE"), appendix
    assert appendix[2] == "## C. A harsher sampler"
    assert appendix[3] == "## D. Using the methods in verl"
    assert appendix[4] == "## E. Glossary"
    part_iv = next(i for i, l in heads if l.startswith("# Part IV"))
    harsh = [i for i, c in enumerate(NB["cells"]) if "massive=200" in text(c) and c["cell_type"] == "code"]
    assert harsh and all(i > part_iv for i in harsh)
    runs = "".join(text(NB["cells"][i]) for i in harsh)
    assert '{name} · harsh sampler' in runs
    for name in ["REINFORCE", "IS", "TIS", "CISPO", "IcePop", "Score Centering", "SC + TIS"]:
        assert f'("{name}", ' in runs, name
    every = "\n".join(text(c) for c in NB["cells"])
    for gone in ["#d-glossary", "#c-using-the-methods-in-verl", "#impact-on-a-harsher-sampler"]:
        assert gone not in every, gone


def test_appendix_b_runs_print_nothing():
    cell = next(c for c in NB["cells"] if c["cell_type"] == "code" and "B_METHODS = [" in text(c))
    assert not [l for l in text(cell).splitlines() if l.startswith("print_monitor(")] and "show=False" in text(cell)
    assert not [o for o in cell.get("outputs", []) if o.get("name") == "stdout"]
