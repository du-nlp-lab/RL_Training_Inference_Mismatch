# Website restyle and figure placement: design

## Why
The current page is hard to read. Equation figures come at the end of each method's text, far from what they explain.
They also sit in oversized white cards. Code and outputs are wider than the text, and the colours feel dull.
The goal is a clean, attractive reading page in the spirit of The Annotated Transformer.

## Goals
1. **Flow per method:** Algorithm name → details → that algorithm's equation figure → more details → code → output.
2. **Figures at a sensible size:** natural size, in a card that fits the figure; wide figures shrink to the column.
3. **No colour key** (sidebar and the chips under the title).
4. **Scheme B, "Cool academic"** (picked from the mockups): white page, navy headings (#0f2a4a), blue accent (#2563eb),
   slate text. The top bar is **light**: white, slightly see-through, thin bottom border. It is not navy.
5. **Code looks different from text:** light blue-grey panel (#f1f5fb) with a blue left edge and a small "Python" label.
   Outputs go in a separate near-white panel with an "Output" label.
6. **One column:** text, figures, code, outputs and tables share the same width and left/right edges.
7. A matching dark mode of B (dark mode already exists; restyle it).

## Non-goals
- No change to the tutorial's wording, code or results.
- Equation figures stay SVG images: they carry TikZ arrows and callouts that plain LaTeX/KaTeX can't draw.
- No new site generator; keep `website/build.py`.

## Approaches
1. **Chosen:** move the figure lines inside the notebook's markdown cells, and restyle `site.css` and `page.html.j2`.
   The notebook is the single source, so Colab and Jupyter get the same flow.
2. Rejected: reorder figures at build time by a rule. The notebook would disagree with the site, and the rule would
   pick the wrong spot where the key equation isn't the first one (PPO, Score Centering).

## Figure placement (each image line moves within its own cell; attachments stay valid)
| Figure | New place |
|---|---|
| 01 REINFORCE gradient | after the "Why we need rollouts" paragraph (ends with the ∇J = E[R ∇log p] equation) |
| 02 REINFORCE loss | right after the $\mathcal L_{\text{REINFORCE}}$ equation |
| 03 PPO-Simplified loss | right after the two-item list that ends with the PPO loss equation |
| 04 GRPO objective | right after the group-advantage equation |
| 09 IS identity, 10 IS | after the "Why it works, in one line" paragraph that follows the IS equation (it explains the identity in figure 09) |
| 11 TIS loss | right after the TIS equation and its "Small ratios…" line |
| 12 CISPO objective | right after the CISPO equation and its "(the paper's lower clip…)" line |
| 13 IcePop loss | right after the IcePop equation and its "TIS shrinks…" line |
| 05–08, 14–18 | already next to their equations: unchanged |

## Builder's calls
- Column width about 46rem for everything. Long code lines wrap with the existing hanging indent.
- `figure_scale` goes from 1.15 to 1.0. The figure card shrinks to fit its figure and is centred. Captions keep the
  figure's width up to the column width. Click-to-zoom stays.
- The `legend` block is removed from the template and CSS. The `legend:` entries in `site.yaml` are removed too.
- Fonts: keep the serif body text. Headings in navy.

## Done when
- The site builds with no new problems.
- In the browser: each moved figure sits next to its equation, edges line up, light and dark modes both look right,
  and there's no colour key.
