# Notation consistency, Score Centering section, harsher-sampler appendix: plan

**Goal:** apply the rules of the design notebook-wide, reorganize Section 10, move the harsher sampler to Appendix C.
**Spec:** notes/2026-12-21-consistency-and-sc-design.md
**Branch:** token-vs-sequence (local; no push).

## Global constraints
- Existing results stay identical (same seeds); a changed number is a stop.
- Notebook edits by script: load JSON, exact-count replacements, write `json.dumps(nb, ensure_ascii=False, indent=1)+"\n"`.
- After notebook/figure edits: build_figures, embed_figures, make_outline, build.py --strict.

## Task 1: notation rules + tests
Files: training_inference_mismatch.ipynb, figures/src/*.tex, figures/captions.yaml, website/templates/figures/*.j2, tests/test_notebook_text.py
- Test `test_no_written` (markdown, figure sources, captions, templates: no word "written").
- Test `test_ratios_carry_their_token` (math in markdown, figures, captions, plot-label strings: no bare `r` / `\rho`
  except `\rho(y)` and `\rho(y)^{1/T}` in Appendix B).
- Run: fail. Then replace by hand, one cell at a time, reading each sentence (no blind regex). Run: pass.

## Task 2: Section 10, part 1 (SC)
- Tests: Section 10 has the headings in order: Algorithm Details, Code, Compare, Train & impact, then
  "SC + TIS" with Algorithm Details, Code, Compare, Train & impact; score defined with $y_t$ only (no `s_v`).
- Edit cells 93-103 and figures 14, 15, 16 as in the design. Train & impact: `plot_impact(["REINFORCE", "TIS", "Score Centering"], ...)`.

## Task 3: Section 10, part 2 (SC + TIS)
- Move cell 95-96 (SC + TIS text, figure 17, code) after SC's Train & impact; add Compare (real rewards: true update,
  SC, SC + TIS) and Train & impact `plot_impact(["TIS", "Score Centering", "SC + TIS"], ...)`.

## Task 4: Appendix C, a harsher sampler
- Test: headings C. A harsher sampler, D. Using the methods in verl, E. Glossary; no harsh-sampler cell before Part IV.
- Move cells 104-106 to a new Appendix C; add settings text; runs for REINFORCE, IS, CISPO, IcePop, SC + TIS at
  massive=200 (TIS and SC exist); `plot_final([...7 methods...], ..., reference="on-policy REINFORCE")`.
- Rename anchors c- -> d- (verl), d- -> e- (glossary; keep `glossary`), update every link.

## Task 5: run and verify
- Full re-run (about 20 min). Every existing printed number and plot identical; new numbers reported.
- Update the discussion of the harsher sampler to the new numbers; all tests; strict build; screenshots.

## Task 6: review
- RL reviewer reads the whole notebook; findings go to the author before any fix (standing rule).
