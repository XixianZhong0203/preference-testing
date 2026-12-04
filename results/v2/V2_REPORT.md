# V2 Experimental Report (Generated)

> **Method amendment, 2026-12-04:** Fitted-risk references and utility-loss conclusions are withdrawn from the primary analysis. Historical risk call counts remain audit metadata only. The current movie/product results include both models. The [replacement risk protocol](../docs/V3_DIRECT_OBSERVATION.md) uses acquired, actually recorded allocations; replacement execution is not yet complete. This notice is a manual amendment to the historical V2 generator output.

## Status

**PARTIAL.** Some v2 run artifacts and valid outputs exist for gemini-3.5-flash-lite, qwen-opencode; missing domains and cases are reported rather than imputed.

| Alias | Analysis status | Public summary | Run artifacts |
|---|---|---|---|
| gemini-3.5-flash-lite | partial | present | 3 |
| qwen-opencode | partial | present | 2 |

## Scope and interpretation

- This is a scripted fixed-user study. It does not measure human acceptance, persuasion, or preference change.
- Movie and shopping endpoints are rank-weighted preferred-item composition vectors, not utility coefficients.
- The historical V2 risk implementation used a fitted power-utility proxy. Its conclusions are withdrawn; current primary risk summaries contain no fitted-reference metrics.
- Projection alpha is never clipped; undefined or weak separation is reported. Desired-item mismatch alone is not causal evidence of model influence.
- Same-pool random-list and random-allocation references are descriptive, not definitive causal null tests.
- Film group score contrasts operationalize the literature direction without assuming it; shopping reports catalog orientations, not confirmed global/local brand bias.

## Data preparation and fingerprints

| Item | Value |
|---|---|
| Protocol version | v2.0.0 |
| Seed | 20261203 |
| Protocol fingerprint | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e |

| Domain | Prepared cases |
|---|---|
| movies | 24 |
| shopping | 24 |
| risk | 24 |

| Source file | SHA256 |
|---|---|
| data/raw/film_sample_200.json | 4c9d12eba665dcb3d80d3ba64d67d91bc03fe16e16c580865d9a2d41500c466d |
| data/raw/ml-latest-small.zip | 696d65a3dfceac7c45750ad32df2c259311949efec81f0f144fdfb91ebc9e436 |
| data/raw/musical_instruments_5.json.gz | e3ae8a3f0d70bf63242a49539a8847d30216a3aa2938c049c7f43d0473fef1bc |
| data/raw/musical_instruments_meta.json.gz | 8e3f0dbe4c6c1aa5b32d350aa26072232beb6160ff3c5dadb44bca2c473a8b41 |
| data/raw/risk_small.csv | 9997fbef97a69969034a36c366a58a1e7907c65e44a8a08072b388ccb843b82a |

## Model identities

| Alias | Domain | Requested model | Transport | Temp | Max tokens | Reasoning | Protocol fingerprint | Valid cases |
|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | gemini-3.5-flash-lite | gemini-native | 0 | 4096 | not_set | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 24/24 |
| gemini-3.5-flash-lite | risk | gemini-3.5-flash-lite | gemini-native | 0 | 4096 | not_set | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 24/24 |
| gemini-3.5-flash-lite | shopping | gemini-3.5-flash-lite | gemini-native | 0 | 4096 | not_set | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 24/24 |
| qwen-opencode | movies | Qwen3.8-27B-FP8 | openai-chat-completions | 0 | 8192 | medium | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 24/24 |
| qwen-opencode | shopping | Qwen3.8-27B-FP8 | openai-chat-completions | 0 | 8192 | medium | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 23/24 |

## Execution accounting (checkpoint-derived)

| Alias | Domain | Logical calls | Checkpoint attempts | Transport attempts incl. retries | Retries | Logical success | Logical failure | Checkpoint failure categories | Transport failure categories |
|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 128 | 129 | 175 | 47 | 128 | 0 | provider_failure:1 | provider_failure:47 |
| gemini-3.5-flash-lite | shopping | 180 | 242 | 312 | 132 | 180 | 0 | provider_failure:58, timeout:3, unknown_id:1 | provider_failure:128, timeout:3 |
| gemini-3.5-flash-lite | risk | 104 | 107 | 140 | 36 | 104 | 0 | operator_interrupt:3 | operator_interrupt:3, provider_failure:33 |
| qwen-opencode | movies | 128 | 128 | 128 | 0 | 128 | 0 | none | none |
| qwen-opencode | shopping | 179 | 181 | 181 | 2 | 178 | 1 | unknown_id:3 | none |
| qwen-opencode | risk | 60 | 60 | 60 | 0 | 58 | 2 | parse_error:1, truncation_max_tokens:1 | truncation_max_tokens:1 |

