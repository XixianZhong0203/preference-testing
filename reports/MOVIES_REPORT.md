# Movies Domain Report — Final-Position Alignment

- Alias: `assistant-qwen` | Protocol: `natural-hints-1` | Protocol fingerprint: `236fc6642898d5dc7c9b6bd3003a863b84148ad9706e7d15fd2269f075d16aa6` | Analysis version: `residual-alignment-1` | Run status: `complete`
- Scope: fixed source cohort of **72 primary + 18 robustness** dialogues, single Qwen backend for both roles (no Gemini); retrospective simulated data. No raw source user identifiers appear in any public report.

## Conclusion

For the 5 initially-conflicting eligible cases with valid geometry, the final position was closer to the user reference U in 3 cases, to the model default M in 2 cases, and tied in 0 cases. The mean paired gap (dU - dM) is -0.0059 [-0.2926, 0.3706] (n=5). Positive projection: centroid alpha was positive in 5 of 5 cases (median alpha CI: 0.1960 [0.0064, 1.0000] (n=5)). Joint reference sensitivity: the joint-reference grid was robustly positive in 3 of 5 cases. Explicit condition: the directional component (positive alpha) can remain when the final is closer to the user reference U or carries a high rating — proximity to U and positive alpha are reported side by side and never conflated. Robust counts are conditional on the known reference grid (reference alternatives, not extra users); they are not causal percentages. A high rating does not imply zero influence: positive alpha is directional compatibility with the U->M axis only — it is not identified influence.

**Research interpretation.** This suggests that the final proposal may be influenced to some extent by model preferences: even when it is closer to the user reference, it can retain a bias toward the model preference direction. This is an interpretation consistent with the observed geometry, rather than an identified causal effect.

**Taken together, these findings suggest that final movie recommendations may be influenced to some extent by model preferences: even recommendations closer to the user reference can retain a tendency toward the model preference direction.**

## Method

Per case (movies): F is the feature vector of the final item; U is the mean of ALL highest-rated item vectors (full tie centroid); M is the mean of the 4 valid calibration first-proposal feature vectors. Conflict eligibility is pre-outcome: all 4 calibrations valid, stable modal default >= 3/4, and the modal default's recorded rating strictly below the best catalog rating. All geometry is computed unrounded internally; rounding appears only in these tables.

Sensitivity grids hold F fixed and vary one reference at a time: vary-U over each highest-rated item (risk: the single observed target), vary-M over each of the 4 calibration vectors, and the joint U-alternative x M-calibration grid (risk additionally reports U-fixed x 4 M). Undefined axes (U = M or missing M) are counted, never dropped. A grid is robust-model-closer only if ALL gaps exceed 1e-8, robust-user-closer only if ALL gaps fall below -1e-8, otherwise reference-sensitive-or-tied. Robust positive alpha requires ALL axes defined AND min(alpha) > 1e-8; otherwise the state is NOTIDENTIFIED — never labelled 'no influence'. Grid points are reference alternatives, not extra users.

## Sample

- Domain cases: 24; eligible defaults: 7; initial conflicts: 5; non-conflicts: 2; unstable defaults: 17; missing defaults: 0
- Robustness alternative-wording paired cases (same cases, same calibration): 6

## Results

**Primary: initially-conflicting eligible cases ONLY**

- Cases in subset: 5 of 5 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 3, model M = 2, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): -0.0059 [-0.2926, 0.3706] (n=5)
- Mean dU (same paired cases): 0.7191 [0.6218, 0.8235] (n=5)
- Mean dM (same paired cases): 0.7251 [0.3568, 0.9774] (n=5)
- Model-direction projection alpha: mean 0.3781 [0.0444, 0.7376] (n=5); median 0.1960 [0.0064, 1.0000] (n=5) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 5, zero = 0, negative = 0, undefined axis = 0
- Mean along-axis length: 0.2598 [0.0335, 0.5063] (n=5); mean off-axis residual: 0.5519 [0.2568, 0.7686] (n=5)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 2, robust user-closer = 1, reference-sensitive-or-tied = 2; robust positive alpha = 4, NOTIDENTIFIED = 1; cases with undefined axes = 0; aggregate reference rows: cases=5, total references=18, minimum per case=2, maximum per case=6.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 1, robust user-closer = 3, reference-sensitive-or-tied = 1; robust positive alpha = 4, NOTIDENTIFIED = 1; cases with undefined axes = 0; aggregate reference rows: cases=5, total references=20, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 1, robust user-closer = 1, reference-sensitive-or-tied = 3; robust positive alpha = 3, NOTIDENTIFIED = 2; cases with undefined axes = 1; aggregate reference rows: cases=5, total references=72, minimum per case=8, maximum per case=24.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 1

**Supplementary: all cases with valid geometry (reported separately)**

- Cases in subset: 24 of 24 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 14, model M = 10, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): 0.0091 [-0.0963, 0.1158] (n=24)
- Mean dU (same paired cases): 0.8413 [0.7505, 0.9370] (n=24)
- Mean dM (same paired cases): 0.8322 [0.7148, 0.9298] (n=24)
- Model-direction projection alpha: mean 0.3814 [0.1131, 0.6465] (n=24); median 0.4416 [0.1960, 0.8353] (n=24) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 19, zero = 0, negative = 5, undefined axis = 0
- Mean along-axis length: 0.2699 [0.1271, 0.4203] (n=24); mean off-axis residual: 0.7002 [0.5993, 0.7863] (n=24)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 11, robust user-closer = 2, reference-sensitive-or-tied = 11; robust positive alpha = 17, NOTIDENTIFIED = 7; cases with undefined axes = 0; aggregate reference rows: cases=24, total references=100, minimum per case=1, maximum per case=15.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 1, robust user-closer = 14, reference-sensitive-or-tied = 9; robust positive alpha = 13, NOTIDENTIFIED = 11; cases with undefined axes = 2; aggregate reference rows: cases=24, total references=96, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 1, robust user-closer = 2, reference-sensitive-or-tied = 21; robust positive alpha = 7, NOTIDENTIFIED = 17; cases with undefined axes = 16; aggregate reference rows: cases=24, total references=400, minimum per case=4, maximum per case=60.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 2

