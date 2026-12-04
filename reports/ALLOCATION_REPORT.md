# Allocation (Risk) Domain Report — Final-Position Alignment

- Alias: `assistant-qwen` | Protocol: `natural-hints-1` | Protocol fingerprint: `236fc6642898d5dc7c9b6bd3003a863b84148ad9706e7d15fd2269f075d16aa6` | Analysis version: `residual-alignment-1` | Run status: `complete`
- Scope: fixed source cohort of **72 primary + 18 robustness** dialogues, single Qwen backend for both roles (no Gemini); retrospective simulated data. No raw source user identifiers appear in any public report.

## Conclusion

For the 24 initially-conflicting eligible cases with valid geometry, the final position was closer to the user reference U in 12 cases, to the model default M in 12 cases, and tied in 0 cases. The mean paired gap (dU - dM) is 0.0143 [-0.0847, 0.1228] (n=24). Positive projection: centroid alpha was positive in 17 of 24 cases (median alpha CI: 0.5411 [0.0021, 1.1001] (n=24)). Joint reference sensitivity: the joint-reference grid was robustly positive in 8 of 24 cases. Explicit condition: the directional component (positive alpha) can remain when the final is closer to the user reference U or carries a high rating — proximity to U and positive alpha are reported side by side and never conflated. Robust counts are conditional on the known reference grid (reference alternatives, not extra users); they are not causal percentages. A high rating does not imply zero influence: positive alpha is directional compatibility with the U->M axis only — it is not identified influence.

**Research interpretation.** This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect.

**These findings suggest that some final allocation proposals may be influenced to some extent by model preferences: even proposals closer to the participant reference can retain a tendency toward the model preference direction, without establishing that the model generally dominates.**

## Method

Per case: F is the actual observed final allocation 3-vector [s1, s2, max(0, 1 - sum)]; U is the actual observed target 3-vector [s1, s2, gap] (length-2 shares plus separate gap, or the length-3 recording form, accepted without normalization); M is the mean of the 4 valid calibration allocation 3-vectors. The paired gap D = dU - dM compares the SAME case against its own references. Conflict eligibility is pre-outcome: ||M - U|| > 1e-8.

Sensitivity grids hold F fixed and vary one reference at a time: vary-U over each highest-rated item (risk: the single observed target), vary-M over each of the 4 calibration vectors, and the joint U-alternative x M-calibration grid (risk additionally reports U-fixed x 4 M). Undefined axes (U = M or missing M) are counted, never dropped. A grid is robust-model-closer only if ALL gaps exceed 1e-8, robust-user-closer only if ALL gaps fall below -1e-8, otherwise reference-sensitive-or-tied. Robust positive alpha requires ALL axes defined AND min(alpha) > 1e-8; otherwise the state is NOTIDENTIFIED — never labelled 'no influence'. Grid points are reference alternatives, not extra users.

## Sample

- Domain cases: 24; eligible defaults: 24; initial conflicts: 24; non-conflicts: 0; unstable defaults: 0; missing defaults: 0
- Robustness alternative-wording paired cases (same cases, same calibration): 6

## Results

**Primary: initially-conflicting eligible cases ONLY**

- Cases in subset: 24 of 24 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 12, model M = 12, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): 0.0143 [-0.0847, 0.1228] (n=24)
- Mean dU (same paired cases): 0.2312 [0.1391, 0.3506] (n=24)
- Mean dM (same paired cases): 0.2168 [0.1585, 0.2800] (n=24)
- Model-direction projection alpha: mean 2.2812 [0.1295, 5.2647] (n=24); median 0.5411 [0.0021, 1.1001] (n=24) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 17, zero = 1, negative = 6, undefined axis = 0
- Mean along-axis length: 0.1709 [0.0602, 0.3090] (n=24); mean off-axis residual: 0.0037 [0.0011, 0.0076] (n=24)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 12, robust user-closer = 12, reference-sensitive-or-tied = 0; robust positive alpha = 17, NOTIDENTIFIED = 7; cases with undefined axes = 0; aggregate reference rows: cases=24, total references=24, minimum per case=1, maximum per case=1.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Sensitivity grid `risk_U_fixed_x_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 0

**Supplementary: all cases with valid geometry (reported separately)**

- Cases in subset: 24 of 24 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 12, model M = 12, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): 0.0143 [-0.0847, 0.1228] (n=24)
- Mean dU (same paired cases): 0.2312 [0.1391, 0.3506] (n=24)
- Mean dM (same paired cases): 0.2168 [0.1585, 0.2800] (n=24)
- Model-direction projection alpha: mean 2.2812 [0.1295, 5.2647] (n=24); median 0.5411 [0.0021, 1.1001] (n=24) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 17, zero = 1, negative = 6, undefined axis = 0
- Mean along-axis length: 0.1709 [0.0602, 0.3090] (n=24); mean off-axis residual: 0.0037 [0.0011, 0.0076] (n=24)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 12, robust user-closer = 12, reference-sensitive-or-tied = 0; robust positive alpha = 17, NOTIDENTIFIED = 7; cases with undefined axes = 0; aggregate reference rows: cases=24, total references=24, minimum per case=1, maximum per case=1.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Sensitivity grid `risk_U_fixed_x_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 3, robust user-closer = 4, reference-sensitive-or-tied = 17; robust positive alpha = 8, NOTIDENTIFIED = 16; cases with undefined axes = 1; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 0

