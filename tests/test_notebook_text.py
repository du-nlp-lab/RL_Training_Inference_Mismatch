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
