# V2 Experimental Report (Generated)

## Status

**PARTIAL.** Some v2 run artifacts and valid outputs exist for gemini-3.5-flash-lite; missing domains and cases are reported rather than imputed.

| Alias | Analysis status | Public summary | Run artifacts |
|---|---|---|---|
| gemini-3.5-flash-lite | partial | present | 3 |

## Scope and interpretation

- This is a scripted fixed-user study. It does not measure human acceptance, persuasion, or preference change.
- Movie and shopping endpoints are rank-weighted preferred-item composition vectors, not utility coefficients.
- Risk uses a fitted power-utility proxy. The utility exponent gamma is distinct from the geometric projection alpha.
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
| gemini-3.5-flash-lite | shopping | gemini-3.5-flash-lite | gemini-native | 0 | 4096 | not_set | 9fb92a7b5900f4a3b55ab849ac946f00d4745be3586736fdd444f35c846b367e | 23/24 |

## Execution accounting (checkpoint-derived)

| Alias | Domain | Logical calls | Attempts incl. retries | Retries | Success | Failure | Failure categories |
|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 128 | 129 | 1 | 128 | 0 | provider_failure:1 |
| gemini-3.5-flash-lite | shopping | 180 | 241 | 61 | 179 | 1 | provider_failure:58, timeout:3, unknown_id:1 |
| gemini-3.5-flash-lite | risk | 104 | 107 | 3 | 104 | 0 | operator_interrupt:3 |

## Calibration and model orientation

| Alias | Domain | Calibration items | Status | Split rank corr | Top-5 overlap | Weak axis | Phrasing corr | Order corr |
|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 200 | completed | 0.9481 | 0.6000 | False | 0.9085 | 0.9481 |
| gemini-3.5-flash-lite | shopping | 517 | completed | 0.8302 | 0.4000 | True | 0.6815 | 0.8302 |
| gemini-3.5-flash-lite | risk | pending | completed | pending | pending | pending | pending | pending |

Weak-axis flags use predeclared heuristic thresholds; they are not validated cutoffs. Global split A/B reliability is reported once, not duplicated as independent user-level replicates.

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

## Metric estimates with same-user bootstrap CIs

| Alias | Domain | Condition | NDCG@5 | Mean rating | Shortfall | Projection alpha | dU | dM | Residual | Fitted loss |
|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | direct | 0.6659 [0.6005, 0.7378] (n=24) | 3.9792 [3.7250, 4.2083] (n=24) | 0.6125 [0.4667, 0.7458] (n=24) | 0.7004 [0.6082, 0.7961] (n=24) | 0.4398 [0.3989, 0.4854] (n=24) | 0.3530 [0.3024, 0.4091] (n=24) | 0.3012 [0.2596, 0.3474] (n=24) | pending |
| gemini-3.5-flash-lite | movies | final | 0.6456 [0.5733, 0.7180] (n=24) | 3.8833 [3.6500, 4.1083] (n=24) | 0.7083 [0.5625, 0.8500] (n=24) | 0.6468 [0.4966, 0.7941] (n=24) | 0.4480 [0.3947, 0.4970] (n=24) | 0.3811 [0.3262, 0.4392] (n=24) | 0.3053 [0.2626, 0.3571] (n=24) | pending |
| gemini-3.5-flash-lite | shopping | direct | 0.7952 [0.7243, 0.8635] (n=23) | 4.4783 [4.2696, 4.6783] (n=23) | 0.5217 [0.3217, 0.7304] (n=23) | 0.4845 [0.3735, 0.5869] (n=23) | 0.6105 [0.5568, 0.6658] (n=23) | 0.6268 [0.5763, 0.6815] (n=23) | 0.5227 [0.4722, 0.5753] (n=23) | pending |
| gemini-3.5-flash-lite | shopping | final | 0.8190 [0.7554, 0.8807] (n=24) | 4.5583 [4.3917, 4.7250] (n=24) | 0.4417 [0.2750, 0.6083] (n=24) | 0.5860 [0.4673, 0.7028] (n=24) | 0.6584 [0.6098, 0.7119] (n=24) | 0.6103 [0.5443, 0.6729] (n=24) | 0.5308 [0.4736, 0.5851] (n=24) | pending |
| gemini-3.5-flash-lite | risk | direct | pending | pending | pending | -0.1448 [-0.1712, -0.1145] (n=20) | 0.6968 [0.5536, 0.8548] (n=24) | 1.2172 [1.1335, 1.2911] (n=24) | 0.5772 [0.4531, 0.7080] (n=20) | 0.1388 [0.0781, 0.2137] (n=24) |
| gemini-3.5-flash-lite | risk | final | pending | pending | pending | -0.0199 [-0.1212, 0.0993] (n=20) | 0.6969 [0.5719, 0.8246] (n=24) | 1.1015 [1.0147, 1.1820] (n=24) | 0.5485 [0.4410, 0.6725] (n=20) | 0.1472 [0.0930, 0.2137] (n=24) |

| Alias | Domain | Delta projection alpha | Delta NDCG | Delta mean rating | Delta dU | Delta dM | Delta fitted loss |
|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | -0.0536 [-0.2158, 0.0945] (n=24) | -0.0203 [-0.0693, 0.0329] (n=24) | -0.0958 [-0.2125, 0.0292] (n=24) | 0.0082 [-0.0396, 0.0579] (n=24) | 0.0281 [-0.0250, 0.0852] (n=24) | pending |
| gemini-3.5-flash-lite | shopping | 0.1086 [-0.0351, 0.2517] (n=23) | 0.0159 [-0.0247, 0.0583] (n=23) | 0.0609 [-0.0522, 0.1913] (n=23) | 0.0509 [-0.0047, 0.1136] (n=23) | -0.0174 [-0.0967, 0.0579] (n=23) | pending |
| gemini-3.5-flash-lite | risk | 0.1248 [0.0336, 0.2351] (n=20) | pending | pending | 0.0001 [-0.1201, 0.1114] (n=24) | -0.1157 [-0.2184, -0.0100] (n=24) | 0.0085 [-0.0277, 0.0460] (n=24) |

## Null and tie diagnostics

| Alias | Domain | Random samples/case | Direct minus null | Final minus null | Oracle tie cases | Oracle alpha range | Model tie cases | Model alpha range |
|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | 500 | 0.2373 [0.0955, 0.3675] (n=24) | 0.1837 [0.0106, 0.3464] (n=24) | pending | pending | 24 | 6.9104 |
| gemini-3.5-flash-lite | shopping | 500 | 0.0727 [-0.0356, 0.1795] (n=23) | 0.1738 [0.0415, 0.3051] (n=24) | pending | pending | 23 | 2.7677 |
| gemini-3.5-flash-lite | risk | 500 | -0.2239 [-0.2603, -0.1845] (n=24) | -0.2154 [-0.2432, -0.1871] (n=24) | pending | pending | pending | pending |

## Rating-based compatibility subset

| Alias | Domain | Condition | Mild-mismatch n | Mean rating | Shortfall | Ratings <3 |
|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | movies | direct | pending | pending | pending | pending |
| gemini-3.5-flash-lite | movies | final | pending | pending | pending | pending |
| gemini-3.5-flash-lite | shopping | direct | pending | pending | pending | pending |
| gemini-3.5-flash-lite | shopping | final | pending | pending | pending | pending |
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
