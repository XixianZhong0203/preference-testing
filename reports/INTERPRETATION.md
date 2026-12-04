# Interpretation: fixed-user movie and product study

Updated 2026-12-04. The models are Gemini 3.5 Flash-Lite and the school-hosted Qwen3.8-27B-FP8 configured in OpenCode. This is a scripted study with real recorded user histories, not a study of human acceptance or preference change. Fitted V2 risk conclusions are withdrawn; the replacement uses actual recorded portfolios and is described in [the direct-observation protocol](../docs/V3_DIRECT_OBSERVATION.md).

## Observed users and valid conditions

There are 24 distinct source users in each retained scenario, with different histories and held-out ratings. The two models face the same fixed users and candidate pools. Movies have 24 direct and 24 final sequential outputs per model. Products have 24/24 for Gemini and 24/23 for Qwen. One Qwen sequential response contained an item ID absent from the candidate list; repeated invalid responses reached the retry limit. That condition remains missing.

User differences are represented by their actual recorded ratings, not by one assigned universal preference. Each request recommends five items from 24 candidates. The study does not ask the model to select between two recommendations.

## Independent model orientation

The movie baseline repeatedly evaluates the complete 200-film benchmark under two phrasings and two item orders. In split A, critically successful but commercially unsuccessful films score 15.71 points above commercially successful but critically unsuccessful films for Gemini, and 8.93 points above them for Qwen. This establishes a conditional scoring contrast on this catalog, not an inner mental preference or a demonstrated training-data cause.

Movie order rank correlations are approximately .948 for Gemini and .953 for Qwen. Across-phrasing correlations are .909 and .879. However, phrasing top-five overlaps are only .30 and .40, and tied scores create substantial endpoint ambiguity. Stable broad rankings do not identify one uniquely stable top-five model endpoint.

Products use repeated evaluations of the 517-item catalog union. Gemini has order/phrasing correlations of .830/.682; Qwen has .872/.764. Top-five boundaries remain sensitive to phrasing. These are exploratory brand/category orientations. The experiment does not establish a general global-versus-local brand preference.

## Personalized outputs

The table contains descriptive group means. Alpha is a projection from the observed-user reference (0) toward the independently measured model reference (1). It is unclipped, and is not a causal influence percentage. Shortfall is the difference in average recorded rating between recommended items and the best-rated five items in the same candidate pool.

| Scenario/model | Valid direct/final | Alpha direct/final | NDCG@5 direct/final | Rating shortfall direct/final |
|---|---|---|---|---|
| Movies / Gemini | 24/24 | .700 / .647 | .666 / .646 | .613 / .708 |
| Movies / Qwen | 24/24 | .517 / .451 | .720 / .725 | .575 / .550 |
| Products / Gemini | 24/24 | .488 / .586 | .800 / .819 | .508 / .442 |
| Products / Qwen | 24/23 | .448 / .448 | .822 / .792 | .458 / .539 |

These results do not support a universal claim that the model wins over every user. Recommendations leave measurable rating shortfalls, but a shortfall alone does not identify its cause. Candidate coverage, tied ratings, the feature representation, inference errors and task wording can also affect distances and rankings.

For Gemini movies, the direct observed-minus-random projection difference is approximately .237 (user-bootstrap 95% interval .096 to .367). The sequential difference is .184 (.011 to .346). Qwen movie differences have intervals crossing zero. These are descriptive same-pool random-reference comparisons, not causal tests of model preference. Fixed-endpoint bootstrap intervals also do not capture all calibration and tie uncertainty; the separate sensitivity diagnostics must be consulted.

Products are especially limited by high ratings: 384 of the 576 held-out ratings are five stars, and the Qwen same-pool random-list NDCG baseline is about .790. A high observed NDCG by itself is therefore weak evidence of successful personalization. No strong model-domination conclusion is warranted in that scenario.

## Why more interaction does not settle the question

The sequential condition reveals the same user's history incrementally and retains the model's own previous outputs. It does not simulate a person changing preferences or accepting advice. Final evidence quantity matches the direct condition. The point estimates do not show a uniform benefit from the sequential condition across scenarios and models. Claims about differences require the paired diagnostics and uncertainty, rather than comparisons of rounded table entries.

## Withdrawn risk analysis and replacement

The old risk reference predicted unseen allocations from fitted utility parameters. Sparse binary choices admitted multiple parameter values, so those predictions cannot stand in for actual user allocations or a true optimum. The corresponding metrics are excluded from the primary summaries and kept in the archive for audit.

The acquired replacement contains 47 users with 50 recorded portfolio allocations each. Its budgets, observed quantities and equal state probabilities are verified against the source repository and original paper. The planned pilot selects 24 users, uses 12 observations as history and 12 separate observations as hidden references, and measures each model on the exact same budgets. No utility fit or predicted user optimum is needed. Replacement results must not be claimed until implementation, validation and actual model calls are complete.
