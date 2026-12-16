# Professor's feedback (round 1): design

## Why
The professor reviewed the published tutorial. Readers often decide from the first few sentences and figures
whether to read on, so the page must show the problem and the result up front. The rest are clarity and
correctness requests. Work stays local (localhost:8765); nothing is pushed until the user has checked it.

## Approaches (opening of the page)
- **A, chosen:** a TL;DR (3–4 sentences), then Fig 8 (sampler vs trainer: the problem), then the
  "Final success rate, INT8 sampler" chart (the payoff). Fig 23 stays in the Summary, linked from the TL;DR.
- B: a TL;DR with Fig 8 and Fig 23. Rejected because Fig 23's `w_t`, `c` and sums are unreadable before the
  sections that define them.
- C: a TL;DR with Fig 8 only. Rejected because it shows the problem without the result.

## What changes
1. **Hero block at the top** (notebook cell 0, after the title; website hero area):
   - TL;DR text, approved by the user word for word (draft below).
   - Fig 8 shown again, unnumbered (its numbered copy stays in Section 4).
   - The final-results chart shown again. In the notebook it is a static picture of cell output 27, embedded
     as an attachment. On the website it is the same interactive Plotly chart, from the same spec.
2. **`sg` (stop-gradient):**
   - Define it at first use, the IS loss (Section 6, Fig 14's caption), as well as in the notation table.
   - Drop it where it wraps the sampler's `q`, which has no gradient anyway: Fig 21 (SC loss) and its text,
     the SC code comment, and Fig 23's centering term. In SC + TIS, write `q(v)·sg(w(v))`, because only `w`
     carries `p`.
   - Keep it on every ratio that contains `p`.
3. **Hyperlinked outline:** the Outline table becomes a nested list of links to every Part and section, in the
   style of the Annotated Transformer. The links must work in Jupyter and on the website. The section
   structure itself does not change.
4. **Download button** → `https://github.com/du-nlp-lab/RL_Training_Inference_Mismatch/blob/main/training_inference_mismatch.ipynb`.
5. **Algorithm code review:** check REINFORCE, PPO-Simplified, GRPO, IS, TIS, CISPO, IcePop, SC and SC+TIS
   against veRL's implementations for correctness, cleanliness and concision. A change that alters a result
   means re-running the notebook; report that before doing it.
6. **RL expert reviewer:** `.claude/agents/rl-reviewer.md`, a no-edit agent that reads the notebook, figures and
   code and reports ambiguities and errors, ranked, with evidence.

## Constraints
- The findings, numbers and story stay the same; wording changes are limited to items 1–3 and any approved fix.
- The notebook and the website stay aligned (the same checks as before: headings, figures, captions, plots).
- No push, no publish. Rebuild localhost after each step.

## TL;DR (approved by the user, 2026-12-16; it describes the problem, not the results)
> **TL;DR.** In RL for LLMs, a fast inference engine (the *sampler*, e.g. vLLM) writes the answers and a separate
> training engine (the *trainer*, e.g. FSDP) computes the gradients. They hold the same weights, but they compute
> slightly different probabilities for the same tokens. So the model learns from answers it did not quite write:
> training becomes quietly *off-policy*, and the updates drift. This notebook explains why the mismatch happens and
> what it does to REINFORCE, PPO and GRPO. It then builds the five fixes from scratch in PyTorch: importance
> sampling, truncated IS, CISPO, IcePop and score centering. Each one is trained on a small model you can run on
> a CPU.

The final-results chart stays in the hero block, under Fig 8 (the user's decision).

## Left to the builder
How the website reuses the chart spec, the anchor scheme for the outline links, and the exact `sg` wording.
