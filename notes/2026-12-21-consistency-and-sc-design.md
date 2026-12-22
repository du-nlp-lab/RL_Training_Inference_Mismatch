# Notation consistency, Score Centering section, harsher-sampler appendix: design

## Why
The author keeps finding the same kind of inconsistency in different places ("written", bare r / rho, v vs y_v).
Fixes so far were local. This change sets notebook-wide rules, applies them everywhere at once, and pins them
with tests, so the author does not have to point at each place. It also makes Section 10 easier to follow and
moves the harsher-sampler study to the appendix with every method compared.

**Superseded on 2026-12-22 (rules 3 and 4):** candidates are $v$, not $y_v$ ($y_v$ looked like another position of the
answer); $\kappa$ is now the adjusted ratio $\tilde r_t$, $\tilde r_v$, and "weight" is kept for the network's weights
(the code still names the variable `weight`). Figure C samples a rollout $y$ and sums over its $T$ tokens.

## Rules (whole notebook: text, figures, captions, plot labels, code comments that print)
1. No "written". "the written token" -> "the token $y_t$"; the verb becomes "sampled" / "generated".
2. Per-token ratios always carry their token: $r_t = \pi_{\text{trainer}}(y_t)/\pi_{\text{sampler}}(y_t)$ and
   $\rho_t = \pi_{\text{trainer}}(y_t)/\pi_{\text{old}}(y_t)$; never a bare $r$ or $\rho$.
   Appendix B keeps $\rho(y)$ for the sequence ratio (the product of the $r_t$) and says once that it differs from $\rho_t$.
3. Centering sums run over $y_v \in \mathcal H$ with $\pi_{\text{sampler}}(y_v)$; the token at position $t$ is $y_t$
   (already done; kept by tests).
4. The score is defined only for $y_t$, in plain words; $\bar s$ is written with $\nabla_\theta \log \pi_{\text{trainer}}(y_v)$
   directly, so no $s_v$ is needed. The one-hot vector of $y_v$ is $e_{y_v}$.

## Section 10 (one section, two parts; user's call: no new section)
- **Part 1, Score Centering (SC):** Algorithm details (score in plain words; definition; values; "How to calculate it"
  in 4 short steps ending in the line of code; intuition; worked example; additive vs multiplicative; a short paragraph on
  what top-$k$ means for the result: with a truncated $\mathcal H$ the drift is removed only for the mass inside $\mathcal H$),
  Code, Compare (drift test: REINFORCE, TIS, SC; real rewards: true update, REINFORCE, SC), Train & impact (REINFORCE, TIS, SC).
- **Part 2, SC + TIS:** details (why: SC averages the signal over the sampler's tokens; the weight corrects that), Code,
  Compare (real rewards: true update, SC, SC + TIS), Train & impact (TIS, SC, SC + TIS).
- Figures: 19 (definition) with $y_t$ only; 20 (logit values) aligned on "="; 21 (SC loss) a brace on each term
  ("its gradient is $s_{y_t}$", "its gradient is $\bar s$") and one over the whole bracket ("its gradient is $\tilde s_{y_t}$");
  22 (SC + TIS) unchanged except rule 1.

## Appendix
- New **C. A harsher sampler**: what the massive activation is and how the INT8 sampler stores it, why doubling it flips
  the rounding (table kept), the settings (A = R, 3 seeds, 600 steps, same seeds as everywhere), one chart of the final
  success rate of every Part III method plus REINFORCE (REINFORCE, IS, TIS, CISPO, IcePop, SC, SC + TIS) with on-policy
  REINFORCE as the target line, then the discussion (kept, updated to the new numbers).
- verl becomes **D**, the Glossary **E**; every link updated.

## Not changed
Results of existing runs (same seeds; the full re-run must reproduce every number). Section numbers 1-11.
Section 5's general $y$ (the softmax score of any answer token).

## Approaches considered
- Local fixes where the author points (what we did so far): rejected, it is what caused the repeats.
- Rules + one sweep + tests (chosen).
- SC + TIS as its own Section 11: rejected by the author (keep it inside Section 10).

## Checks
Tests for rules 1-4; strict build (anchors); full notebook re-run with every existing number identical; then the RL
reviewer reads the whole notebook and its findings go to the author before any fix.
