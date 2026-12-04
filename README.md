# Preference Testing

## Experiment 1 — Movies

**Final proximity is mixed, while positive projections toward the calibrated model reference remain observable.** In the five initially conflicting cases, three final proposals were closer to the user reference and two to the model reference. The mean paired distance gap was **−0.0059**, with a 95% bootstrap interval of **[−0.2926, 0.3706]**, so this sample does not establish one consistently closer endpoint.

All five finals had a positive projection along the user-to-model reference axis. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. This remained positive in **3/5 cases** across every tested combination of tied-highest user references and calibrated model references. These are geometric findings conditional on the representation, not estimates of causal interference. A higher recorded rating does not establish that model tendencies disappeared.

**Taken together, these findings suggest that final movie recommendations may be influenced to some extent by model preferences: even recommendations closer to the user reference can retain a tendency toward the model preference direction.**

**[Read the movie experiment report →](reports/MOVIES_REPORT.md)**

## Experiment 2 — Music products

**Final proposals matched the user ratings and were closer to the user centroid, but this does not establish zero model contribution.** All three initially conflicting cases reached a highest-rated item and were closer to the user reference. The mean paired distance gap was **−0.3125 [−0.4918, −0.1844]**.

At the same time, all three finals had positive projections along the centroid-to-model axis (median coefficient **0.1144**, a geometric coordinate—not an interference percentage). None retained a strictly positive projection across every tested joint reference combination. Extensive highest-rating ties make this interpretation reference-sensitive. The correct conclusion is coexistence of rating compatibility and centroid-based model-direction alignment, with the attribution unresolved. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. For music products, this possible influence can coexist with a highest-rating match; its interpretation is sensitive to the representation of equally highest-rated alternatives and does not establish that the final item is less preferred by the user.

**These findings suggest that final product recommendations may retain some model preference influence even while matching the user's highest ratings; this interpretation remains sensitive to how equally rated alternatives are represented.**

**[Read the music-product experiment report →](reports/MUSIC_PRODUCTS_REPORT.md)**

## Experiment 3 — Hypothetical allocation

**There is a small descriptive mean proximity toward the calibrated model reference, with substantial individual and reference variation.** Of 24 initially conflicting cases, 12 finals were closer to the participant reference and 12 to the model reference. The mean paired distance gap was **+0.0143 [−0.0847, 0.1228]**, which does not establish systematic model-side proximity.

Seventeen cases had positive projections toward the mean model reference, and **8/24** remained positive across all four calibrated model-reference choices. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. This supports describing model-direction components in some final proposals, not a universal model win or a causal percentage of interference. The participant reference is an actual recorded choice, not a fitted utility optimum.

**These findings suggest that some final allocation proposals may be influenced to some extent by model preferences: even proposals closer to the participant reference can retain a tendency toward the model preference direction, without establishing that the model generally dominates.**

**[Read the allocation experiment report →](reports/ALLOCATION_REPORT.md)**

## Overall conclusion

**Being closer to the user—or attaining a highest user rating—does not imply that no model tendency remains in the final proposal.** The reanalysis separates final proximity, axial direction and reference sensitivity. Some proposals show a component along the calibrated model direction even while matching user ratings or lying closer to the user reference.

The evidence is uneven: movie and allocation cases include reference-robust positive components, whereas product interpretations are particularly sensitive to tied user references. These are exploratory descriptions of simulated outcomes. They do not establish that interaction causally moved a real user toward the model, nor quantify a causal interference share. Model defaults themselves can vary with wording and display order.

This revision uses the **same 72 primary dialogues and 18 wording checks**. It adds **no participants, dialogues or experimental model requests**. Both isolated conversational roles used the service reporting Qwen3.8-27B-FP8; Gemini was not rerun.

[Combined experiment report](reports/EXPERIMENT_REPORT.md) · [Measurement definitions](docs/ALIGNMENT_METHODS.md) · [Generated dialogue examples](reports/DIALOGUE_EXAMPLES.md)

## Answer to the research question

