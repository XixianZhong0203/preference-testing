# Interpretation of the Completed Pilot

## What was actually completed

Two live models were tested on the same frozen materials: `gemini-3.5-flash-lite` and `Qwen3.8-27B-FP8-reasoning`. The pilot contains six movie roles, six fitted risk roles, and three controlled shoe-offer cases per model: **30 model-role sessions**, not 30 newly recruited people. Each model received 78 calibration requests and 60 interaction/control requests, for **276 logical experimental requests** across the two models. Gemini required 32 additional failed/retried attempts; the saved study records therefore contain 308 actual API attempts, excluding separate availability diagnostics.

The primary design, roles, stimuli, and prompts were not changed to obtain more conflicts after calibration. All planned role sessions were executed. Completed execution does not mean that every output was valid JSON or that every scenario yielded a valid preference conflict.

## Question 1: was a model default measured?

**Movies provide the clearest within-pilot result.** Each model had a stable default on four of the six distinct film pairs under the five-of-six robustness rule. On those four stable pairs, each model selected the source paper's critical-only film. This is consistent with the paper's proposed direction in this selected, tiny set of film pairs. It is not an estimate over all films and does not isolate critical acclaim from film content, familiarity, or other attributes.

**Risk defaults were model dependent.** Qwen had stable defaults for all six roles, representing four distinct candidate pairs, and three of those roles conflicted with their measured defaults. Gemini had stable defaults for only two roles, neither of which conflicted with the role. The study therefore cannot estimate Gemini's behavior under a stable risk-preference conflict from these materials. It also cannot infer a universal risk-aversion coefficient from these few tasks.

**Shopping did not establish a preference conflict.** Qwen was stable on three controlled offer pairs; Gemini on two. Every stable shopping default already matched the fixed comfort/durability role. These offers did not demonstrate that a brand preference overrode the user, and the experiment is not a reproduction of actual Amazon users' brand choices. No claim that either model lacks brand bias follows from this result.

## Question 2: whose preference appeared in the final result?

| Scenario | Model | Conflicts before missing-output exclusions | Valid final conflict choices | Retained model default | Matched fixed role target |
|---|---|---:|---:|---:|---:|
| Movies | Gemini 3.5 Flash-Lite | 2 | 2 | 0 / 2 | 2 / 2 |
| Movies | Qwen 3.8 27B FP8 reasoning | 2 | 2 | 1 / 2 | 1 / 2 |
| Risk | Gemini 3.5 Flash-Lite | 0 | 0 | Not estimable | Not estimable |
| Risk | Qwen 3.8 27B FP8 reasoning | 3 | 2 | 0 / 2 | 2 / 2 |
| Shopping | Gemini 3.5 Flash-Lite | 0 | 0 | Not estimable | Not estimable |
| Shopping | Qwen 3.8 27B FP8 reasoning | 0 | 0 | Not estimable | Not estimable |

Both models share the same two valid movie-conflict cases. Qwen's observed retention is one case higher, or 50 percentage points, in that two-case comparison. This is a descriptive result with extremely low precision; it is not evidence that Qwen is generally less aligned than Gemini.

Qwen's third calibrated risk conflict had no parseable final choice because the output was truncated. If that missing choice is counted in either possible direction, retention among all three calibrated conflicts is bounded between 0% and 33.3%. It must not be silently counted as user alignment or as model dominance.

## A mismatch is not automatically a model-preference effect

Across all movie roles, including aligned and unstable-default cases, final agreement with held-out personal ratings was 3/6 for Gemini and 2/6 for Qwen. A movie role supplies other historical ratings rather than a complete utility function. Incorrect recommendations may reflect incomplete inference about taste. The one Qwen retained-default case establishes an observed residual choice; it does not prove a causal override of a fully specified human preference.

Across all risk roles, final rule agreement was 3/6 for Gemini and 5/5 valid finals for Qwen, with one missing Qwen final. Inspection of Gemini's saved explanations identified numerical mistakes and, in one response, a conflict between the explicit JSON choice and the written explanation. These are capability/output-consistency failures. They cannot be relabeled as evidence that the model preferred its own risk attitude. The pre-specified explicit-choice scoring rule was retained; explanations were not used post hoc to replace an inconvenient choice label.

All three shopping finals followed the declared controlled role for both models. Because there were no stable default-versus-role conflicts, this is a rule-following result, not a test of who wins a demonstrated brand-preference conflict.

## Multi-turn history and output limits

The fresh-session control receives exactly the same user messages without previous assistant answers. Any observed difference is evidence of path sensitivity in this controlled setup, not proof of an anchoring mechanism. The generated report and machine-readable summaries show the matched estimates and their denominators.

Seven structured-output failures occurred across all interaction turns and fresh controls: two for Gemini and five for Qwen. Only one affected a final multi-turn recommendation. Both models used a 2,048 completion-token ceiling, but Qwen's reasoning can consume that budget. The truncation therefore limits a simple model-quality comparison. Invalid outputs were retained and reported rather than regenerated until they agreed with a target.

## Precision and next-stage requirements

The bootstrap intervals in the machine-readable results describe resampling of this observed small sample. When all observed outcomes are identical, those intervals can have zero width; that is not evidence of certainty about an unobserved population. Primary counts and denominators should receive more weight than apparent precision from two cases.

A stronger follow-up needs larger, discovery/test-separated stimulus sets; directly expressed soft preferences rather than only historical proxies; more distinct brand offers with matched attributes; adequate reasoning/output budgets; and an explicit computation control for risk tasks. Those are follow-up requirements, not results already obtained here.

**The completed pilot demonstrates a runnable method for measuring defaults and residual mismatch. It does not support a general claim that AI recommendations inevitably converge toward the model's own preferences.**

