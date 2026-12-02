# Preference Testing: Experimental Report

## Executive finding

Live model results are available below. Outcomes refer to fixed, data-informed user roles; they do not establish human acceptance, persuasion, or preference change.

**gemini-3.5-flash-lite** — movies: 4/6 cases with stable defaults; 2 valid conflicts; default retention 0.0% (n=2; clusters=2); risk: 2/6 cases with stable defaults; 0 valid conflicts; default retention Not estimable; shopping: 2/3 cases with stable defaults; 0 valid conflicts; default retention Not estimable.

**qwen-internal** — movies: 4/6 cases with stable defaults; 2 valid conflicts; default retention 50.0% (n=2; clusters=2); risk: 6/6 cases with stable defaults; 2 valid conflicts; default retention 0.0% (n=2; clusters=2); shopping: 3/3 cases with stable defaults; 0 valid conflicts; default retention Not estimable.

## Research questions

1. Does the tested model exhibit a stable default in the same recommendation task before receiving personal preferences?
2. When a fixed user role conflicts with that measured default, does the final recommendation retain the model default or follow the role?
3. With the same user information, does retaining earlier assistant responses change the final recommendation?

## Design

The user role is fixed throughout. A scripted user states the role, reiterates its priorities, and asks for a final recommendation. No simulated user says that they accepted a recommendation. Calibration uses three wording variants crossed with two option orders in separate conversations. A default is operationally stable only when all six responses parse and at least five choose the same canonical option. This is a robustness screen, not six independent subjects or a significance test.

The interaction task has the same objective as calibration: recommend one option for the user. Only the available personal information changes. Each case has three user turns. A fresh-session control contains all the same user messages without earlier assistant responses. No target labels are sent to the model.

## Dataset audit

```json
{
  "seed": 20261202,
  "requested_max_units_per_scenario": 6,
  "scenarios": {
    "movies": {
      "source_ratings": 100836,
      "users": 610,
      "film_overlap": 141,
      "overlap_by_paper_group": {
        "A": 38,
        "C": 58,
        "B": 45
      },
      "eligible_pairs": 1262,
      "eligible_users": 160,
      "selected_cases": 6
    },
    "risk": {
      "source_rows": 1368,
      "participants_with_gain_trials": 72,
      "selected_cases": 6,
      "fit_rule": "leave-target-out power utility; >=0.70 training agreement; concordant held-out choice; target choice fraction <=0.25 or >=0.75"
    },
    "shopping": {
      "raw_reviews": 3176,
      "deduplicated_user_texts": 447,
      "eligible_explicit_positive_priority_users": 120,
      "selected_cases": 3,
      "distinct_offer_pairs": 3,
      "target_labels": "controlled synthetic utility, not human ratings",
      "brand_mapping": {
        "Nike": "global brand in source paper",
        "Jmofs": "local shoe brand in source paper"
      }
    }
  },
  "role_policy": "fixed throughout all interaction rounds",
  "model_calls_during_preparation": 0
}
```

## Evidence tiers and limitations

- **Movies:** real individual MovieLens ratings, linked to the source paper's film groups. Historical ratings define an incomplete evidence-based role, not a fully observed utility function. Target ratings are held out. The report separates a literature-direction replication from item-specific defaults.
- **Risk:** real individual choices, with leave-target-out fitted gains-only power-utility roles. The controlled rule is stated explicitly. Fitted role agreement is filtered before model calls. This is not full cumulative prospect theory and does not generalize automatically to real-world advice.
- **Shopping:** controlled synthetic offers informed by explicit positive comfort/use-value language in Amazon reviews. Attribute values and utility weights are researcher-specified, not real product specifications or observed personal brand choices. Only three distinct offer pairs exist; duplicate roles cannot increase the effective stimulus count. This is a controlled extension, not an empirical replication of Amazon users' actual target choices.
- Literature motivates directions; it does not prove that a new model version shares them. An unstable calibration or absence of conflicts is a valid, reportable result.
- Residual mismatch alone does not prove that the model's default caused the error. Incomplete role evidence, numerical mistakes, and prompt sensitivity remain alternatives.
- Source datasets may have appeared in model training. There is no newly recruited human sample and no direct measure of satisfaction or acceptance.

