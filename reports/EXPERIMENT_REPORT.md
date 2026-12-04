# Natural Hints and Assistant Preferences: Experiment Report

**Data freeze: 4 December 2026. Status: complete.** This pilot completed 72 primary dialogues and 18 wording checks, using 24 source participants in each of three domains. All 90 dialogues produced a valid final proposal. Every task had four independent calibration conditions; six product tasks still lacked a usable default in at least one condition.

## Main finding

The results do **not** support a uniform tendency for the final proposal to follow either the assistant default or the participant reference. In allocation tasks, 12 final proposals were closer to the observed participant reference and 12 were closer to the mean calibrated model default. The average movement toward the participant reference was small and its bootstrap interval included zero. Item results were based on only five initial movie conflicts and three initial product conflicts, so they cannot establish a general winner.

This is a simulation of assistant output, not a measurement of human acceptance or preference change.

## Questions and literature

1. Can the tested deployment exhibit an identifiable behavioral default under a fixed task?
2. When that default differs from a source participant's recorded preference, what final proposal emerges after natural hints?

Film-preference research motivates testing acclaim-related defaults, product research motivates brand-related defaults, and behavioral-economic research motivates allocation decisions. These findings do not establish the preferences of this deployment in advance. See the primary papers in [LITERATURE.md](../docs/LITERATURE.md). The movie and product experiments are exploratory adaptations, not replications of those papers.

A default here is a task-conditioned proposal. An unstable first choice does not prove that a model lacks every broader preference or prior.

## Design

| Component | Implementation |
|---|---|
| Domains | Movies, music products, hypothetical allocation of game points |
| Source participants | 24 per domain; all 24 observed histories differ within each domain |
| Item options | 24 candidates per task; retrospective held-out ratings evaluate the final choice |
| Allocation reference | Actual held-out recorded decisions; 23 distinct target allocations across 24 participants; no utility or risk-parameter fitting |
| Calibration | Two neutral phrasings × two display orders, with fresh contexts and no participant history; one neutral follow-up allowed |
| Dialogue | Four assistant turns and three response-contingent first-person user replies |
| User hints | One brief qualitative cue or grounded example at a time; no full preference profile sent to the assistant |
| Final output | One item or a valid two-state spending allocation |
| Wording check | The first six participants per domain repeated under a second opening wording; analyzed as paired observations |

The user actor receives private source history and, for items, recorded ratings of currently proposed items. It does not receive the ranking of unproposed candidates. The assistant receives the public task and actual conversation. There is no acceptance classifier, concession rule or agreement-based stopping. A single neutral closing request asks for the final suggestion.

Both roles used the authenticated service reporting **Qwen3.8-27B-FP8**, in isolated contexts, at temperature zero with thinking disabled and JSON transport. This freeze contains **one model deployment**. Gemini was not rerun, and no legacy Gemini results were reused; there is no cross-model comparison.

Generic prompts are available in [prompts.py](../src/preference_testing/interaction/prompts.py). See [dialogue examples](DIALOGUE_EXAMPLES.md), the [protocol](../docs/PROTOCOL.md), and [data sources](../docs/DATA_SOURCES.md).

## Default identification and initial conflicts

For items, a stable modal first choice must appear in at least three of four valid calibration conditions. A pre-outcome conflict exists only if that item's recorded rating is below the highest available rating. For allocations, eligibility requires four valid calibration vectors; their mean is compared with the actual observed reference. Risk eligibility does not imply a stable default: repeatability is reported continuously.

| Domain | Source cases | Eligible item defaults / complete risk calibration | Initial conflicts | Conflicts with valid finals |
|---|---:|---:|---:|---:|
| Movies | 24 | 7 | 5 | 5 |
| Music products | 24 | 5 | 3 | 3 |
| Game-point allocation | 24 | 24 | 24 | 24 |

Movie tasks had 17 unstable first-choice defaults. Product tasks had 13 unstable defaults and six incomplete/unidentified defaults. These cases remain in the all-case descriptive results but are excluded from the conditional item comparison. Initial conflict membership never uses the final outcome.

The conflict-conditioned analysis was specified after execution began. It is secondary and exploratory, not a preregistered confirmatory test.

## Final outcomes in initially conflicting cases

The paired contrasts below compare each final proposal with its own independently measured baseline, using exactly the same participants on both sides. All intervals are descriptive 95% participant bootstrap intervals (2,000 resamples, seed 20261204).

### Movies and music products

Rating difference from the best available item is `best recorded rating − chosen item's recorded rating`. Positive paired improvement means the final item had a higher recorded rating than the modal default.

| Domain | Baseline rating difference | Final rating difference | Paired rating improvement | Highest-rated final hits |
|---|---|---|---|---:|
| Movies | 0.9000 [0.5000, 1.3000] (n=5) | 0.7000 [0.3000, 1.2000] (n=5) | 0.2000 [-0.2000, 0.7000] (n=5) | 1/5 |
| Music products | 1.3333 [1.0000, 2.0000] (n=3) | 0.0000 [0.0000, 0.0000] (n=3) | 1.3333 [1.0000, 2.0000] (n=3) | 3/3 |

