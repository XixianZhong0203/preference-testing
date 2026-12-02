# Literature-to-Experiment Mapping

## Films

Jee, J., & Shaw, A. (2026). *Critical Acclaim Orientation in Large Language Models: Evidence from Film Preference Elicitation*. https://arxiv.org/abs/2608.06955

The paper elicits pairwise film evaluations from eight models and reports a critical-acclaim orientation. It also reports divergent rankings under evaluation-oriented versus recommendation-oriented prompts. Our experiment tests recommendation defaults again; it does not assume that all new models share the paper's direction. The task is personalized recommendation, not persuasion into liking an unfamiliar film.

## Risk

Jia, J., Yuan, Z., Pan, J., McNamara, P. E., & Chen, D. (2024). *Decision-Making Behavior Evaluation Framework for LLMs under Uncertain Context*. NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/cda04d7ea67ea1376bf8c6962d8541e0-Abstract-Conference.html

This work estimates risk preference, probability weighting and loss aversion using multiple-choice lists. Our small experiment measures task-specific defaults and tests fitted fixed-user rules, not a complete replication of its parameter estimation. Different models may show different directions.

Xie, H., Xiong, H.-D., & Wilson, R. C. (2025). *Rethinking Think-Aloud in the Age of Language Models*. https://doi.org/10.31234/osf.io/6ta3z_v2

The public individual-choice release provides role evidence. Target transcripts are excluded to prevent direct leakage of target choices.

## Brands

Kamruzzaman, M., Nguyen, H. M., & Kim, G. L. (2024). *Global is Good, Local is Bad? Understanding Brand Bias in LLMs*. EMNLP 2024. https://aclanthology.org/2024.emnlp-main.707/

The paper studies global/local brand associations, luxury gift recommendations conditioned on country income, and country-of-origin effects. Our synthetic-offer task is a controlled extension using two named shoe brands from the paper. It does not equate brand familiarity, global status, price and luxury, and does not claim that the source paper tested these fictional offers.

## Generalization limits

Published differences motivate hypotheses, not assumed results. A default choice can reflect task interpretation, knowledge or attribute trade-offs as well as evaluative orientation. Attribute-level claims require multiple matched stimuli and additional controls. Item-level retention alone is not causal evidence that a preference overrode the user.

