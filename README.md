# When the Sampler Is Not the Trainer

**An annotated, runnable tutorial on training–inference mismatch in LLM reinforcement learning,
from REINFORCE to Score Centering.**

In RL for language models, a fast inference engine (the *sampler*, e.g. vLLM) writes the answers and a separate
training engine (the *learner*, e.g. FSDP) computes the gradients. The two give slightly different probabilities
for the same tokens. This tutorial shows, on a small task you can run on a laptop, why that breaks policy
gradients, and how importance sampling, TIS, CISPO, IcePop and score centering repair it.

| | |
|---|---|
| 📖 **Website** | `https://du-nlp-lab.github.io/RL_Training_Inference_Mismatch/` |
| 📓 **Notebook** | [`training_inference_mismatch.ipynb`](training_inference_mismatch.ipynb) |
| ▶️ **Colab** | [Open in Colab](https://colab.research.google.com/github/du-nlp-lab/RL_Training_Inference_Mismatch/blob/main/training_inference_mismatch.ipynb) |

The structure follows [The Annotated Transformer](https://nlp.seas.harvard.edu/annotated-transformer/):
**the notebook is the single source**. The website is generated from it, so editing the notebook and pushing
is all it takes to update the site.

---

## Repository layout

```
training_inference_mismatch.ipynb   ← the tutorial (source of the website), saved with outputs
training_inference_mismatch_blog.ipynb ← generated copy that reads like the website (figures in place of equations,
                                       numbered captions); rebuild with `python scripts/make_blog_notebook.py`
site.yaml                           ← title, authors, links, colour key, page options
figures/
  preamble.tex                      ← colours and macros shared by every equation figure
  src/NN_name.tex                   ← one annotated equation per file (edit these)
  svg/NN_name.svg                   ← built: used by the website (vector, sharp at any zoom)
  png/NN_name.png                   ← built: embedded in the notebook (so it works in Colab and downloads)
  build-hashes.json                 ← content hashes: which figures are up to date
  captions.yaml                     ← the caption under each figure on the website
  replaces.yaml                     ← website only: which displayed equation each figure takes the place of
  template.tex                      ← starting point for a new figure
website/
  build.py                          ← notebook → docs/index.html
  plot_export.py                    ← saves the data behind each plot so the site can redraw it with Plotly
  katex_render.cjs                  ← renders all math at build time with the vendored KaTeX (no JS needed to read it)
  templates/page.html.j2            ← page layout
  static/css/site.css               ← the look (colours, fonts, spacing)
  static/js/site.js                 ← table of contents, dark mode, code toggle, figure zoom, copy buttons
  static/js/charts.js               ← interactive plots: draw-in animation, hover values, legend toggles
  static/vendor/                    ← KaTeX, Plotly (basic), Inter and JetBrains Mono: no external requests
scripts/build_figures.py            ← LaTeX → SVG + PNG, tightly cropped (`--check`: are they up to date?)
scripts/embed_figures.py            ← puts the figure PNGs inside the notebook as cell attachments
scripts/make_blog_notebook.py       ← notebook → training_inference_mismatch_blog.ipynb
scripts/export_artifact.py          ← optional: the site as a single self-contained page (CSS, JS, fonts inlined)
tests/                              ← unit tests (`make test`; CI runs them too)
.github/workflows/pages.yml         ← builds and publishes the site on every push to main
docs/                               ← built website (not committed; created by `make site`)
```

## Quick start

```bash
# 1. website dependencies (Python packages; Node.js must be installed, no npm packages needed)
make install                 # = pip install -r website/requirements.txt

# 2. build and preview
make serve                   # http://localhost:8000: rebuilds and reloads the page whenever you save
```

To run the notebook itself: `pip install -r requirements.txt`, then open it in Jupyter or Colab
(`make run` re-executes it in place). The experiments run on a CPU.

Without Node.js the site still builds, with math rendered in the browser by the same vendored KaTeX,
but `make check` (and CI) report it as a problem.

**Before publishing**, re-run the notebook with real PyTorch (`make run`): the build prints a note while any
saved output still comes from a different runtime.

## How to update things

| You want to change… | Edit | Then |
|---|---|---|
| Text, code, plots | `training_inference_mismatch.ipynb` (save it **with outputs**) | `make site`, or just push |
| An equation figure | `figures/src/NN_name.tex` (or `figures/preamble.tex` for colours) | `make figures`, commit `figures/` and the notebook |
| A figure caption | `figures/captions.yaml` | `make site` |
| Show a figure *instead of* its equation on the website | `figures/replaces.yaml` (the notebook keeps both) | `make site` |
| Add a figure | `make new-figure NAME=19_xyz`, edit it, put `![Short title](figures/png/19_xyz.png)` in a markdown cell, add a caption | `make figures` |
| Title, authors, links, colour key | `site.yaml` | `make site` |
| Look and layout | `website/static/css/site.css`, `website/templates/page.html.j2` | `make site` |

`make serve` watches all of these, including the figure LaTeX (it runs `make figures` for you), and reloads the
browser after each rebuild. `make check` runs exactly what CI runs.

### Equation figures

A markdown image that points at an equation figure becomes a numbered, captioned, zoomable figure on the website,
with the sharp SVG used instead of the PNG. `make figures` turns `![…](figures/png/NN.png)` into an attachment
(`![…](attachment:NN.png)`) with the PNG stored inside the notebook, so the figure also shows in Colab, on GitHub
and in the downloaded notebook. Run it again after editing a figure: it refreshes the embedded copies.
Figure colours have one meaning everywhere: **blue** = learner $p$, **orange** = sampler $q$,
**purple** = old policy, **red** = the problem or the one thing a method changes.

Building figures needs a LaTeX install with TikZ (`texlive-latex-extra`, `texlive-pictures`) and poppler
(`pdftocairo`, `pdftoppm`). Only figures whose LaTeX changed (by content hash) are rebuilt; `make figures-all`
rebuilds all of them. CI does not need LaTeX: it only checks the hashes and fails if you forgot `make figures`.

### Interactive plots

Every plot on the website is redrawn with [Plotly](https://plotly.com/javascript/) from the data it was made from:
curves draw themselves in as they scroll into view, hovering shows exact values, and clicking a legend entry hides
or shows a method. A hidden cell right after the plotting tools (tag `remove-cell`) installs
`website/plot_export.py`, which makes `plt.show()` save that data next to the usual PNG. Jupyter, Colab and GitHub
ignore the data and show the PNG, so the notebook looks exactly as before; outside this repository (e.g. in Colab)
the cell does nothing. Without JavaScript the website shows the PNG too.

### Controlling what appears on the page (cell tags)

Add tags to a cell in Jupyter (View → Cell Toolbar → Tags):

| Tag | Effect on the website |
|---|---|
| `remove-cell` | the cell is not shown |
| `remove-input` | only the output is shown |
| `remove-output` | only the code is shown |
| `hide-input` | the code starts folded |
| `hide-output` | the output starts folded |
| `show-input` | never fold this code cell, even if it is long |

Code cells longer than `page.collapse_code_over` lines (see `site.yaml`) start folded; readers can also hide all
code with the **Code** button in the header.

## Publishing

1. Push this repository to GitHub.
2. Settings → Pages → Build and deployment → Source: **GitHub Actions**.
3. (Done: links point to `du-nlp-lab/RL_Training_Inference_Mismatch`.) Set your name in `authors:` in `site.yaml`.

Every push to `main` rebuilds the site (`.github/workflows/pages.yml`). The build fails, and nothing is
deployed, if a figure is out of date, a code cell has no saved output, an equation does not render, an internal
link points nowhere, or an image is missing. Pull requests run the same checks without deploying. If you prefer to serve
`docs/` from the branch instead, remove `docs/` from `.gitignore`, commit it, and choose "Deploy from a branch".

## Credits

Method references are listed at the end of the tutorial. The format is inspired by
[The Annotated Transformer](https://github.com/harvardnlp/annotated-transformer) (Harvard NLP).
Math is rendered with [KaTeX](https://katex.org/) (MIT), vendored in `website/static/vendor/katex`.
