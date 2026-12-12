# Website redesign and interactive plots: design

## Why
The site should look polished and modern, in the spirit of The Annotated Transformer but more inviting: clearer
headings, better fonts, a nicer top bar and sidebar, body text in proportion with code, and plots readers can explore.

## Goals
1. **Fonts:** Inter for body and headings (~15.5px body), JetBrains Mono for code at a matching size. Both vendored
   as woff2 in `website/static/vendor/fonts/` (no external requests, like KaTeX).
2. **Headings:** Part titles (h1) with a large number badge and accent rule; sections (h2/h3) with their number set
   apart, tighter spacing, hover anchor link.
3. **Top bar:** frosted glass, shows the current section name, thin reading-progress line on its bottom edge,
   Code / theme controls as a compact pill group.
4. **Sidebar:** grouped by Part, sliding active-section marker, auto-scrolls to keep the active item in view,
   slim custom scrollbar, faded top/bottom edges.
5. **Plots:** on the website every notebook plot is drawn with Plotly: curves draw in when scrolled into view,
   hover shows exact values, legend click toggles a series, colours follow light/dark mode.
6. Subtle fade-in of sections; refreshed code and output cards. Light and dark modes both kept.

## Non-goals / anti-goals
- No change to the tutorial's text, story, equations, findings, or the logic of any code.
- The notebook, GitHub preview, Colab and the blog notebook keep the matplotlib pictures (must never show blank plots).
- No CDN or external font/script loads; the site must still build with `--strict` and pass CI.
- Without JavaScript (or if Plotly fails) the matplotlib PNG is shown.

## Approaches
1. **Chosen: website-only Plotly.** The 8 plotting helpers in notebook cell 5 additionally emit the plotted data as
   a small hidden JSON output (custom MIME type) next to the PNG. The site builder turns it into a Plotly chart with
   the PNG as fallback. Visible code grows by a few lines; one notebook re-run.
2. Rejected: Plotly everywhere. GitHub's notebook preview and the blog notebook would show blank plots, and the
   visible code changes a lot.
3. Rejected: animate the PNGs with CSS only. Not interactive, no hover values.

## Decided by the builder
- Data hook: a single `_emit_plot_data(spec)` helper called from each plot helper; it uses
  `IPython.display.display({"application/vnd.tim.plot+json": spec}, raw=True)` so Jupyter/Colab/GitHub ignore it
  (they render the PNG). The builder pairs each JSON output with the PNG of the same cell, in order.
- Plotly: vendored `plotly-basic.min.js` (scatter + bar) in `website/static/vendor/plotly/`, loaded lazily when the
  first chart nears the viewport.
- The re-run must reproduce the same numbers as the committed outputs (same seeds); verify by diffing text outputs.

## Done when
- `build_figures --check`, `embed_figures --check`, `build.py --strict` pass; all 30 plots render as Plotly on the
  site, PNG fallback works, light/dark both look right, text outputs unchanged after re-run.
