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
    assert r"\sum_{v\in\mathcal{H}}\pS(v)\,\operatorname{sg}(" in f17 and r"\,\log\pL(v)" in f17   # the order of Figure C
    assert "operatorname{sg}" not in (SRC / "18_one_family.tex").read_text(encoding="utf-8")   # the map shows no sg (user's call)
    sc_tis = next(s for s in CELLS if r"\mathcal L_{\text{SC+TIS}}" in s)
    assert r"\sum_{v\in\mathcal H} \pi_{\text{sampler}}(v)\,\operatorname{sg}(\tilde r_v)" in sc_tis and r"\operatorname{sg}(\tilde r_t)" in sc_tis


def test_candidates_are_v_and_the_old_symbols_are_gone():
    """y_t is the sampled token, v any candidate at the same position (y_v looked like another position of the answer);
    the factor on a push is the adjusted ratio, never kappa or a "weight w" (that word is for the network)."""
    for where, s in EVERYWHERE:
        for gone in ("y_v", r"\kappa", "correction factor", "weight w", "$w = "):
            assert gone not in s, (where, gone)
    fig = (SRC / "18_one_family.tex").read_text(encoding="utf-8")
    assert r"y\sim\pS" in fig and r"\sum_{t=1}^{T}" in fig and r"\tilde r_v" in fig      # a whole rollout, then its tokens


def test_method_losses_are_written_like_figure_c():
    """Every loss is an expectation over answers of a sum over their tokens, A_t first (user's call); only the two
    engines have a colour in the figures."""
    losses = [l for s in CELLS for l in s.split("\n") if re.match(r"(\$\$|)\\mathcal L_\{\\text\{(REINFORCE|PPO|PPO\+TIS|IS|TIS|CISPO|IcePop|SC|SC\+TIS)\}\} = ", l)]
    assert len(losses) == 9
    for l in losses:
        assert re.search(r"= -\\,\\mathbb E_\{y\\sim \\pi_\{\\text\{(trainer|old|sampler)\}\}\}\\Big\[\\sum_\{t=1\}\^\{T\} ", l), l[:120]
    for name in ("02_reinforce_loss", "03_ppo_simplified_loss", "10b_is_loss", "11_tis_loss", "13_icepop_loss", "16_sc_loss", "17_sc_tis_loss"):
        tex = (SRC / f"{name}.tex").read_text(encoding="utf-8")
        assert r"\sum_{t=1}^{T}" in tex and r"\frac{1}{M}" not in tex, name
    colours = re.findall(r"\\definecolor\{(\w+)\}", (SRC.parent / "preamble.tex").read_text(encoding="utf-8"))
    assert colours == ["learner", "sampler"]


def test_sg_defined_where_it_is_first_used():
    md = [(i, s) for i, s in enumerate(CELLS) if NB["cells"][i]["cell_type"] == "markdown"]
    notation = next(i for i, s in md if "Notation" in s)
    first = next(s for i, s in md if i > notation and r"\operatorname{sg}" in s)
    assert "stop-gradient" in first.lower()


def test_score_centering_names_the_token_y_t():
    """Section 4.5 and its figures write the token at position t as y_t, never a bare y (user's call);
    a y drawn from the sampler, as in Figure C, is the whole answer."""
    import re
    bare = re.compile(r"(?<![\\a-zA-Z])y(?![_a-zA-Z]|\\sim)")
    sec = next(s for s in CELLS if 'id="sec-4-5-score-centering"' in s)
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
    """Per-token ratios are r_t and rho_t, never a bare r or rho; Appendix B's sequence ratio is r(y)."""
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
    part_iv = next(i for i, l in heads if l.startswith("# Part 5"))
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


# ---- every place a reader sees: markdown, code (with comments), printed outputs, plot data, figures, captions ----
def _outputs(c):
    for o in c.get("outputs", []):
        yield "".join(o.get("text", ""))
        for k, v in o.get("data", {}).items():
            if k.endswith("json"):
                yield json.dumps(v, ensure_ascii=False)
            elif k == "text/plain":
                yield "".join(v)


EVERYWHERE = [(f"cell {i}", text(c)) for i, c in enumerate(NB["cells"])] + \
             [(f"output {i}", t) for i, c in enumerate(NB["cells"]) for t in _outputs(c)] + \
             [(p.name, p.read_text(encoding="utf-8")) for p in sorted(SRC.glob("*.tex"))] + \
             [(p.name, p.read_text(encoding="utf-8")) for p in sorted((ROOT / "website" / "templates" / "figures").glob("*.j2"))] + \
             [("captions.yaml", (ROOT / "figures" / "captions.yaml").read_text(encoding="utf-8"))]


def test_tokens_are_sampled_or_generated_never_written():
    bad = [(w, m.group(0)) for w, s in EVERYWHERE for m in re.finditer(r"[^\n]{0,40}\b(write|writes|written|writing|wrote)\b[^\n]{0,20}", s, re.I)]
    assert not bad, bad[:8]


BARE_SYMBOL = re.compile(r"w = (r|ρ|rho)\b(?!<sub>|_)|\br = \d|-> r\b|importance ratio \$r\$|weight, \$\\kappa\$|factor \$\\kappa\$"
                         r"|\br = p/q|r_\{i,t\}|weight r\b|ratio r\b(?! *=|<sub>|_|\u0303)|ratio ρ\b(?!<sub>|_)|ratios r = |w\(r\)")


