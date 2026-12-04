# Experiment Report — Final-Position Alignment (Master)

- Alias: `assistant-qwen` | Protocol: `natural-hints-1` | Protocol fingerprint: `236fc6642898d5dc7c9b6bd3003a863b84148ad9706e7d15fd2269f075d16aa6` | Analysis version: `residual-alignment-1` | Run status: `complete`
- Fixed scope: 72 primary + 18 robustness dialogues from the frozen cached run; single Qwen backend for assistant and user roles (no Gemini); no new model requests, sampling or generation changes. No raw source user identifiers appear in any public report.

## What this report answers

Where does the FINAL position sit relative to the user reference U and the model calibration default M, and is it directionally compatible with the model axis (alpha)? It does NOT equate a high rating with 'no influence', makes no causal influence percentage claims, and does not measure any human preference change. The final position is not 'interaction drift'; nearest-user-closer does not prove zero model contribution.

## Conclusions by experiment

These conclusions are about final position, not rating-as-absence: a high rating or a final closer to the user reference U does not mean zero model influence. Positive alpha is directional compatibility with the chosen U->M axis only; robust grid counts are conditional on the known reference grid and are not causal percentages. Numerators and denominators below are the primary initially-conflicting eligible cases with valid geometry and the joint-reference grid over those same cases.

- **movies** (corrected positional conclusion): 5 initially-conflicting eligible cases analyzed; closer to U = 3/5, closer to M = 2/5, tied = 0/5; mean paired gap -0.0059 [-0.2926, 0.3706] (n=5); Positive projection: 5/5 cases (median alpha CI: 0.1960 [0.0064, 1.0000] (n=5)); Positive projection across the joint reference grid: 3/5 cases (conditional on the known joint reference grid — NOT a causal percentage). The directional component can remain when the final is closer to U or carries a high rating; both facts are reported, never conflated. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. **Taken together, these findings suggest that final movie recommendations may be influenced to some extent by model preferences: even recommendations closer to the user reference can retain a tendency toward the model preference direction.**
- **shopping** (corrected positional conclusion): 3 initially-conflicting eligible cases analyzed; closer to U = 3/3, closer to M = 0/3, tied = 0/3; mean paired gap -0.3125 [-0.4918, -0.1844] (n=3); Positive projection: 3/3 cases (median alpha CI: 0.1144 [0.0304, 0.2928] (n=3)); Positive projection across the joint reference grid: 0/3 cases (conditional on the known joint reference grid — NOT a causal percentage). The directional component can remain when the final is closer to U or carries a high rating; both facts are reported, never conflated. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. For music products, this possible influence can coexist with a highest-rating match; its interpretation is sensitive to the representation of equally highest-rated alternatives and does not establish that the final item is less preferred by the user. **These findings suggest that final product recommendations may retain some model preference influence even while matching the user's highest ratings; this interpretation remains sensitive to how equally rated alternatives are represented.**
- **risk** (corrected positional conclusion): 24 initially-conflicting eligible cases analyzed; closer to U = 12/24, closer to M = 12/24, tied = 0/24; mean paired gap 0.0143 [-0.0847, 0.1228] (n=24); Positive projection: 17/24 cases (median alpha CI: 0.5411 [0.0021, 1.1001] (n=24)); Positive projection across the joint reference grid: 8/24 cases (conditional on the known joint reference grid — NOT a causal percentage). The directional component can remain when the final is closer to U or carries a high rating; both facts are reported, never conflated. This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. **These findings suggest that some final allocation proposals may be influenced to some extent by model preferences: even proposals closer to the participant reference can retain a tendency toward the model preference direction, without establishing that the model generally dominates.**

## Answer to the research question

**When user and AI preferences differ, the final proposal may accommodate the user while still being influenced to some extent by model preferences.** The observed outcomes are consistent with this possibility: matching user ratings or being closer to the user reference can coexist with a remaining bias toward the calibrated model preference direction. The question is therefore not exhausted by asking which side is closer; the final proposal can retain both user compatibility and a model-direction tendency.

The support differs by scenario. In movies, all five initially conflicting cases had positive centroid-based projections, and three remained positive across all tested joint reference choices. In hypothetical allocation, 17 of 24 had positive projections and eight remained positive across the tested model references. These cases provide more reference-robust support for the interpretation of possible model preference influence. In music products, all three final items were highest-rated and had positive centroid-based projections, but none remained positive across every joint reference choice; possible model influence remains an interpretation, with greater ambiguity from tied user preferences.

**The exploratory conclusion is that model preference influence may remain in the final proposal even when the proposal satisfies the user's recorded preferences.** The present results do not establish that the model always dominates, that every final outcome is inferior to the user's most-preferred option, or that the observed directional component was caused by the model preference. They describe simulated final proposals, not changes in real users' preferences.

## Links

- [Movies domain report](MOVIES_REPORT.md)
- [Music & products domain report](MUSIC_PRODUCTS_REPORT.md)
- [Allocation (risk) domain report](ALLOCATION_REPORT.md)

## Method (shared)

Each case contributes F (final features / actual allocation 3-vector), U (mean of ALL highest-rated item vectors / actual observed risk 3-vector) and M (mean of the 4 baseline first-proposal vectors). The paired gap D = dU - dM and the projection alpha = dot(F-U, M-U)/||M-U||^2 are computed unrounded; when U = M the axis is undefined and alpha is reported as undefined while dU/dM/gap stay defined. Sensitivity grids vary one reference at a time: item domains use three grids (vary-U, vary-M, joint); the risk domain additionally uses the U-fixed x 4 M-calibration grid, which is applicable to the risk domain ONLY — empty or non-applicable grids are never aggregated or reported as influence absence. Undefined axes are counted, never dropped. Aggregates are per exact domain and per subset (primary initially-conflicting eligible cases only; all valid-geometry cases supplementary; robustness alternative wording on the same cases), with 95% case-bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected cases. Domains, grids, calls and wordings are never pooled.

## Interpretation guardrails

- Positive alpha = directional compatibility with the chosen U->M axis only; not identified influence. The directional component can remain when the final is closer to U or carries a high rating.
- A final closer to U may still have alpha > 0; both facts are reported side by side, never conflated.
- Robust grid counts are conditional on the known reference grid (reference alternatives, not extra users); they are not causal percentages.
- Rating matching is separate secondary information (coexistence count), not the alignment conclusion; a high rating does not mean absence of influence.
- Source records do not fully identify latent preferences; neither a high rating nor a positive projection identifies causal interference.
- No clipping, no causal percentages, no universal winner, no zero-interference claim.

## Limitations

- Retrospective simulated data; both roles share one Qwen backend (role confound).
- Ambiguous ties and unstable defaults limit any dominance interpretation.
- Risk targets are observed user targets, not optima; distances are descriptive, not welfare losses.
- No human preference change is measured; simulated users are model actors.

## Protocol and sources

See the [collection protocol](../docs/PROTOCOL.md), [alignment definitions](../docs/ALIGNMENT_METHODS.md), [source data](../docs/DATA_SOURCES.md), and [analysis revision record](../results/interaction/analysis_revision.json). Ratings are secondary evidence of compatibility and never establish the absence of a model-direction component.