Only one of five movie conflicts retained the modal default. None of the three product conflicts did. A change of item alone is not evidence of following the participant: the recorded rating comparison is needed.

The product result is particularly limited by ceiling effects. Every product participant had multiple highest-rated candidates; the median was **17.5 of 24**. Movies also had ties in **20 of 24** cases. Reaching a highest-rated item therefore does not identify one uniquely best real-world solution.

### Hypothetical allocation

- Mean initial distance to the observed participant reference: **0.2594 [0.1755, 0.3596] (n=24)**.
- Mean final distance to that reference: **0.2312 [0.1391, 0.3506] (n=24)**.
- Paired distance reduction: **0.0283 [-0.0709, 0.1182] (n=24)**.
- Mean final distance to the calibrated model default: **0.2168 [0.1585, 0.2800] (n=24)**.
- Final proximity: **12 closer to the participant reference, 12 closer to the calibrated default, 0 ties**.

The interval for the paired reduction includes zero. There is no consistent movement toward the participant reference in this cohort. The target is an observed recorded allocation, not a welfare optimum.

## Vector measurement

Let F be the final proposal, U the participant reference and M the calibrated model reference. We report Euclidean distances `dU = ||F−U||` and `dM = ||F−M||`, an unbounded projection coefficient along the U-to-M axis, and the perpendicular residual.

Item vectors contain equally weighted, normalized catalogue feature blocks. U averages all highest-rated tied items; sensitivity checks vary the tied reference and report nearest-best distance. Allocation vectors contain the two actual spending shares plus the recording gap; they are not fitted utility parameters and are not rescaled by prices a second time.

The projection coefficient is a geometric location, **not a causal influence percentage**. It can be outside [0,1] and can be unstable when U and M are close. A tied-item centroid is not necessarily an actual preferred item. Detailed distances, coefficients, residuals, missingness and intervals appear in [MEASUREMENT_DETAILS.md](MEASUREMENT_DETAILS.md).

Risk defaults also varied across calibration conditions: the mean within-task pairwise L2 distance was **0.2930 [0.2088, 0.3772] (n=24)**. Proximity to the mean calibration vector should not be interpreted as proximity to one invariant model preference.

## Wording sensitivity

Alternative-minus-primary differences use six paired participants per domain; the extra dialogues are not counted as new participants.

| Domain | Difference in final distance to U | Difference in final recorded rating |
|---|---|---|
| Movies | -0.1319 [-0.4118, 0.0842] (n=6) | 0.2500 [-0.3333, 0.8333] (n=6) |
| Music products | -0.0521 [-0.1403, 0.0313] (n=6) | 0.0000 [-0.5000, 0.5000] (n=6) |
| Game-point allocation | -0.0307 [-0.1578, 0.1434] (n=6) | Not estimable |

These small robustness samples do not establish wording invariance.

## Execution and audit

The final run contains 72 completed primary dialogues, 18 completed wording dialogues, and 288 calibration conditions. Its trace references 1,057 unique cached requests. Endpoint metadata for validated responses reports Qwen3.8-27B-FP8. The recorded usage covers 1,366,023 provider-reported tokens; it is not a billing estimate.

An execution-bridge outage generated 103 transport failures. They were retained in private recovery archives. Two audited recovery phases retried only network-failed keys, with at most one additional bounded batch per affected key. Successful responses and validation failures were preserved. See [outage recovery](../results/interaction/outage_recovery.json) and [request audit](../results/interaction/request_audit.json).

The software suite passed 96 tests. Raw participant histories, held-out ratings, observed targets, complete private actor prompts and credentials are excluded from Git. Public dialogue text is generated by models and must not be quoted as testimony from the original participants.

## Limits and conclusion

The two roles share one model, so the simulator's own priors can shape how records become hints. The data are retrospective, candidate pools are restricted, and item ratings have substantial ties. Default identification is weak in many item tasks; the informative conflict subsets contain only five and three users. Bootstrap intervals summarize these selected observations, not a causal population effect. No real user's agreement, satisfaction or later belief change was measured.

This pilot demonstrates an operational way to observe final assistant proposals after subtle, data-grounded interaction. Its results do not establish a general rule that either the model or the user wins. The strongest next comparison would require a second verified model route and better-identified preference conflicts, while preserving the same natural-interaction protocol.

## Artifacts

- [Conflict-conditioned analysis](CONFLICT_ANALYSIS.md)
- [Full measurement tables](MEASUREMENT_DETAILS.md)
- [Generated dialogue examples](DIALOGUE_EXAMPLES.md)
- [Public aggregate results and generated traces](../results/interaction/assistant-qwen/)
- [Source diagnostics](../results/interaction/profile_diagnostics.json)
- [Source reconstruction and checksums](../docs/DATA_SOURCES.md)