def test_ratio_symbols_carry_their_token_everywhere():
    bad = [(w, m.group(0)) for w, s in EVERYWHERE for m in BARE_SYMBOL.finditer(s)]
    assert not bad, bad[:8]


def test_reinforce_gradient_figure_uses_the_reward():
    f = (SRC / "01_reinforce_gradient.tex").read_text(encoding="utf-8")
    assert "R(y)" in f and "A(y)" not in f


def test_ppo_caption_describes_a_one_sided_clip():
    cap = (ROOT / "figures" / "captions.yaml").read_text(encoding="utf-8")
    assert "direction its advantage pushes" in cap


def test_y_is_an_answer_until_section_3_2_then_one_token():
    sec5 = next(s for s in CELLS if 'id="sec-3-2-what-the-mismatch' in s)
    assert "In this section, $y$ is one token" in sec5
    assert r"a\sim" not in (SRC / "09_is_identity.tex").read_text(encoding="utf-8")
    glossary = next(s for s in CELLS if "## E. Glossary" in s)
    assert r"| score | $\nabla\log \pi_{\text{trainer}}(y_t)$" in glossary


def test_sc_tis_is_explained_as_tis_plus_a_correction():
    s = next(s for s in CELLS if "### 4.5.2 SC + TIS" in s)
    assert "r_v > C" in s and "exactly IS" in s
    code = next(s for s in CELLS if "Real rewards: SC + TIS vs SC" in s or "Real rewards: TIS, SC and SC + TIS" in s)
    assert '"TIS": average_update(tis_loss, TOY_Q)' in code and "mean |error|" in code


def test_appendix_c_measures_the_ratio_tails_and_cites_the_paper_exactly():
    i = next(i for i, s in enumerate(CELLS) if "## C. A harsher sampler" in s)
    j = next(j for j, s in enumerate(CELLS) if "## D. Using the methods in verl" in s)
    part = "\n".join(CELLS[i:j])
    assert "rollout(ckpt" in part and "r_t < 0.5" in part
    assert "INT4 KV cache" in part and "§5.4" in part and "about 30%" not in part
    assert "stand-in for heavier quantization" in part


def test_matching_the_target_is_hedged_the_same_everywhere():
    assert not [s for s in CELLS if "above the on-policy target" in s or "end above the on-policy target" in s]


def test_section_4_5_is_called_score_centering():
    every = "\n".join(CELLS)
    assert "## 4.5 Score Centering\n" in every and "Score Function Centering" not in every


def test_notation_table_defines_c_the_scores_and_r_v():
    rows = [l for l in CELLS[2].splitlines() if l.startswith("| $")]
    joined = "\n".join(rows)
    for sym in (r"$c$", r"$s_{y_t}$", r"$\bar s$", r"$r_v$"):
        assert sym in joined, sym


def test_appendix_b_says_where_its_numbers_come_from():
    i = next(i for i, s in enumerate(CELLS) if "**INT8: a tie.**" in s)
    assert "show=True" in CELLS[i] and "print_monitor" in CELLS[i]



def test_the_top_set_of_tokens_is_top_n_never_top_k():
    """The sampler's top tokens are the top-n (verl's key topk_log_probs keeps its name;
    "top-k sampling", a named sampling method, is not this set)."""
    pat = re.compile(r"top-\$k\$(?! sampling)|\\text\{top-\}k|top-\{\{ m\(\"k\"\) \}\}|top-k(?! sampling)(?!_)|top k\b|\$k\$ (most likely |tokens)|\$k\$ = 32|\$k = 32")
    bad = [(w, m.group(0)) for w, s in EVERYWHERE if not w.startswith("output") for m in pat.finditer(s)]
    assert not bad, bad[:8]


def test_the_text_says_adjusted_ratio_not_weight():
    """Outside the verl appendix (whose settings verl itself calls weights) the prose calls a
    method's multiplier the adjusted ratio, never a weight. The code may still call it
    `weight` or `w`, as the notation table says."""
    verl = next(i for i, c in enumerate(NB["cells"]) if re.search(r"^## D\.", "".join(c["source"]), re.M))
    pat = re.compile(r"with weight \d|\b(?:IS|IS-type|TIS|capped|clipped) weights?\b|weight of TIS")
    bad = [(i, m.group(0)) for i, c in enumerate(NB["cells"][:verl]) if c["cell_type"] == "markdown"
           for m in pat.finditer("".join(c["source"]))]
    assert not bad, bad


def test_every_citation_in_the_text_links_to_its_paper():
    """A reader can click any 'Author et al., year' citation, the DeepSeek reports and the
    paper Appendix C quotes, also inside sections that open with a 'Paper Link' line."""
    refs = next(i for i, c in enumerate(NB["cells"]) if re.search(r"^## References", "".join(c["source"]), re.M))
    cite = re.compile(r"[A-Z][\w-]+(?:, [A-Z]\w+)? et al\.,? \(?(?:ICML )?\d{4}|\(DeepSeek-V3\.2\)|DeepSeek-R1\)|the paper's §")
    bad = []
    for i, c in enumerate(NB["cells"][:refs]):
        s = "".join(c["source"])
        if c["cell_type"] != "markdown":
            continue
        unlinked = re.sub(r"\[[^\]]*\]\([^)]*\)", "", s)
        bad += [(i, m.group(0)) for m in cite.finditer(unlinked)]
    assert not bad, bad
    for url in ("arxiv.org/abs/2512.23075", "arxiv.org/abs/2512.02556", "richardli.xyz/rl-collapse"):
        assert sum(url in "".join(c["source"]) for c in NB["cells"][:refs]) >= 1, url
