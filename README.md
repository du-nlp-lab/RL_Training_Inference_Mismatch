# When the Sampler Is Not the Trainer

An annotated, runnable tutorial on training–inference mismatch in LLM reinforcement learning,
from REINFORCE to score centering.

[**Read online**](https://du-nlp-lab.github.io/RL_Training_Inference_Mismatch/) ·
[**Notebook**](training_inference_mismatch.ipynb) ·
[**Open in Colab**](https://colab.research.google.com/github/du-nlp-lab/RL_Training_Inference_Mismatch/blob/main/training_inference_mismatch.ipynb)

In RL for language models, a fast inference engine (the *sampler*, e.g. vLLM) generates the rollouts and a
separate training engine (the *trainer*, e.g. FSDP) computes the gradients. The two assign slightly different
probabilities to the same tokens. On a small task that runs on a laptop CPU, this tutorial shows why that breaks
policy gradients and how importance sampling, TIS, CISPO, IcePop and score centering fix it.

## What's inside

- **Part 0: Setup.** Mini-Countdown task, verifier, a tiny policy model with an INT8 sampler, the training loop.
- **Part I: Policy gradients.** REINFORCE, PPO-Simplified (no critic), GRPO.
- **Part II: The mismatch.** Where it comes from and what it does to each algorithm.
- **Part III: The fixes.** IS, TIS, CISPO, IcePop, score centering (SC), SC + TIS.
- **Part IV: Summary.** All methods side by side.
- **Appendix.** Stale sampler weights, token-level vs sequence-level correction, a harsher sampler, using the methods in verl, glossary.

## Running it

```bash
pip install -r requirements.txt
jupyter notebook training_inference_mismatch.ipynb
```

Or open it in Colab. No GPU needed.

Following [The Annotated Transformer](https://github.com/harvardnlp/annotated-transformer), the notebook is the
single source: the website is generated from it on every push to `main`. To edit the tutorial or build the site
locally, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Method references are listed at the end of the tutorial. The format is inspired by
[The Annotated Transformer](https://github.com/harvardnlp/annotated-transformer) (Harvard NLP).
The site vendors [KaTeX](https://katex.org/) (MIT), [Plotly.js](https://plotly.com/javascript/) (MIT) and
[IBM Plex](https://github.com/IBM/plex) (SIL OFL 1.1).

License: [MIT](LICENSE)
