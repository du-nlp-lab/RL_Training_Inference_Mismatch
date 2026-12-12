# Website Redesign + Interactive Plots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A polished site (Inter + JetBrains Mono, better headings, top bar, sidebar) whose notebook plots are animated, hoverable Plotly charts, without changing the tutorial's content.

**Architecture:** A hidden notebook cell installs `website/plot_export.py`, which wraps `plt.show` so every plot is saved as one output bundle `{image/png, application/vnd.tim.plot+json}`. Jupyter/Colab/GitHub show the PNG; `website/build.py` turns the bundle into a chart container with the PNG as fallback; `website/static/js/charts.js` draws it with vendored Plotly. Look and feel live in `site.css`, `page.html.j2`, `site.js`.

**Tech Stack:** Python 3 (matplotlib, IPython), Jinja2, vanilla JS, Plotly basic bundle 2.x, Inter / JetBrains Mono variable woff2 (OFL), pytest, Node (for JS unit tests).

**Spec:** `notes/2026-12-12-site-redesign-design.md`

## Global Constraints
- No change to the tutorial's text, story, equations, findings, or the logic of any visible code cell.
- No external requests at runtime: fonts and Plotly are vendored under `website/static/vendor/`.
- `build_figures.py --check`, `embed_figures.py --check`, `build.py --strict` must pass.
- Text outputs after the re-run must equal the committed ones (same seeds).
- The page must work without JavaScript (PNG shown) and in both light and dark mode.
- `scripts/export_artifact.py` must still produce a self-contained page (fonts and Plotly inlined).

## Review Focus
- Colab / a plain Jupyter without the `website/` folder: the hidden cell must silently do nothing.
- A plot whose serialisation fails: the PNG must still be shown (no exception in the cell).
- Theme toggled after charts are drawn: chart colours must follow.
- Reduced-motion users (`prefers-reduced-motion`): no draw-in animation.
- Narrow screens (<640px): charts fit the column, the mobile sidebar still opens/closes.

---

### Task 1: Plot export hook
**Files:** Create `website/plot_export.py`, `tests/test_plot_export.py`; Modify `training_inference_mismatch.ipynb` (new hidden cell after the plotting-helper cell).

**Interfaces — Produces:**
- `figure_spec(fig) -> dict`: `{"axes": [ {domain:[x0,x1,y0,y1], title, xlabel, ylabel, xlim, ylim, xscale, yscale, xticks:[[pos,label]], yticks, legend:bool, lines:[{x,y,color,width,dash,alpha,label,marker,ref:"data"|"xaxes"|"yaxes"}], fills:[{x,y,color,alpha}], bars:[{x,y,w,h,color,alpha,label,orient}], spans:[{axis:"x"|"y",lo,hi,color,alpha}], texts:[{x,y,ref,text,color,size,ha,va,rotation}] } ]}`. Colours as `#rrggbb`.
- `install() -> None`: replaces `matplotlib.pyplot.show` with a function that, for the current figure, displays `{"image/png": <same bytes the inline backend would make>, "application/vnd.tim.plot+json": spec}` and closes it; on any serialisation error it displays the PNG alone.

- [ ] Step 1: tests `test_line_and_fill`, `test_bars_and_hbars`, `test_axvline_is_axes_ref`, `test_spans_and_texts`, `test_log_scale`, `test_install_falls_back_to_png` (Agg backend, assert the spec fields above).
- [ ] Step 2: run `python -m pytest tests/test_plot_export.py -q` → FAIL (module missing).
- [ ] Step 3: implement.
- [ ] Step 4: tests PASS.
- [ ] Step 5: insert the hidden cell (tags `remove-cell`): `try: sys.path.insert(0,"website"); import plot_export; plot_export.install()` / `except ImportError: pass`.
- [ ] Step 6: re-run the notebook; diff text outputs against the committed notebook → identical; count of PNG outputs unchanged (30).
- [ ] Step 7: commit.

### Task 2: Builder renders chart bundles
**Files:** Modify `website/build.py`; Create `tests/test_build_chart.py`.
**Interfaces — Consumes:** bundle from Task 1. **Produces:** `<figure class="output output-chart"><img …fallback…><script type="application/json" class="chart-spec">…</script></figure>`; `{% if has_charts %}` flag for the template.
- [ ] Step 1: test `test_bundle_becomes_chart` (fallback img present, JSON parses, `</` escaped) and `test_png_only_unchanged`.
- [ ] Step 2: FAIL → Step 3: implement in `Page.output` → Step 4: PASS → Step 5: commit.

### Task 3: Vendored fonts + Plotly, chart renderer
**Files:** Create `website/static/vendor/fonts/{inter,jetbrains-mono}/…woff2 + LICENSE`, `website/static/vendor/plotly/plotly-basic.min.js + LICENSE`, `website/static/js/charts.js`, `tests/test_charts.cjs`; Modify `page.html.j2`, `scripts/export_artifact.py`.
**Interfaces — Produces:** `toPlotly(spec, theme) -> {data, layout}` (pure, exported for Node tests); charts lazy-load Plotly when within 600px of the viewport; draw-in over 900 ms (lines reveal left→right, bars grow from 0), skipped under reduced motion; relayout on `data-theme` change.
- [ ] Step 1: `node tests/test_charts.cjs` asserting: one trace per line/bar label, axes domains copied, axes-ref lines become `shapes`, dark theme sets light font colour.
- [ ] Step 2: FAIL → Step 3: implement → Step 4: PASS.
- [ ] Step 5: export_artifact inlines font files and Plotly; run it → no `static/` left.
- [ ] Step 6: commit.

### Task 4: Visual redesign
**Files:** Modify `website/static/css/site.css`, `website/templates/page.html.j2`, `website/static/js/site.js`, `website/build.py` (heading numbers).
- Fonts: body Inter 15.5px/1.7, headings Inter, code JetBrains Mono .84rem; text and code share the column.
- Headings: build wraps a leading section number (`0.10`, `5.2`, `Part IV —`) in `<span class="h-num">`; h1 parts get a badge and accent rule; hover `#` anchor.
- Top bar: frosted, current-section label (`.topbar-section`, updated by scroll-spy), progress line on its bottom edge, pill group for Code / theme / GitHub.
- Sidebar: sliding active marker, fade masks top/bottom, slim custom scrollbar (WebKit + `scrollbar-color`), part labels.
- Motion: section fade-in via IntersectionObserver, disabled under reduced motion.
- [ ] Step 1: test `test_heading_numbers` (in `tests/test_build_chart.py`) → FAIL → implement → PASS.
- [ ] Step 2: CSS/template/JS; strict build passes.
- [ ] Step 3: headless-Edge screenshots (light, dark, narrow) reviewed; fix what looks wrong.
- [ ] Step 4: commit.

### Task 5: Final verification
- [ ] All three CI checks + pytest + node test pass; artifact export runs; regenerate blog notebook; commit.