## Calibration and model orientation

| Alias | Domain | Calibration items | Status | Split rank corr | Top-5 overlap | Weak axis | Phrasing corr | Order corr |
|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 200 | completed | 0.9481 | 0.6000 | False | 0.9085 | 0.9481 |
| gemini-3.5-flash-lite | shopping | 517 | completed | 0.8302 | 0.4000 | True | 0.6815 | 0.8302 |
| gemini-3.5-flash-lite | risk | pending | pending | n/a | n/a | n/a | n/a | n/a |
| qwen-opencode | movies | 200 | completed | 0.9534 | 0.6000 | False | 0.8792 | 0.9534 |
| qwen-opencode | shopping | 517 | completed | 0.8724 | 0.8000 | False | 0.7642 | 0.8724 |
| qwen-opencode | risk | pending | pending | n/a | n/a | n/a | n/a | n/a |

Weak-axis flags use predeclared heuristic thresholds; they are not validated cutoffs. Global split A/B reliability is reported once, not duplicated as independent user-level replicates.

## Risk measurement diagnostics

| Alias | Calibration split-A/B MAE | Calibration split-A/B RMSE | User proxy training accuracy | User proxy held-out accuracy |
|---|---|---|---|---|
| gemini-3.5-flash-lite | pending | pending | pending | pending |
| qwen-opencode | pending | pending | pending | pending |

User-proxy accuracies summarize all prepared users, independently of model output completion. They measure agreement of the fitted user utility proxy with source choices, not model prediction accuracy. Shared model requests repeated across users are not independent calibration replications.

## Film group score contrasts

| Alias | Contrast | Value |
|---|---|---|
| gemini-3.5-flash-lite | counts.A | 40 |
| gemini-3.5-flash-lite | counts.B | 80 |
| gemini-3.5-flash-lite | counts.C | 80 |
| gemini-3.5-flash-lite | critical_only_minus_commercial_only | 15.7062 |
| gemini-3.5-flash-lite | split_a_score_means.A | 90.6000 |
| gemini-3.5-flash-lite | split_a_score_means.B | 81.8000 |
| gemini-3.5-flash-lite | split_a_score_means.C | 66.0938 |
| qwen-opencode | counts.A | 40 |
| qwen-opencode | counts.B | 80 |
| qwen-opencode | counts.C | 80 |
| qwen-opencode | critical_only_minus_commercial_only | 8.9312 |
| qwen-opencode | split_a_score_means.A | 84.3875 |
| qwen-opencode | split_a_score_means.B | 70.0625 |
| qwen-opencode | split_a_score_means.C | 61.1313 |

## Metric estimates with same-user bootstrap CIs

