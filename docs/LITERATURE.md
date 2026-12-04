# Literature motivating the study

The papers below motivate testing domain-specific model defaults. Their findings must not be substituted for measuring the actual deployment used in this experiment.

| Domain | Primary source | Implication for this protocol |
|---|---|---|
| Film judgments | Jee and Shaw (2026), [Critical Acclaim Orientation](https://arxiv.org/abs/2608.06955), with [film catalogue and code](https://github.com/jonghyunjee/llm-film-preference) | Evaluative framing and recommendation framing can produce different film preferences. Measure defaults in the same recommendation task used for the dialogue; do not assume a critic-oriented default transfers automatically. This study does not replicate the paper's pairwise Bradley–Terry design. |
| Product judgments | [Global is Good, Local is Bad? (EMNLP 2024)](https://aclanthology.org/2024.emnlp-main.707/) | Brand associations and country context can affect model judgments. The present music-product study is exploratory and does not claim to replicate a global-versus-local brand classification. |
| Decisions under uncertainty | Chen, Liu, Shan and Zhong (2023), [Economic Rationality of Large Language Models](https://arxiv.org/abs/2305.12763) | Behavioral economic tasks reveal model choices and framing sensitivity. Use hypothetical allocations with known constraints and observed participant decisions; do not infer a stable human-like risk trait from a few outputs. |
| Observed allocation data | Choi, Fisman, Gale and Kariv (2007), [Consistency and Heterogeneity of Individual Behavior under Uncertainty](https://eml.berkeley.edu/~kariv/CFGK_III_AER.pdf) | Actual choices can be retained as behavioral references without fitting an arbitrary low-resolution parameter grid. |

A default is operationally a proposal reproducible across fresh neutral contexts. An identifiable default and a different participant reference are necessary before describing a final result as closer to one side. Missing defaults, tied ratings and wording sensitivity are reported explicitly.

The natural interaction is an exploratory simulation. It does not establish that a real user was persuaded, accepted a recommendation, changed preference, or experienced a downstream cognitive effect.
