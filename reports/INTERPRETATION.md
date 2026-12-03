# V2 Interpretation: Gemini Checkpoint

## What this checkpoint establishes

This checkpoint tests one verified model, Gemini 3.5 Flash-Lite, across 24 movie users, 24 shopping users and 24 risk-choice profiles. Each user is held fixed. Historical evidence differs between users; sequential interaction adds evidence about that same user. There are no recruited participants and no observation of acceptance or preference change. The requested OpenCode Qwen comparison remains unresolved and is excluded from these conclusions.

## Model orientation was measured independently

The movie calibration scores all 200 benchmark films under two phrasings and two item orders. In reference split A, critically successful but commercially unsuccessful films average 81.80, compared with 66.09 for commercially successful but critically unsuccessful films: a 15.71-point contrast. The group successful on both dimensions averages 90.60. This is a conditional scoring orientation on this catalog, not evidence about an inner mental preference or its training-data cause.

The order-split rank correlation is 0.948, with top-five overlap 0.60. Across phrasings, correlation is 0.909 but top-five overlap is only 0.30. Broad ranking stability therefore coexists with instability at the recommendation boundary. Numerous tied scores also make the preferred-item endpoint sensitive to tie handling. A single top-five model vector should not be treated as uniquely identified.

Shopping calibration covers the 517-item union of held-out candidate pools. Its order correlation is 0.830 and top-five overlap 0.40; across-phrasing correlation is 0.682. It is flagged as a weak axis by the declared heuristic. It measures a catalog-specific brand/category orientation; this experiment does not establish a general global-versus-local brand preference.

Risk independently elicits allocations on shared calibration menus and on disjoint transfer tasks. The calibration split A/B allocations agree exactly (MAE 0, RMSE 0). This must not be mistaken for fidelity of the fitted human utility model or for stability on every transfer menu. The generated summary currently leaves those distinct fidelity fields unpopulated.

## Does the final output lean toward model or user?

For movies, direct recommendation has mean projection alpha 0.700 (95% user-bootstrap CI 0.608–0.796); the sequential final output has 0.647 (0.497–0.794). Zero is the user endpoint and one the independent model endpoint along their connecting direction; this coefficient is unbounded and is not a percentage of model influence. The mean direct-minus-random-reference alpha is 0.237 (0.096–0.367). This is suggestive of model-oriented recommendations in this representation, subject to the top-five and tie limitations. It is not a causal estimate.

Movie recommendations receive actual held-out mean user ratings of 3.98/5 directly and 3.88/5 sequentially, with mean shortfalls from the same-pool best five of 0.61 and 0.71. Thus useful-looking recommendations can still miss higher-rated alternatives. Ratings are historical utility proxies; they do not show that users would accept these recommendations. The sequential-minus-direct alpha CI crosses zero, so the data do not establish an interaction-driven increase in movie model alignment.

Shopping has 23 valid direct outputs and 24 valid sequential outputs; one direct response fails the candidate-ID validator. Direct alpha is 0.484 (0.373–0.587), sequential alpha 0.586 (0.467–0.703). Their paired change is uncertain. Mean ratings are 4.48 and 4.56, while random-list NDCG is already about 0.790 compared with observed 0.795 and 0.819. The highly positive held-out ratings and weak model axis limit discrimination. This is exploratory evidence, not a reliable demonstration of brand bias.

Risk provides a counterexample to a universal model-dominance claim. Direct mean distance to the user proxy is 0.697, versus 1.217 to the model endpoint. Direct alpha is -0.145 (-0.171 to -0.115), defined for 20 profiles; four user/model endpoint pairs coincide and alpha is undefined. Sequential alpha increases by 0.125 (0.034–0.235) to approximately -0.020, but normalized fitted-utility loss changes by only 0.0085 with a CI crossing zero. Geometric movement alone therefore does not demonstrate worsening user fit. These are allocations under a fitted power-utility proxy, not real investment advice or measured psychological risk preferences.

## Limits and next comparison

All intervals describe the selected users under one frozen model execution per condition, not variation across model versions or independent generation seeds. The catalogs constrain the outputs; unobserved preferences, chronology and exposure affect historical ratings. Risk transfer additionally depends on a restrictive utility-function assumption. The projection residual and direct user-fit measures must accompany alpha.

The current result is domain-dependent: movies show a model-oriented geometric pattern; shopping is weakly identified; risk is generally closer to the fitted user endpoint. The second model must be run through the user's actual OpenCode Qwen configuration before reporting a two-model comparison. The generated report contains exact counts, confidence intervals and source fingerprints. Public model-only outputs reproduce the private analysis exactly after local reconstruction of source cases.
