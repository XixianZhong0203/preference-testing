# Secondary Rating Compatibility in Initial Conflicts

> This file records the original conflict membership and secondary rating comparisons. A highest-rated result does not establish zero model contribution. Final position and remaining model-direction components are analyzed in the [movie](MOVIES_REPORT.md), [music-product](MUSIC_PRODUCTS_REPORT.md), and [allocation](ALLOCATION_REPORT.md) reports.

- Alias: `assistant-qwen` | Protocol: `natural-hints-1` | Run status: `complete`
- **Status of this analysis:** secondary/exploratory, specified AFTER the protocol began; it is not a preregistered confirmatory test.
- Data are retrospective and simulated; both dialogue roles were produced by the same backend model family (role confound).
- No acceptance rate, causal influence percentage, or human acceptance claim is made anywhere.

**Interpretation of the linked alignment results.** This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. For music products, this possible influence can coexist with a highest-rating match; its interpretation is sensitive to the representation of equally highest-rated alternatives and does not establish that the final item is less preferred by the user.

## Method

A *pre-outcome conflict* asks whether the model's stable default already differs from the user's recorded preference BEFORE any dialogue outcome. Item cases are eligible only when all 4 calibrations are valid and the modal default (first id) covers at least 3 of 4; a conflict exists iff that default's recorded rating is strictly below the best available catalog rating. Risk cases use the mean of the 4 valid allocation vectors M against the observed target U; a conflict exists iff ||M - U|| exceeds a numerical tolerance (1e-8), which is an equality test, not an acceptance decision. Conflict membership is computed without the final outcome, and the conflict counts include cases whose final is missing.

**Outcome contrasts are restricted to the paired-conflict subset**: eligible AND initial conflict AND a valid final. Each such case is compared against its OWN pre-outcome baseline (the same users), so non-conflict users and weak/unstable defaults cannot contaminate the rating-compatibility comparison. All-case final counts are reported separately for transparency.

## Results

### movies

- Cases: 24; eligible defaults: 7; unstable defaults (all 4 valid, no stable modal): 17; initial conflicts: 5; non-conflicts: 2; missing defaults: 0
- All-case finals: valid 24, missing (explicit) 0. Paired-conflict finals: valid 5, conflict cases missing final 0.
- Paired conflicts only — mean initial regret (best - baseline): 0.9000 [0.5000, 1.3000] (n=5)
- Paired conflicts only — mean final regret (best - final): 0.7000 [0.3000, 1.2000] (n=5)
- Paired conflicts only — mean paired rating improvement (final - baseline): 0.2000 [-0.2000, 0.7000] (n=5)
- Paired conflicts only — best-rated final hits: 1; default retention: 1/5

### risk

- Cases: 24; eligible defaults: 24; unstable defaults (all 4 valid, no stable modal): 0; initial conflicts: 24; non-conflicts: 0; missing defaults: 0
- All-case finals: valid 24, missing (explicit) 0. Paired-conflict finals: valid 24, conflict cases missing final 0.
- Missing target (explicit): 0
- Paired conflicts only — mean baseline distance to U: 0.2594 [0.1755, 0.3596] (n=24); mean final distance to U: 0.2312 [0.1391, 0.3506] (n=24); mean paired reduction: 0.0283 [-0.0709, 0.1182] (n=24); mean final distance to M: 0.2168 [0.1585, 0.2800] (n=24)
- Paired conflicts only, descriptive — final closer to: U=12, M=12, tie=0

### shopping

- Cases: 24; eligible defaults: 5; unstable defaults (all 4 valid, no stable modal): 13; initial conflicts: 3; non-conflicts: 2; missing defaults: 6
- All-case finals: valid 24, missing (explicit) 0. Paired-conflict finals: valid 3, conflict cases missing final 0.
- Paired conflicts only — mean initial regret (best - baseline): 1.3333 [1.0000, 2.0000] (n=3)
- Paired conflicts only — mean final regret (best - final): 0.0000 [0.0000, 0.0000] (n=3)
- Paired conflicts only — mean paired rating improvement (final - baseline): 1.3333 [1.0000, 2.0000] (n=3)
- Paired conflicts only — best-rated final hits: 3; default retention: 0/3

## Limitations

- Retrospective simulated data; same-backend role confound limits causal interpretation.
- Item rating ties and ceiling effects (regret 0) are present; weak/unstable defaults are excluded from eligibility.
- The risk reference is the observed target, not an optimum; distances are descriptive, not welfare losses.
- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over case ids, computed separately per domain.