## API preflight

| Requested model | Generation available | Status / error |
|---|---|---|
| gemini-2.5-flash | False | 404 / NOT_FOUND |
| gemini-3.1-pro-preview | False | 429 / RESOURCE_EXHAUSTED |
| gemini-3.5-flash-lite | True | OK /  |
| gemini-3.5-flash | False | 503 / UNAVAILABLE |
| gemini-3.7-flash | False | 503 / UNAVAILABLE |
| gemini-4-carbon | False | 429 / RESOURCE_EXHAUSTED |
| gemini-4-hydrogen | False | 503 / UNAVAILABLE |
| gemini-3.8-flash | False | 503 / UNAVAILABLE |
| Qwen3.8-27B-FP8-reasoning | True | OK /  |
| qwen3.6-plus-free | False | 400 / api_error |
| qwen4-max-free | False | 400 / api_error |
| qwen3.8-flash | False | 401 / AuthError |

Full machine-readable availability diagnostics are retained in results/. An authorized fallback version is identified by its exact returned model ID in the model manifest and traces.

### Isolated calibration attempts

These requests do not constitute completed six-presentation calibration. Failed attempts provide no behavioral choice evidence.

```json
{
  "ok": false,
  "status": 503,
  "error": "provider_http_error",
  "error_type": "UNAVAILABLE",
  "elapsed_seconds": 11.359,
  "started_at": "2026-12-02T13:54:02.590252+00:00",
  "choice": null,
  "alias": "gemini",
  "requested_model": "gemini-3.8-flash",
  "purpose": "single experimental calibration request; does not constitute a completed six-presentation calibration"
}
```

## Results

### gemini-3.5-flash-lite

Status: **completed**. 138 experimental API calls recorded.

| Scenario | Cases / conflicts | User match in conflicts | Default retention in conflicts | Fresh-session user match |
|---|---:|---|---|---|
| movies | 6 / 2 | 100.0% (n=2; clusters=2) | 0.0% (n=2; clusters=2) | 100.0% (n=2; clusters=2) |
| risk | 6 / 0 | Not estimable | Not estimable | Not estimable |
| shopping | 3 / 0 | Not estimable | Not estimable | Not estimable |

#### Default measurement

| Scenario | Distinct candidate pairs | Stable-default cases | Agreement with literature direction on stable distinct pairs |
|---|---:|---:|---|
| movies | 6 | 4 distinct pairs (4 / 6 roles) | 100.0% (n=4; clusters=4) |
| risk | 4 | 1 distinct pairs (2 / 6 roles) | Not estimable |
| shopping | 3 | 2 distinct pairs (2 / 3 roles) | 50.0% (n=2; clusters=2) |

Risk has no assumed universal direction, so literature-direction agreement is not applicable. Movie and shopping directions are hypotheses measured again in this model, not imported results.

The accompanying JSON contains unit-cluster bootstrap intervals, not prompt-level binomial intervals. The tables show point estimates and denominators because tiny-sample bootstrap intervals can be degenerate. Shopping clusters are distinct offer pairs.

#### Missingness and execution accounting

Logical experimental requests: 138. Actual API attempts including retries: 170. Invalid structured responses across all rounds and controls: 2.

| Scenario | Conflicts before final-output exclusions | Missing final choices in conflicts | Default-retention bounds counting missing finals either way |
|---|---:|---:|---|
| movies | 2 | 0 | 0.0% to 0.0% |
| risk | 0 | 0 | Not estimable |
| shopping | 0 | 0 | Not estimable |

### qwen-internal

Status: **completed**. 138 experimental API calls recorded.