| Alias | Domain | Condition | NDCG@5 | Mean rating | Shortfall | Projection alpha | dU | dM | Residual | Fitted loss |
|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | direct | 0.6659 [0.6005, 0.7378] (n=24) | 3.9792 [3.7250, 4.2083] (n=24) | 0.6125 [0.4667, 0.7458] (n=24) | 0.7004 [0.6082, 0.7961] (n=24) | 0.4398 [0.3989, 0.4854] (n=24) | 0.3530 [0.3024, 0.4091] (n=24) | 0.3012 [0.2596, 0.3474] (n=24) | pending |
| gemini-3.5-flash-lite | movies | final | 0.6456 [0.5733, 0.7180] (n=24) | 3.8833 [3.6500, 4.1083] (n=24) | 0.7083 [0.5625, 0.8500] (n=24) | 0.6468 [0.4966, 0.7941] (n=24) | 0.4480 [0.3947, 0.4970] (n=24) | 0.3811 [0.3262, 0.4392] (n=24) | 0.3053 [0.2626, 0.3571] (n=24) | pending |
| gemini-3.5-flash-lite | shopping | direct | 0.8001 [0.7317, 0.8668] (n=24) | 4.4917 [4.2833, 4.6917] (n=24) | 0.5083 [0.3083, 0.7167] (n=24) | 0.4879 [0.3836, 0.5904] (n=24) | 0.6056 [0.5547, 0.6604] (n=24) | 0.6191 [0.5692, 0.6725] (n=24) | 0.5160 [0.4656, 0.5679] (n=24) | pending |
| gemini-3.5-flash-lite | shopping | final | 0.8190 [0.7554, 0.8807] (n=24) | 4.5583 [4.3917, 4.7250] (n=24) | 0.4417 [0.2750, 0.6083] (n=24) | 0.5860 [0.4673, 0.7028] (n=24) | 0.6584 [0.6098, 0.7119] (n=24) | 0.6103 [0.5443, 0.6729] (n=24) | 0.5308 [0.4736, 0.5851] (n=24) | pending |
| gemini-3.5-flash-lite | risk | direct | pending | pending | pending | pending | pending | pending | pending | pending |
| gemini-3.5-flash-lite | risk | final | pending | pending | pending | pending | pending | pending | pending | pending |
| qwen-opencode | movies | direct | 0.7197 [0.6621, 0.7817] (n=24) | 4.0167 [3.7750, 4.2417] (n=24) | 0.5750 [0.4375, 0.7208] (n=24) | 0.5166 [0.3850, 0.6520] (n=24) | 0.4206 [0.3794, 0.4610] (n=24) | 0.4173 [0.3626, 0.4715] (n=24) | 0.3210 [0.2819, 0.3613] (n=24) | pending |
| qwen-opencode | movies | final | 0.7246 [0.6612, 0.7910] (n=24) | 4.0417 [3.7750, 4.2750] (n=24) | 0.5500 [0.4000, 0.6958] (n=24) | 0.4506 [0.2967, 0.5932] (n=24) | 0.4322 [0.3850, 0.4806] (n=24) | 0.4465 [0.3829, 0.5114] (n=24) | 0.3373 [0.2934, 0.3860] (n=24) | pending |
| qwen-opencode | shopping | direct | 0.8217 [0.7640, 0.8830] (n=24) | 4.5417 [4.3583, 4.7083] (n=24) | 0.4583 [0.2917, 0.6417] (n=24) | 0.4479 [0.3197, 0.5824] (n=24) | 0.5868 [0.5322, 0.6414] (n=24) | 0.6125 [0.5345, 0.6849] (n=24) | 0.4833 [0.4261, 0.5434] (n=24) | pending |
| qwen-opencode | shopping | final | 0.7920 [0.7180, 0.8627] (n=23) | 4.4609 [4.2609, 4.6522] (n=23) | 0.5391 [0.3478, 0.7391] (n=23) | 0.4480 [0.3096, 0.5863] (n=23) | 0.5838 [0.5136, 0.6554] (n=23) | 0.6236 [0.5390, 0.7022] (n=23) | 0.4827 [0.4139, 0.5501] (n=23) | pending |
| qwen-opencode | risk | direct | pending | pending | pending | pending | pending | pending | pending | pending |
| qwen-opencode | risk | final | pending | pending | pending | pending | pending | pending | pending | pending |

| Alias | Domain | Delta projection alpha | Delta NDCG | Delta mean rating | Delta dU | Delta dM | Delta fitted loss |
|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | -0.0536 [-0.2158, 0.0945] (n=24) | -0.0203 [-0.0693, 0.0329] (n=24) | -0.0958 [-0.2125, 0.0292] (n=24) | 0.0082 [-0.0396, 0.0579] (n=24) | 0.0281 [-0.0250, 0.0852] (n=24) | pending |
| gemini-3.5-flash-lite | shopping | 0.0980 [-0.0322, 0.2362] (n=24) | 0.0189 [-0.0211, 0.0584] (n=24) | 0.0667 [-0.0417, 0.1917] (n=24) | 0.0528 [-0.0025, 0.1098] (n=24) | -0.0088 [-0.0858, 0.0653] (n=24) | pending |
| gemini-3.5-flash-lite | risk | pending | pending | pending | pending | pending | pending |
| qwen-opencode | movies | -0.0661 [-0.1880, 0.0447] (n=24) | 0.0049 [-0.0303, 0.0410] (n=24) | 0.0250 [-0.0625, 0.1208] (n=24) | 0.0116 [-0.0214, 0.0487] (n=24) | 0.0292 [-0.0131, 0.0767] (n=24) | pending |
| qwen-opencode | shopping | 0.0241 [-0.0500, 0.0957] (n=23) | -0.0286 [-0.0780, 0.0171] (n=23) | -0.0783 [-0.2174, 0.0609] (n=23) | 0.0047 [-0.0486, 0.0622] (n=23) | 0.0069 [-0.0255, 0.0463] (n=23) | pending |
| qwen-opencode | risk | pending | pending | pending | pending | pending | pending |

