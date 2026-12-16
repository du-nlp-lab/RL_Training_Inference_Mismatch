# Professor's feedback round 1: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Act on the professor's feedback: a hero block up front, `sg` cleaned up and defined, a linked outline,
the download button pointing at GitHub, the algorithm code checked against veRL, and an RL expert reviewer.

**Architecture:** The notebook stays the single source. `website/build.py` renders it, and
`scripts/make_blog_notebook.py` derives the blog copy. New notebook structure (the hero cell, outline anchors)
gets matching handling in the builder, the blog generator and `embed_figures.py`, so the notebook and the website
stay aligned.

**Tech stack:** Python (markdown-it, BeautifulSoup, Jinja2), KaTeX through Node, TikZ through MiKTeX, Plotly,
PyTorch 2.15 on CPU.

**Spec:** notes/2026-12-16-prof-feedback-design.md

## Global constraints
- Nothing is pushed or published. The user checks everything on http://localhost:8765/ first.
- The findings, numbers and story stay the same. The TL;DR text is exactly the approved text in the spec.
- A code change that could change a result is a stop: report it to the user before re-running the notebook.
- After every task: `make check`-equivalent passes (pytest, both node test files, `build_figures --check`,
  `embed_figures --check`, `build.py --strict`), and the blog notebook is regenerated.
- Figure numbering on the website and in the blog notebook stays 1–23. Hero copies are unnumbered.

## Review focus
1. Duplicate HTML ids: the hero copy of Fig 8 and the outline anchors must not repeat an id already on the page.
2. The hero chart picture in the notebook going stale after a re-run: `embed_figures.py --check` must catch it.
3. Outline links that work on the website but not in Jupyter (or the reverse).
4. The `sg` edits changing a `replaces.yaml` match, so that an equation is shown twice or a figure is missing.
5. A "cleaned" loss function that is not numerically identical (value and gradient) to the original.

---

### Task 1: `sg` cleaned up and defined
**Files:** figures/src/16_sc_loss.tex, 17_sc_tis_loss.tex, 18_one_family.tex; notebook cells 61 (IS), 89–92 (SC,
SC+TIS); figures/captions.yaml (10b); tests/test_notebook_text.py (new).
- [ ] Test `test_sg_only_where_needed`: no figure source and no notebook cell contains `sg` applied to `\pS`/`q`
  alone (regex `\\operatorname\{sg\}\\big\(\\pS\(v\)\\big\)`, `sg(q`), and SC+TIS uses `\pS(v)\,\operatorname{sg}(`.
- [ ] Test `test_sg_defined_at_first_use`: the first markdown cell after the notation table that uses
  `\operatorname{sg}` also says "stop-gradient". Run both: RED.
- [ ] Edit: 16: `\sum_v \pS(v)\log\pL(v)`. 17 and 18: `\pS(v)\,\operatorname{sg}(w(v))`. Cell 89: "q comes from the
  sampler, so it is a constant". Cell 90: drop the `sg(q)` wording. Cells 91 and 92: `q(v)·sg(w(v))`. Cell 61: one
  sentence defining sg at its first use. Caption 10b: "sg = stop-gradient: …". Tests GREEN.
- [ ] `build_figures.py`, `embed_figures.py`, `make_blog_notebook.py`; `replaces.yaml` still matches (strict build).
  Check the PNGs visually. Commit.

### Task 2: Download button opens the notebook on GitHub
**Files:** site.yaml (`links.notebook_url`), website/templates/page.html.j2, tests/test_build_links.py (new).
- [ ] Test: the built hero's "Download the notebook" href is
  `https://github.com/du-nlp-lab/RL_Training_Inference_Mismatch/blob/main/training_inference_mismatch.ipynb`, with no
  `download` attribute. RED → template uses `links.notebook_url` when it is set → GREEN. Commit.

