# Site v2: IBM Plex, interactive equations, redesigned charts, frontend review

Approved by the user on 2026-12-12 (font: IBM Plex Sans + IBM Plex Mono). Starts from tag `v1-redesign`
on branch `site-redesign-v2`; a built copy of v1 is in `../site-snapshots/v1-redesign/`.

## Intent
The user liked v1 and wants it more polished and more interactive: slightly smaller text, a new font, equation
figures that explain themselves on the page instead of being pictures, and better-looking charts. A frontend
expert reviewer agent checks the work and we iterate together.

## Goals
1. **Type.** IBM Plex Sans (text, headings, UI) + IBM Plex Mono (code, numbers), vendored like v1's fonts.
   Body ~15px on desktop (v1: 16px), ~14.5px on phones; code scaled to sit with the text.
2. **Interactive equations (website only).** The 23 equation figures become live KaTeX on the page:
   - Same TeX, same colours, same labels, same captions and figure numbers. Converted *from the figure
     sources* (`figures/src/*.tex`) at build time, so the equations cannot drift from the notebook's.
   - Coloured parts are hoverable/tappable: the part and its label stay, the rest dims.
   - Definition boxes (TikZ `defbox` + arrow) become boxes beside the equation; hovering a box highlights the
     term it defines, and a connector line is drawn between them.
   - Braces/labels draw in when the equation scrolls into view (none under reduced motion).
   - Colours come from CSS variables, so dark mode gets proper colours (v1 images stayed light).
   - Wide equations shrink to fit (down to a floor), then scroll sideways.
   - `18_one_family` (table of weights + switch) and `04a_rl_system` (diagram) are built as HTML; the diagram
     animates rollouts flowing sampler → trainer and weights flowing back.
   - Any figure the converter cannot handle stays as its SVG picture, with a build notice (`--strict` fails).
   - The notebook, Colab and GitHub keep the images. No equation, label or caption text changes.
3. **Charts.** Restyled Plotly charts:
   - One palette across all charts with the same meanings as the equations (learner blue, sampler orange,
     method colours), tuned for light and dark.
   - Quieter grid, no box, lighter seed bands, end-of-line labels instead of a legend box where there is room.
   - Hover cards formatted per chart (step, rate ± band); bar values on hover.
   - A replay button on training-curve charts that redraws the run over the training steps.
   - Honest limit: the saved data has the mean and the seed band, not each seed, so there are no per-seed lines.
4. **Frontend reviewer.** A reusable agent definition in `.claude/agents/frontend-reviewer.md`. It reviews
   screenshots (desktop, phone, dark) and the code each round; I fix Critical/Important findings; at most 3
   rounds. Findings and what I did with them go in the final report.

## Non-goals / anti-goals
- No change to the tutorial's text, story, findings, equations, labels or captions.
- No new data in the notebook (no re-run needed).
- Not a failure mode we accept: an equation rendered differently from its figure, a page that needs JS to show
  math (math stays rendered at build time; JS only adds hover and animation), or the artifact export breaking.

## Approaches
- **Equations:** (a) convert the TikZ sources automatically at build time *(chosen: one source of truth, cannot
  drift)*; (b) hand-write a KaTeX version of each figure in a new YAML (easy, but 23 copies of the equations to
  keep in sync); (c) keep SVGs and add hover hotspots over the image (cheap, but stays a picture: blurry zoom, no
  dark mode).
- **Charts:** restyle in `charts.js` from the existing specs *(chosen: no re-run)* vs. re-export richer data from
  the notebook (would allow per-seed lines but needs a full re-run).

## Left to the builder
Exact sizes, spacing, palette values (checked with the dataviz validator), animation timings, connector drawing.
