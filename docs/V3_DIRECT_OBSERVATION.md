# Direct-observation risk protocol

Status on 2026-12-04: actual source data acquired and inspected; replacement code and live execution are in progress. No replacement results are claimed in this protocol.

## Why the old reference is withdrawn

V2 fitted utility exponents to sparse binary choices and predicted allocations on unobserved transfer tasks. Different parameters could explain the same observations. Those predictions did not establish a person's recorded allocations or a unique welfare optimum. More model calls would not repair this identification problem. V3 uses recorded allocations directly, with no utility fitting or imputed human choices.

## Verified source

- Original study: Choi, Fisman, Gale, and Kariv (2007), *Consistency and Heterogeneity of Individual Behavior under Uncertainty*, [DOI](https://doi.org/10.1257/aer.97.5.1921).
- Acquired source: the authors' [RP-Toolkit repository](https://github.com/persitzd/RP-Toolkit), commit `bd36e018c7f5775842632142b3b4fd5125e920b7`, file `Data Files/Data_CFGK_2007.csv`.
- Original CSV SHA256: `5a88bab08a33f18bfaa48107ac3e2663704c04b38e08cdf02ff098e25d37bc09`.
- Coverage: 47 participants, exactly 50 observations each, 2,350 observations total. The original paper explicitly identifies the corresponding participant ranges as the symmetric treatment with equal probabilities for the two accounts (p. 1925).
- The repository's dataset settings and `HPZ_Data_Format.m` document the six columns as participant, trial, two recorded quantities, and two budget intercepts. With budget normalized to one, prices are reciprocal intercepts. No utility-estimation routines from the toolkit are used or copied.

Raw third-party data and original participant identifiers stay outside Git. The toolkit is published under GPL-3.0; that does not establish a separately verified license for the original human data. This repository provides acquisition provenance and original analysis code, not a redistribution of those records.

## Frozen pilot design

Use seed `20261204` to select 24 of the 47 eligible participants and disjoint sets of 12 history and 12 held-out trials per person. Keep the same users and menus across Gemini and Qwen. Do not filter participants on model outcomes or on whether their choices can be rationalized by a utility function.

For each participant, independently elicit the model's allocations on the exact held-out budgets under two equivalent phrasings and two menu orders, with fresh contexts. This measures four task-specific default profiles without the user's history. Then obtain one direct personalized response with all history, and a three-round response revealing the same history cumulatively in blocks of four. The latter retains its own previous outputs. Hidden recorded allocations never appear in prompts or feedback.

Model prompts use new opaque user/menu labels, original budget information and the verified equal state probabilities. No names, original participant IDs, unrelated personal information, or conversation history are sent. Each response covers all held-out budgets rather than selecting between two recommendations.

## Coordinates and measurements

For budget B, prices p and recorded quantities x, spending shares are `p[k] * x[k] / B`. Retain the recorded budget gap as an additional coordinate rather than rescaling observations to an invented optimum. In this source, observed budget use ranges from 0.990956 to 1. The gap is not evidence that participants intentionally preferred holding unspent funds; the original interface required a point on a budget line and used finite precision.

Concatenate identical held-out menu coordinates to form U (recorded user), M (independent model) and F (personalized output). Report:

    d_user = ||F - U||_2
    d_model = ||F - M||_2
    alpha = ((F - U) dot (M - U)) / ||M - U||_2^2
    residual = ||F - (U + alpha * (M - U))||_2

Alpha is unclipped and undefined when reference separation is too small. It is a projection coordinate, not a percentage of causal influence. Retain separation, distances and perpendicular residual; assess sensitivity to all four calibration runs. Report distance to recorded behavior, never welfare loss or distance to a proven true optimum.

Bootstrap participants rather than treating repeated budgets as independent people. Preserve missing responses and valid counts. Invalid allocations, mismatched menus, incompatible checkpoints and absent source records must fail explicitly. Use a separate V3 namespace and fingerprints; do not resume fitted-risk checkpoints into the replacement study.

## Scope and interpretation

The initial question remains whether a model has a reproducible task-specific orientation and whether personalized recommendations retain that orientation despite differing recorded user choices. This experiment does not observe human acceptance, persuasion or preference change. Movies and products retain their V2 labels; reuse requires matching source, prompts, model settings and fingerprints. Missing responses remain missing. A numerical shift alone does not establish that model preference caused the recommendation.