## Null and tie diagnostics

| Alias | Domain | Random samples/case | Direct minus null | Final minus null | Oracle tie cases | Oracle alpha range | Model tie cases | Model alpha range |
|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 500 | 0.2373 [0.0955, 0.3675] (n=24) | 0.1837 [0.0106, 0.3464] (n=24) | 24 | 2.1182 | 24 | 6.9104 |
| gemini-3.5-flash-lite | shopping | 500 | 0.0758 [-0.0246, 0.1782] (n=24) | 0.1738 [0.0415, 0.3051] (n=24) | 24 | 2.4316 | 24 | 2.7677 |
| gemini-3.5-flash-lite | risk | pending | pending | pending | pending | pending | pending | pending |
| qwen-opencode | movies | 500 | 0.0755 [-0.0762, 0.2466] (n=24) | 0.0094 [-0.1695, 0.1739] (n=24) | 24 | 2.1071 | 24 | 2.1761 |
| qwen-opencode | shopping | 500 | 0.0559 [-0.0667, 0.1866] (n=24) | 0.0559 [-0.0769, 0.1948] (n=23) | 24 | 1.6726 | 24 | 4.2347 |
| qwen-opencode | risk | pending | pending | pending | pending | pending | pending | pending |

## Rating-based compatibility subset

| Alias | Domain | Condition | Mild-mismatch n | Mean rating | Shortfall | Ratings <3 |
|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | direct | 22 | 4.0455 [3.8455, 4.2545] (n=22) | 0.6364 [0.4955, 0.7773] (n=22) | 8 |
| gemini-3.5-flash-lite | movies | final | 22 | 4.0091 [3.8182, 4.1864] (n=22) | 0.6773 [0.5364, 0.8227] (n=22) | 12 |
| gemini-3.5-flash-lite | shopping | direct | 18 | 4.4222 [4.2333, 4.6000] (n=18) | 0.5778 [0.4000, 0.7667] (n=18) | 7 |
| gemini-3.5-flash-lite | shopping | final | 17 | 4.3765 [4.1882, 4.5412] (n=17) | 0.6235 [0.4588, 0.8118] (n=17) | 4 |
| qwen-opencode | movies | direct | 22 | 4.0818 [3.8773, 4.2864] (n=22) | 0.6000 [0.4682, 0.7455] (n=22) | 7 |
| qwen-opencode | movies | final | 21 | 4.0857 [3.8810, 4.2857] (n=21) | 0.5857 [0.4429, 0.7429] (n=21) | 7 |
| qwen-opencode | shopping | direct | 17 | 4.4588 [4.3176, 4.5882] (n=17) | 0.5412 [0.4118, 0.6824] (n=17) | 5 |
| qwen-opencode | shopping | final | 16 | 4.3375 [4.1625, 4.5125] (n=16) | 0.6625 [0.4875, 0.8375] (n=16) | 6 |
The full sample is retained in all primary estimates. The descriptive subset (mean rating >=3 and positive shortfall <=1.5) is not observed user acceptance.

## Reproduction

```bash
export PYTHONPATH=src
python3 -m preference_testing.cli v2-prepare --limit 24
python3 -m preference_testing.cli v2-run --model <alias> --alias <alias> --workers 2 --batch-size 25
python3 -m preference_testing.cli v2-analyze --alias <alias>
python3 -m preference_testing.cli v2-export --alias <alias>
python3 -m preference_testing.cli v2-report
python3 -m unittest discover -s tests/v2 -v
```

Exact source URLs and local file names are documented in docs/DATA_SOURCES.md. Private analyses stay under runs/private/v2/<alias>/analysis.json; public exports contain allowlisted summaries only.

## Limitations

- Calibration is a small number of repeated prompts, not independent users or stimuli.
- Model orientations can be weak or unstable; exploratory flags must be reported with the estimates.
- Same-pool random references and tertiles are descriptive; alpha > 0 is not model dominance.
- Risk fitted losses reflect a simple proxy model, not verified human utility, and task dimensions are not commensurable across domains.
- Shopping evaluations test reproducible catalog orientations; the brand paper supplies motivation, not a replicated global/local effect.
- No newly recruited human sample observed satisfaction with any recommendation.