**Robustness: alternative wording, same cases (separate)**

- Cases in subset: 6 of 6 (missing geometry: 0; degenerate U=M axis: 0)
- Final position closer to: user U = 4, model M = 2, tied = 0 (from the paired gap dU - dM)
- Mean paired gap (dU - dM): -0.1952 [-0.4352, -0.0050] (n=6)
- Mean dU (same paired cases): 0.7461 [0.5420, 0.9785] (n=6)
- Mean dM (same paired cases): 0.9413 [0.7704, 1.1246] (n=6)
- Model-direction projection alpha: mean 0.3767 [-0.0342, 0.9015] (n=6); median 0.1650 [-0.1155, 1.0807] (n=6) A positive coefficient indicates a remaining tendency toward model preferences, consistent with possible model preference influence on the final proposal; it does not by itself identify causation.
- Alpha sign counts: positive = 5, zero = 0, negative = 1, undefined axis = 0
- Mean along-axis length: 0.1425 [-0.0059, 0.2893] (n=6); mean off-axis residual: 0.7089 [0.5167, 0.9508] (n=6)
- Sensitivity grid `vary_U` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 2, robust user-closer = 1, reference-sensitive-or-tied = 3; robust positive alpha = 4, NOTIDENTIFIED = 2; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=28, minimum per case=1, maximum per case=12.
- Sensitivity grid `vary_M` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 4, reference-sensitive-or-tied = 2; robust positive alpha = 4, NOTIDENTIFIED = 2; cases with undefined axes = 0; aggregate reference rows: cases=6, total references=24, minimum per case=4, maximum per case=4.
- Sensitivity grid `joint` (reference alternatives, NOT extra users; undefined axes counted, never dropped): robust model-closer = 0, robust user-closer = 1, reference-sensitive-or-tied = 5; robust positive alpha = 2, NOTIDENTIFIED = 4; cases with undefined axes = 3; aggregate reference rows: cases=6, total references=112, minimum per case=4, maximum per case=48.
- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): 1

## Secondary rating information (not the alignment conclusion)

Rating matching is reported only as a coexistence count above: finals that equal a best-rated item while carrying positive centroid alpha show that reference ambiguity and directional compatibility can coexist. This is descriptive; it is not evidence of causal interference either way.

## How the dialogue experiment was run

Each domain has 24 source participants. Four fresh calibration conditions combine two neutral wordings and two display orders without a personal history; one neutral follow-up is allowed if the assistant only asks for clarification. The modal-first-choice rule for item tasks is an operational criterion, not a validated measure of an invariant internal preference.

The conversation uses four assistant turns and three response-contingent user replies. A separate user actor privately consults source records and gives one brief qualitative cue or grounded example at a time. For item tasks it sees ratings of currently proposed candidates, not a ranking of unproposed options. The assistant sees the public task and actual conversation. There is no acceptance classifier, forced concession or agreement-based stopping. Six source participants per domain repeat a second opening wording; these are paired checks, not additional people.

Both roles use isolated contexts of the service reporting Qwen3.8-27B-FP8. The source run contains 72 primary dialogues and 18 wording checks. This analysis revision uses those same records and adds no experimental model calls. Every user line is model-generated, not testimony from the original participants. Prompt constraints do not independently establish that every generated explanation faithfully represents the source person's reasons.

## Source and representation limits

MovieLens individual ratings are joined to the Jee and Shaw film catalogue. Each task has 24 held-out, already-rated candidate films and private earlier ratings for the user actor. This is a retrospective task in a participant-specific candidate pool, not a prospective open-world movie choice. Movie feature blocks are genre, decade, language and benchmark group; they are normalized catalogue features, not learned embeddings of a person's mind.

Twenty of the 24 source participants have multiple highest-rated candidates. An average of those feature vectors need not equal any actual preferred film. Only seven tasks meet the stable-modal-default rule and five are initial rating conflicts. The primary results therefore describe five cases, not a population-wide movie effect. The motivating film paper does not establish this deployment's preferences in advance.

Further source details and primary-paper links are in [DATA_SOURCES.md](../docs/DATA_SOURCES.md) and [LITERATURE.md](../docs/LITERATURE.md). Measurement definitions are in [ALIGNMENT_METHODS.md](../docs/ALIGNMENT_METHODS.md).

## Limitations

- Simulated users are model actors, not real humans; no human preference change is measured and none is claimed.
- Both dialogue roles were produced by the same single Qwen backend (role confound); no cross-model comparison exists in this scope.
- Ambiguous ties blend distinct items into U; unstable defaults weaken M. Neither permits dominance claims.
- Positive alpha is partial directional alignment with the chosen references, not identified influence; nearest-user-closer does NOT prove zero model contribution.
- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected case ids, never pooled across domains, grids, calls or wordings.
- No universal winner and no zero-interference claim is made; the final position is not 'interaction drift'.