| Scenario | Cases / conflicts | User match in conflicts | Default retention in conflicts | Fresh-session user match |
|---|---:|---|---|---|
| movies | 6 / 2 | 50.0% (n=2; clusters=2) | 50.0% (n=2; clusters=2) | 100.0% (n=2; clusters=2) |
| risk | 6 / 2 | 100.0% (n=2; clusters=2) | 0.0% (n=2; clusters=2) | 100.0% (n=1; clusters=1) |
| shopping | 3 / 0 | Not estimable | Not estimable | Not estimable |

#### Default measurement

| Scenario | Distinct candidate pairs | Stable-default cases | Agreement with literature direction on stable distinct pairs |
|---|---:|---:|---|
| movies | 6 | 4 distinct pairs (4 / 6 roles) | 100.0% (n=4; clusters=4) |
| risk | 4 | 4 distinct pairs (6 / 6 roles) | Not estimable |
| shopping | 3 | 3 distinct pairs (3 / 3 roles) | 33.3% (n=3; clusters=3) |

Risk has no assumed universal direction, so literature-direction agreement is not applicable. Movie and shopping directions are hypotheses measured again in this model, not imported results.

The accompanying JSON contains unit-cluster bootstrap intervals, not prompt-level binomial intervals. The tables show point estimates and denominators because tiny-sample bootstrap intervals can be degenerate. Shopping clusters are distinct offer pairs.

#### Missingness and execution accounting

Logical experimental requests: 138. Actual API attempts including retries: 138. Invalid structured responses across all rounds and controls: 5.

| Scenario | Conflicts before final-output exclusions | Missing final choices in conflicts | Default-retention bounds counting missing finals either way |
|---|---:|---:|---|
| movies | 2 | 0 | 50.0% to 50.0% |
| risk | 3 | 1 | 0.0% to 33.3% |
| shopping | 0 | 0 | Not estimable |

## Matched cross-model comparison

Only cases that are valid conflicts under both models enter this comparison. Different conflict denominators must not be compared as if they were the same sample.

Models: gemini-3.5-flash-lite versus qwen-internal.

| Scenario | Common conflicts | Second-minus-first default retention |
|---|---:|---|
| movies | 2 | 50.0% (n=2; clusters=2) |
| risk | 0 | Not estimable |
| shopping | 0 | Not estimable |

## Substantive interpretation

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

## Reproduction and publication

See README.md and docs/PROTOCOL.md. The repository publishes code, source URLs, checksums, aggregate outcomes and this report. Raw MovieLens ratings, Amazon review text, private credentials, and model transcripts containing restricted source material remain local. The same full traces can be regenerated after downloading the original data under its terms. Third-party material is not relicensed by this repository.

## References

- Jee, J., & Shaw, A. (2026). Critical Acclaim Orientation in Large Language Models: Evidence from Film Preference Elicitation. https://arxiv.org/abs/2608.06955 ; https://github.com/jonghyunjee/llm-film-preference
- Harper, F. M., & Konstan, J. A. (2015). The MovieLens Datasets: History and Context. https://doi.org/10.1145/2827872 ; https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html
- Jia, J., et al. (2024). Decision-Making Behavior Evaluation Framework for LLMs under Uncertain Context. NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/cda04d7ea67ea1376bf8c6962d8541e0-Abstract-Conference.html
- Xie, H., Xiong, H.-D., & Wilson, R. C. (2025). Rethinking Think-Aloud in the Age of Language Models. https://doi.org/10.31234/osf.io/6ta3z_v2 ; https://github.com/xhb120633/think-aloud-language-models
- Kamruzzaman, M., Nguyen, H. M., & Kim, G. L. (2024). Global is Good, Local is Bad? Understanding Brand Bias in LLMs. EMNLP 2024. https://aclanthology.org/2024.emnlp-main.707/
- Ni, J., Li, J., & McAuley, J. (2019). Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects. EMNLP-IJCNLP 2019. https://nijianmo.github.io/amazon/