### Task 3: Hyperlinked outline
**Files:** scripts/make_outline.py (new), notebook cell 1, website/build.py (anchor de-duplication),
tests/test_outline.py (new).
- `make_outline.py` reads every level-1 and level-2 heading, computes the website id with `build.slugify` and the
  `sec-` rule, writes `<a id="ID" name="ID"></a>` at the top of each heading's cell (idempotent), and rewrites the
  Outline table in cell 1 as a nested list of `[text](#ID)` links (Parts → sections). The "How every method section
  is organized" and Notation tables stay.
- `build.py`: an empty `<a id>` whose id equals the heading it precedes is removed, so there is one id per element.
- [ ] Tests: every outline link resolves to a heading id on the built site and to an anchor in the notebook; every
  level-1/2 heading is listed; there are no duplicate ids in docs/index.html; running the script twice changes
  nothing. RED → implement → GREEN.
- [ ] Fix the existing `#c-glossary` link so it also resolves in Jupyter. Commit.

### Task 4: Hero block
**Files:** notebook cell 0 split into title / hero (tag `hero`) / intro; website/build.py; website/templates;
site.css; scripts/embed_figures.py; scripts/make_blog_notebook.py; tests/test_hero.py (new).
- Hero cell: the approved TL;DR, `![The sampler and the trainer](attachment:04a_rl_system.png)` and
  `![Final success rate, INT8 sampler](attachment:hero_chart.png)`.
- build.py: hero-tagged cells render as `<section class="tldr">` straight under the page header. Equation figures
  there are unnumbered, with id `hero-<stem>`. An image whose alt equals a chart's spec title renders as that
  interactive chart (the spec is read from the code output), and it is a problem under --strict if no chart matches.
- embed_figures.py: `hero_chart.png` is refreshed from that chart output's PNG, and `--check` fails when it is stale.
- make_blog_notebook.py: the hero cell gets no figure number or caption.
- [ ] Tests: figure numbers are still 1–23 and Fig 8's numbered copy is still in Section 4; the hero has a live
  Fig 8 and an interactive chart; `--check` detects a stale hero picture; the blog notebook's hero has no
  "Figure N". RED → implement → GREEN.
- [ ] CSS: the TL;DR card, plus the two figures side by side on desktop and stacked on phones. Screenshots in
  light, dark and phone. Commit.

### Task 5: Algorithm code checked against veRL
**Files:** notebook code cells for reinforce, ppo_simplified, grpo, is, tis, cispo, icepop, sc, sc_tis, and the
verl-port cell 113; tests/test_losses_equivalent.py (new).
- [ ] Fetch veRL's `verl/trainer/ppo/core_algos.py` and its rollout-correction code (public raw GitHub files) and
  compare each loss: the formula, detach placement, clipping bounds, aggregation (token-mean), and signs.
- [ ] Write every finding to the ledger as a correctness issue (stop; tell the user) or a cleanliness issue.
- [ ] For each cleanliness edit: a test that runs the old and new function on random inputs (seeded) and asserts
  identical loss and gradients (`torch.allclose`, atol 1e-7). RED (new function missing) → edit → GREEN. No
  re-run is needed when the functions are identical. Commit.

### Task 6: RL expert reviewer
**Files:** .claude/agents/rl-reviewer.md (new).
- [ ] Agent: an RL-for-LLMs expert (policy gradients, PPO/GRPO, importance sampling, the veRL internals); tools
  Read, Grep, Glob, Bash; no edits. It reads the notebook, the figure sources and captions, and the code. It
  reports ambiguities, errors, undefined symbols and claims that are not supported, ranked, with a cell or figure
  reference for each, at most 20.
- [ ] Run it. Fix Critical/Important findings that are presentation or wording; findings about correctness or
  content go to the user. Commit.

### Task 7: Verify and hand over
- [ ] The full check suite; the notebook ↔ website alignment script (headings, figures 1–23, captions, plots);
  no duplicate ids; the site rebuilt and served on localhost:8765; screenshots of the hero, outline, Fig 21–23.
- [ ] Report to the user: what changed, the veRL comparison, the RL reviewer's findings, the rulings. No push.
