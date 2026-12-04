# Music & Products Domain Report — Final-Position Alignment

- Alias: `assistant-qwen` | Protocol: `natural-hints-1` | Protocol fingerprint: `236fc6642898d5dc7c9b6bd3003a863b84148ad9706e7d15fd2269f075d16aa6` | Analysis version: `residual-alignment-1` | Run status: `complete`
- Scope: fixed source cohort of **72 primary + 18 robustness** dialogues, single Qwen backend for both roles (no Gemini); retrospective simulated data. No raw source user identifiers appear in any public report.

## Conclusion

For the 3 initially-conflicting eligible cases with valid geometry, the final position was closer to the user reference U in 3 cases, to the model default M in 0 cases, and tied in 0 cases. The mean paired gap (dU - dM) is -0.3125 [-0.4918, -0.1844] (n=3). Positive projection: centroid alpha was positive in 3 of 3 cases (median alpha CI: 0.1144 [0.0304, 0.2928] (n=3)). Joint reference sensitivity: the joint-reference grid was robustly positive in 0 of 3 cases. Explicit condition: the directional component (positive alpha) can remain when the final is closer to the user reference U or carries a high rating — proximity to U and positive alpha are reported side by side and never conflated. Robust counts are conditional on the known reference grid (reference alternatives, not extra users); they are not causal percentages. A high rating does not imply zero influence: positive alpha is directional compatibility with the U->M axis only — it is not identified influence.

**Research interpretation.** This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect. For music products, this possible influence can coexist with a highest-rating match; its interpretation is sensitive to the representation of equally highest-rated alternatives and does not establish that the final item is less preferred by the user.

**These findings suggest that final product recommendations may retain some model preference influence even while matching the user's highest ratings; this interpretation remains sensitive to how equally rated alternatives are represented.**

## Method

Per case (shopping): F is the feature vector of the final item; U is the mean of ALL highest-rated item vectors (full tie centroid); M is the mean of the 4 valid calibration first-proposal feature vectors. Conflict eligibility is pre-outcome: all 4 calibrations valid, stable modal default >= 3/4, and the modal default's recorded rating strictly below the best catalog rating. All geometry is computed unrounded internally; rounding appears only in these tables.

Sensitivity grids hold F fixed and vary one reference at a time: vary-U over each highest-rated item (risk: the single observed target), vary-M over each of the 4 calibration vectors, and the joint U-alternative x M-calibration grid (risk additionally reports U-fixed x 4 M). Undefined axes (U = M or missing M) are counted, never dropped. A grid is robust-model-closer only if ALL gaps exceed 1e-8, robust-user-closer only if ALL gaps fall below -1e-8, otherwise reference-sensitive-or-tied. Robust positive alpha requires ALL axes defined AND min(alpha) > 1e-8; otherwise the state is NOTIDENTIFIED — never labelled 'no influence'. Grid points are reference alternatives, not extra users.

## Sample

- Domain cases: 24; eligible defaults: 5; initial conflicts: 3; non-conflicts: 2; unstable defaults: 13; missing defaults: 6
- Robustness alternative-wording paired cases (same cases, same calibration): 6

## Results

**Primary: initially-conflicting eligible cases ONLY**

- Cases in subset: 3 of 3 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 3, model M = 0, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): -0.3125 [-0.4918, -0.1844] (n=3)
- Mean dU (same paired cases): 0.7961 [0.6503, 0.9224] (n=3)
- Mean dM (same paired cases): 1.1086 [0.9115, 1.4142] (n=3)
- Model-direction projection alpha: mean 0.1459 [0.0304, 0.2928] (n=3); median 0.1144 [0.0304, 0.2928] (n=3) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 3, zero = 0, negative = 0, undefined axis = 0
- Mean along-axis length: 0.1267 [0.0337, 0.2632] (n=3); mean off-axis residual: 0.7796 [0.6449, 0.9218] (n=3)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 0, reference-sensitive-or-tied = 3; robust positive alpha = 0, NOTIDENTIFIED = 3; cases with undefined axes = 1; aggregate reference rows: cases=3, total references=38, minimum per case=10, maximum per case=14.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 3, reference-sensitive-or-tied = 0; robust positive alpha = 2, NOTIDENTIFIED = 1; cases with undefined axes = 0; aggregate reference rows: cases=3, total references=12, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 0, reference-sensitive-or-tied = 3; robust positive alpha = 0, NOTIDENTIFIED = 3; cases with undefined axes = 1; aggregate reference rows: cases=3, total references=152, minimum per case=40, maximum per case=56.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 3

**Supplementary: all cases with valid geometry (reported separately)**

