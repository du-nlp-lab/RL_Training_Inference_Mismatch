# The notebook's losses next to veRL (volcengine/verl, main, read 2026-12-16)

Sources: `verl/trainer/ppo/core_algos.py` and `verl/trainer/ppo/rollout_corr_helper.py`.

**Result: no correctness issues.** Every loss has the same formula, sign, clip bounds and stop-gradient placement as
veRL. The differences below are deliberate simplifications for a CPU-sized teaching model, and none changes a result.
The notebook's own check (the cell after the veRL port, "verl port == notebook function ✓") already asserts equal
gradients on a real INT8 batch.

| Notebook | veRL | Same? | Differences |
|---|---|---|---|
| `reinforce_loss` | `compute_policy_loss_reinforce` (no IS weights) | yes | veRL's default aggregation is `seq-mean-token-sum`; the notebook takes the mean over tokens. Every answer has the same length, so the two differ by the constant factor T, which the learning rate absorbs. |
| `ppo_simplified_loss` | `compute_policy_loss_vanilla` | yes | veRL also has the dual clip (`clip_ratio_c` = 3, applied only when A < 0) and clamps the log-ratio to [-20, 20]. The notebook leaves both out; it says this is PPO's clipped loss with no critic. Same `min` of the unclipped and clipped terms, ratio not detached, clip [1 - eps, 1 + eps]. |
| `grpo_advantages` | `compute_grpo_outcome_advantage` | yes | Same: `torch.std` (unbiased) + eps 1e-6. veRL also handles a group of size 1 (mean 0, std 1) and an option to skip the std division (Dr. GRPO); neither applies here (groups of 8). |
| `is_loss` | `compute_rollout_correction_weights` (threshold = no cap) + REINFORCE | yes | veRL clamps the log-ratio to [-20, 20] before `exp` (`SAFETY_BOUND`) and zeroes padding. The weight is detached in both. |
| `tis_loss` | the same, `rollout_is_threshold` = C | yes | Same `clamp(max=C)` on the detached weight. |
| `icepop_loss` | the same, threshold `"low_high"` | yes | Same inclusive band `low <= r <= high`, weight r inside, 0 outside, detached. |
| `cispo_loss` | `compute_policy_loss_cispo` | yes | veRL clips the weight on both sides, `[1 - clip_ratio_low, 1 + clip_ratio_high]`; the notebook clips only from above. The notebook's port uses `clip_ratio_low = 10`, so the lower bound is negative and never binds: identical in practice. |
| `score_centering_loss`, `sc_tis_loss` | `sc_correction` added to the REINFORCE loss (`pg_losses + advantages * sc_correction`) | yes | veRL receives `sc_correction` from outside the two files read (a logits processor); the notebook's port `verl_sc_correction` reproduces it and the notebook checks it against both functions. |

**Clean-up:** none needed. Each function is 4–7 lines. The one repeated line (`logp.gather(...)`) is repeated on
purpose, so every loss reads on its own, and the first one explains it.