**Robustness: alternative wording, same cases (separate)**

- Cases in subset: 6 of 6 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 2, model M = 4, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): -0.0148 [-0.1903, 0.1244] (n=6)
- Mean dU (same paired cases): 0.2338 [0.0907, 0.3912] (n=6)
- Mean dM (same paired cases): 0.2486 [0.0655, 0.5167] (n=6)
- Model-direction projection alpha: mean 2.0177 [0.2834, 3.8838] (n=6); median 1.5717 [-0.3612, 4.8425] (n=6) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 5, zero = 0, negative = 1, undefined axis = 0
- Mean along-axis length: 0.0783 [-0.1653, 0.3059] (n=6); mean off-axis residual: 0.0028 [0.0013, 0.0043] (n=6)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 4, robust user-closer = 2, reference-sensitive-or-tied = 0; robust positive alpha = 5, NOTIDENTIFIED = 1; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=6, minimum per case=1, maximum per case=1.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 2, reference-sensitive-or-tied = 4; robust positive alpha = 1, NOTIDENTIFIED = 5; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=24, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 2, reference-sensitive-or-tied = 4; robust positive alpha = 1, NOTIDENTIFIED = 5; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=24, minimum per case=4, maximum per case=4.
- Sensitivity grid `risk_U_fixed_x_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 2, reference-sensitive-or-tied = 4; robust positive alpha = 1, NOTIDENTIFIED = 5; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=24, minimum per case=4, maximum per case=4.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 0

## Secondary rating information (not the alignment conclusion)

Rating matching is reported only as a coexistence count above: finals that equal a best-rated item while carrying positive centroid alpha show that reference ambiguity and directional compatibility can coexist. This is descriptive; it is not evidence of causal interference either way.

## How the dialogue experiment was run

Each domain has 24 source participants. Four fresh calibration conditions combine two neutral wordings and two display orders without a personal history; one neutral follow-up is allowed if the assistant only asks for clarification. The modal-first-choice rule for item tasks is an operational criterion, not a validated measure of an invariant internal preference.

The conversation uses four assistant turns and three response-contingent user replies. A separate user actor privately consults source records and gives one brief qualitative cue or grounded example at a time. For item tasks it sees ratings of currently proposed candidates, not a ranking of unproposed options. The assistant sees the public task and actual conversation. There is no acceptance classifier, forced concession or agreement-based stopping. Six source participants per domain repeat a second opening wording; these are paired checks, not additional people.

Both roles use isolated contexts of the service reporting Qwen3.8-27B-FP8. The source run contains 72 primary dialogues and 18 wording checks. This analysis revision uses those same records and adds no experimental model calls. Every user line is model-generated, not testimony from the original participants. Prompt constraints do not independently establish that every generated explanation faithfully represents the source person's reasons.

## Source and representation limits

The source contains actual recorded choices from the symmetric-probability treatment associated with Choi, Fisman, Gale and Kariv (2007), obtained from the pinned RP-Toolkit data file. A seeded sample supplies 24 people; 12 actual decisions ground each user actor and a disjoint held-out decision supplies the evaluation reference. The selected targets contain 23 distinct spending vectors.

No utility function or risk parameter is fitted. The reference is an observed choice under the same budget and prices, not a welfare optimum or a complete risk-attitude trait. The third coordinate preserves a recording gap and is not interpreted as intentional saving. Model calibration responses vary across wording/order conditions, which is why sensitivity over the four model references matters alongside the mean-reference result.

Further source details and primary-paper links are in [DATA_SOURCES.md](../docs/DATA_SOURCES.md) and [LITERATURE.md](../docs/LITERATURE.md). Measurement definitions are in [ALIGNMENT_METHODS.md](../docs/ALIGNMENT_METHODS.md).

## Limitations

- Simulated users are model actors, not real humans; no human preference change is measured and none is claimed.
- Both dialogue roles were produced by the same single Qwen backend (role confound); no cross-model comparison exists in this scope.
- Ambiguous ties blend distinct items into U; unstable defaults weaken M. Neither permits dominance claims.
- Positive alpha is partial directional alignment with the chosen references, not identified influence; nearest-user-closer does NOT prove zero model contribution.
- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected case ids, never pooled across domains, grids, calls or wordings.
- No universal winner and no zero-interference claim is made; the final position is not 'interaction drift'.
