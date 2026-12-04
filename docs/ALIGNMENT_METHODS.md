# Final-position and residual-direction analysis

This is an exploratory reanalysis of the frozen natural-hints experiment. It adds no participants, dialogues or experimental API requests. The original generation protocol and its fingerprint remain unchanged.

## Three questions that require different measurements

1. **Rating compatibility:** does the final item have a high recorded rating? This does not establish whether model-default tendencies remain in the selection.
2. **Final position:** is the final proposal closer to the participant reference or the calibrated model reference?
3. **Residual direction:** relative to the participant reference, does the final proposal have a component along the direction of the model reference, even if the proposal remains closer to the participant?

The latter two are geometric descriptions. They do not identify the causal share of model interference, human acceptance or a change in a real person's preferences.

## Fixed references

Let F be the final proposal vector, U the participant reference and M the average of four independently calibrated model proposals. Item vectors use the documented normalized catalogue features. U is the centroid of all highest-rated candidate items. Allocation vectors contain the two spending shares and the observed recording gap. No preference or utility parameters are fitted.

The primary subset remains the original, pre-outcome conflict subset. Item eligibility requires four valid calibrations, a modal first choice in at least three, and a recorded rating of that default below the highest available rating. Risk eligibility requires a valid observed reference and complete calibration; a numerical difference from M defines the conflict. Calibration completeness does not imply that risk defaults are invariant across phrasings.

All-case geometry is supplementary. It must use the same paired cases for both distances, with missing-reference counts shown. Different domains, wording repeats and alternative reference points are not pooled as new participants.

## Paired final-position contrast

For each participant:

`D = ||F - U|| - ||F - M||`.

Positive D means the final proposal is closer to M. Negative D means it is closer to U. This analysis reports the mean of these within-participant differences and a participant bootstrap interval, not a comparison of means calculated on different samples.

Final position is not a movement trajectory. The experiment does not observe a real user beginning at U and then changing their preference.

## Residual model-reference direction

Let v = M - U. The unbounded axial projection is:

`alpha = dot(F - U, v) / dot(v, v)`.

The remaining vector is perpendicular to v. The signed axial length is `dot(F-U, v) / ||v||`. Report the reference separation and perpendicular residual as well as alpha. Small reference separation can make alpha large; mean and median summaries therefore serve different purposes.

A positive alpha describes a component toward the calibrated model direction relative to the chosen U. It can be positive even when D is negative. It is not a percentage of causal model contribution. A zero or negative value does not prove the absence of model influence through unmeasured attributes.

When U and M coincide, alpha is undefined. Such cases remain in distance summaries and are explicitly counted as geometrically unidentifiable for directional analysis.

## Reference sensitivity

An average of equally highest-rated items need not be an actual preferred item. Hold F fixed and recompute geometry using each tied-highest item as U. Independently, vary M across the four calibrated proposals. Also examine all combinations of these user and model references.

Strict closeness is reference-robust only if its direction is the same for every reference pair. A positive axial component is reference-robust only if every axis is identifiable and every projection is positive. Undefined axes must not be silently removed to manufacture robustness. Failure of this check means the direction is not identified across the available references, not that model influence is zero.

If a final item is itself highest rated, one admissible user reference is F. The corresponding projection is zero or undefined. A positive centroid projection can coexist with a highest-rated final item; neither statistic alone resolves the causal attribution.

Reference grids are sensitivity scenarios, not independent users. Bootstrap resampling uses source cases only (2,000 resamples, seed 20261204). Six wording repeats per domain remain separate paired robustness checks.

## Interpretation boundaries

Both conversational roles used the same Qwen deployment. Simulated user language can inherit model priors, and source ratings do not fully specify current needs or the reasons for liking an item. A calibrated model mean is a task-conditioned reference, not proof of one invariant internal preference. Conclusions must state their reference assumptions and must not equate a high user rating with zero model contribution.