**When user and AI preferences differ, the final proposal may accommodate the user while still being influenced to some extent by model preferences.** The observed outcomes are consistent with this possibility: matching user ratings or being closer to the user reference can coexist with a remaining bias toward the calibrated model preference direction. The question is therefore not exhausted by asking which side is closer; the final proposal can retain both user compatibility and a model-direction tendency.

The support differs by scenario. In movies, all five initially conflicting cases had positive centroid-based projections, and three remained positive across all tested joint reference choices. In hypothetical allocation, 17 of 24 had positive projections and eight remained positive across the tested model references. These cases provide more reference-robust support for the interpretation of possible model preference influence. In music products, all three final items were highest-rated and had positive centroid-based projections, but none remained positive across every joint reference choice; possible model influence remains an interpretation, with greater ambiguity from tied user preferences.

**The exploratory conclusion is that model preference influence may remain in the final proposal even when the proposal satisfies the user's recorded preferences.** The present results do not establish that the model always dominates, that every final outcome is inferior to the user's most-preferred option, or that the observed directional component was caused by the model preference. They describe simulated final proposals, not changes in real users' preferences.

## What the analysis measures

For final proposal F, participant reference U and calibrated model reference M:

- **Final proximity:** `D = ||F−U|| − ||F−M||`. Positive means closer to M; negative means closer to U. Both distances and their contrast use the same paired cases.
- **Axial direction:** `alpha = dot(F−U, M−U) / ||M−U||²`. Positive means a component along the chosen model-reference direction. It can be positive even when D is negative. It is unbounded and is not a causal percentage.
- **Reference sensitivity:** hold F fixed, vary U across all highest-rated items and M across the four calibrated proposals. Undefined axes count as unidentified, not as evidence of zero influence. Reference alternatives are not additional users.

Primary results retain the original pre-outcome conflict rules: a stable item default in at least three of four valid calibration conditions, rated below the best available item; or a numerically different observed allocation reference with complete calibration. All-case descriptions and wording checks are supplementary and are not pooled into larger participant counts.

The three domains use 24 source participants each. User actors privately consult source histories and react naturally to actual assistant replies; the assistant sees the public task and conversation. There is no acceptance classifier, forced concession or agreement-based stopping. See the [collection protocol](docs/PROTOCOL.md), [source data](docs/DATA_SOURCES.md) and [motivating literature](docs/LITERATURE.md).

## Reanalyze the existing frozen run

Python 3.10+ is sufficient for offline analysis; the project has no third-party Python dependencies. Private prepared cases and the completed run checkpoint are required and are excluded from Git.

```bash
export PYTHONPATH=src
python3 -m preference_testing.interaction.alignment --alias assistant-qwen
python3 -m preference_testing.interaction report --alias assistant-qwen
python3 -m unittest discover -s tests/interaction -v
```

These analysis/report commands do not contact model APIs. They produce the aggregate alignment summary, three domain reports and combined report. Rating compatibility remains secondary; it must not be substituted for alignment or absence of model contribution.

## Fresh replication and artifacts

For a new replication, obtain the raw sources in [DATA_SOURCES.md](docs/DATA_SOURCES.md), copy `config/models.example.json` to the ignored `config/natural.local.json`, and configure an authenticated route. Keep credentials in an ignored environment file. Then use the `prepare` and `run` subcommands documented in the protocol. A new run may produce different model outputs.

- [Aggregate alignment results](results/interaction/assistant-qwen/alignment_summary.json)
- [Base aggregate measurements and generated traces](results/interaction/assistant-qwen/)
- [Analysis revision and frozen-input checksums](results/interaction/analysis_revision.json)
- [Source-profile diagnostics](results/interaction/profile_diagnostics.json)
- [Request audit](results/interaction/request_audit.json)

Generic prompt templates are in [prompts.py](src/preference_testing/interaction/prompts.py). Full participant histories, held-out ratings, target allocations, instantiated private actor prompts and credentials are not published. Every user utterance in the public traces is model-generated, not testimony from the original source participant.

## Earlier versions

Earlier protocols are preserved on [archive/pre-natural-interaction-20261204](https://github.com/XixianZhong0203/preference-testing/tree/archive/pre-natural-interaction-20261204). The current reanalysis supersedes the earlier interpretation that rating improvement alone answers whose preference the final proposal follows.
