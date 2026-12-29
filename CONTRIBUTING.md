# Editing the tutorial and building the site

The notebook `training_inference_mismatch.ipynb` is the single source. The website is generated from it.

## Setup

```bash
make install    # website dependencies (pip install -r website/requirements.txt); also needs Node.js, no npm packages
make serve      # http://localhost:8000, rebuilds and reloads on save
```

`make help` lists all targets. `make check` runs exactly what CI runs. Without Node.js the site still builds
(math renders in the browser instead), but `make check` flags it.

Before publishing, re-run the notebook with real PyTorch (`make run`). The build warns while any saved output
comes from a different runtime.

## Where to make a change

| To change | Edit | Then |
|---|---|---|
| Text, code, plots | the notebook (save **with outputs**) | `make site`, or just push |
| An equation figure | `figures/src/NN_name.tex` (colours: `figures/preamble.tex`) | `make figures`, commit `figures/` and the notebook |
| A figure caption | `figures/captions.yaml` | `make site` |
| Show a figure instead of its equation (website only) | `figures/replaces.yaml` | `make site` |
| Add a figure | `make new-figure NAME=19_xyz`, edit it, add `![Short title](figures/png/19_xyz.png)` to a markdown cell, add a caption | `make figures` |
| Title, authors, links, page options | `site.yaml` | `make site` |
| Look and layout | `website/static/css/site.css`, `website/templates/page.html.j2` | `make site` |

`make serve` watches all of these, including the figure LaTeX.

## Repository layout

```
training_inference_mismatch.ipynb       the tutorial, saved with outputs
site.yaml                               title, authors, links, page options
figures/  src/*.tex                     one annotated equation per file (edit these)
          svg/, png/                    built; SVG for the site, PNG for the notebook (loaded from GitHub)
          plots/                        the intro's plot picture for the notebook (written by embed_figures.py)
          preamble.tex, template.tex    shared colours/macros; starting point for new figures
          captions.yaml, replaces.yaml  captions; which equation each figure replaces on the site
          build-hashes.json             content hashes for up-to-date checks
website/  build.py                      notebook → docs/index.html
          plot_export.py                saves plot data so the site can redraw it with Plotly
          eqfig.py, katex_render.cjs    equation figures as live KaTeX math, rendered at build time
          templates/, static/           page layout, CSS, JS, vendored KaTeX/Plotly/fonts
scripts/  build_figures.py              LaTeX → SVG + PNG (--check: up to date?)
          embed_figures.py              notebook pictures for GitHub/Colab: centred, website-sized, from the repo
          export_artifact.py            optional: the site as one self-contained HTML file
tests/                                  unit tests (make test)
.github/workflows/pages.yml             build and deploy on push to main
docs/                                   built site (not committed)
```

## Equation figures

A markdown image pointing at `figures/png/NN.png` becomes a numbered, captioned, zoomable figure on the site.
`make figures` turns it into a centred `<img>` that loads the PNG from GitHub (site.yaml `figure_url`) at the
width it has on the site, so it shows in Colab (which hides cell attachments) and on GitHub at the right size, and it
gives every plot output a centred copy. Offline Jupyter shows the plain equation above each figure. Re-run it after
editing a figure; a changed figure shows in the notebook once it is on `main`. Colours mean the same thing everywhere: **blue** = trainer, **orange** = sampler,
and nothing else has a colour: braces, boxes and labels stay in the text colour.

Building figures needs LaTeX with TikZ (`texlive-latex-extra`, `texlive-pictures`) and poppler (`pdftocairo`,
`pdftoppm`). Only changed figures are rebuilt (`make figures-all` rebuilds everything). CI doesn't need LaTeX;
it only checks the hashes.

On the site, `website/eqfig.py` re-renders each figure's TeX with KaTeX, so the math is selectable text with
hover highlighting. Figure 18 and the sampler/trainer diagram have hand-written layouts in
`website/templates/figures/`. A figure using a TikZ construct `eqfig.py` doesn't support falls back to its SVG
(`build.py --strict` reports it).

## Interactive plots

A hidden `remove-cell` after the plotting tools installs `website/plot_export.py`, which makes `plt.show()` save
the plot data next to the PNG. The site redraws each plot with Plotly (hover values, legend toggles, Replay for
training curves, mean ± std over seeds). Jupyter, Colab and GitHub just show the PNG. Each method keeps one colour
across the page (red is reserved for the uncorrected run); the palette was checked for colour-blind separation.

## Cell tags

Set in Jupyter via View → Cell Toolbar → Tags.

| Tag | Effect on the site |
|---|---|
| `remove-cell` | hidden |
| `remove-input` / `remove-output` | show only output / only code |
| `hide-input` / `hide-output` | start folded |
| `show-input` | never fold this code cell |

Code cells longer than `page.collapse_code_over` lines (in `site.yaml`) start folded.

## Publishing

Settings → Pages → Source: **GitHub Actions**. Every push to `main` rebuilds and deploys. The build fails and
nothing deploys if a figure is out of date, a code cell has no saved output, an equation doesn't render, or a
link or image is broken. Pull requests run the same checks without deploying. To serve `docs/` from a branch
instead, remove it from `.gitignore`, commit it, and choose "Deploy from a branch".