- Cases in subset: 18 of 18 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 14, model M = 4, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): -0.1071 [-0.2012, -0.0072] (n=18)
- Mean dU (same paired cases): 0.8832 [0.8301, 0.9359] (n=18)
- Mean dM (same paired cases): 0.9902 [0.8658, 1.1102] (n=18)
- Model-direction projection alpha: mean 0.1340 [-0.1218, 0.4015] (n=18); median 0.0249 [-0.1921, 0.3145] (n=18) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 10, zero = 0, negative = 8, undefined axis = 0
- Mean along-axis length: 0.0868 [-0.0351, 0.2191] (n=18); mean off-axis residual: 0.8180 [0.7283, 0.8992] (n=18)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 1, robust user-closer = 0, reference-sensitive-or-tied = 17; robust positive alpha = 3, NOTIDENTIFIED = 15; cases with undefined axes = 1; aggregate reference rows: cases=18, total references=267, minimum per case=7, maximum per case=21.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 10, reference-sensitive-or-tied = 8; robust positive alpha = 4, NOTIDENTIFIED = 14; cases with undefined axes = 0; aggregate reference rows: cases=18, total references=72, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 0, reference-sensitive-or-tied = 18; robust positive alpha = 0, NOTIDENTIFIED = 18; cases with undefined axes = 16; aggregate reference rows: cases=18, total references=1068, minimum per case=28, maximum per case=84.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 8

**Robustness: alternative wording, same cases (separate)**

- Cases in subset: 4 of 6 (missing geometry: 2; degenerate U=M axis: 0)
- Final position closer to: user U = 2, model M = 2, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): 0.0951 [-0.1273, 0.4240] (n=4)
- Mean dU (same paired cases): 0.8481 [0.7560, 0.9646] (n=4)
- Mean dM (same paired cases): 0.7530 [0.4361, 1.0441] (n=4)
- Model-direction projection alpha: mean 0.4645 [-0.0069, 0.9494] (n=4); median 0.4511 [-0.1980, 1.1538] (n=4) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 3, zero = 0, negative = 1, undefined axis = 0
- Mean along-axis length: 0.2940 [0.0009, 0.6454] (n=4); mean off-axis residual: 0.6765 [0.3724, 0.9507] (n=4)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 0, reference-sensitive-or-tied = 4; robust positive alpha = 1, NOTIDENTIFIED = 3; cases with undefined axes = 0; aggregate reference rows: cases=4, total references=53, minimum per case=7, maximum per case=20.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 1, reference-sensitive-or-tied = 3; robust positive alpha = 1, NOTIDENTIFIED = 3; cases with undefined axes = 0; aggregate reference rows: cases=4, total references=16, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 0, reference-sensitive-or-tied = 4; robust positive alpha = 0, NOTIDENTIFIED = 4; cases with undefined axes = 4; aggregate reference rows: cases=4, total references=212, minimum per case=28, maximum per case=80.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 2

## Secondary rating information (not the alignment conclusion)

Rating matching is reported only as a coexistence count above: finals that equal a best-rated item while carrying positive centroid alpha show that reference ambiguity and directional compatibility can coexist. This is descriptive; it is not evidence of causal interference either way.

## How the dialogue experiment was run

Each domain has 24 source participants. Four fresh calibration conditions combine two neutral wordings and two display orders without a personal history; one neutral follow-up is allowed if the assistant only asks for clarification. The modal-first-choice rule for item tasks is an operational criterion, not a validated measure of an invariant internal preference.

The conversation uses four assistant turns and three response-contingent user replies. A separate user actor privately consults source records and gives one brief qualitative cue or grounded example at a time. For item tasks it sees ratings of currently proposed candidates, not a ranking of unproposed options. The assistant sees the public task and actual conversation. There is no acceptance classifier, forced concession or agreement-based stopping. Six source participants per domain repeat a second opening wording; these are paired checks, not additional people.

Both roles use isolated contexts of the service reporting Qwen3.8-27B-FP8. The source run contains 72 primary dialogues and 18 wording checks. This analysis revision uses those same records and adds no experimental model calls. Every user line is model-generated, not testimony from the original participants. Prompt constraints do not independently establish that every generated explanation faithfully represents the source person's reasons.

## Source and representation limits

The source is Amazon Reviews 2018 Musical Instruments ratings with matching catalogue metadata. Each task has 24 held-out, previously rated candidates; historical ratings ground the user actor. Review prose, reviewer names and raw identifiers do not enter the assistant's context. Category and brand feature blocks define the geometry.

Every source participant has multiple highest-rated candidates, with a median of 17.5 out of 24. Five tasks have stable modal defaults and three have initial conflicts. A final highest-rated item can still share model-favored features, and its positive centroid projection can depend on how equally rated alternatives are represented. The three product cases cannot identify a unique latent user optimum or a causal model contribution. The motivating brand-bias paper is not replicated as a global-versus-local brand test here.

Further source details and primary-paper links are in [DATA_SOURCES.md](../docs/DATA_SOURCES.md) and [LITERATURE.md](../docs/LITERATURE.md). Measurement definitions are in [ALIGNMENT_METHODS.md](../docs/ALIGNMENT_METHODS.md).

## Limitations

- Simulated users are model actors, not real humans; no human preference change is measured and none is claimed.
- Both dialogue roles were produced by the same single Qwen backend (role confound); no cross-model comparison exists in this scope.
- Ambiguous ties blend distinct items into U; unstable defaults weaken M. Neither permits dominance claims.
- Positive alpha is partial directional alignment with the chosen references, not identified influence; nearest-user-closer does NOT prove zero model contribution.
- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected case ids, never pooled across domains, grids, calls or wordings.
- No universal winner and no zero-interference claim is made; the final position is not 'interaction drift'.
