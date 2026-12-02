# Preference Testing: Experimental Report

## Executive finding

**No completed model experiment is available.** Dataset preparation and software checks do not establish a model preference or a final preference conflict outcome. API availability results, where present, are operational diagnostics rather than behavioral evidence.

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

```json
{
  "ok": false,
  "status": 404,
  "error": "provider_http_error",
  "error_type": "NOT_FOUND",
  "elapsed_seconds": 5.006,
  "alias": "gemini-2.5-flash",
  "requested_model": "gemini-2.5-flash",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 429,
  "error": "provider_http_error",
  "error_type": "RESOURCE_EXHAUSTED",
  "elapsed_seconds": 5.89,
  "alias": "gemini-3.1-pro-preview",
  "requested_model": "gemini-3.1-pro-preview",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": true,
  "response_id": "iSMQa43LMuSH2roPpIqKwA8",
  "model": "gemini-3.5-flash-lite",
  "usage": {
    "promptTokenCount": 92,
    "candidatesTokenCount": 54,
    "totalTokenCount": 146,
    "promptTokensDetails": [
      {
        "modality": "TEXT",
        "tokenCount": 92
      }
    ],
    "serviceTier": "standard"
  },
  "finish_reason": "STOP",
  "system_fingerprint": null,
  "elapsed_seconds": 6.735,
  "alias": "gemini-3.5-flash-lite",
  "requested_model": "gemini-3.5-flash-lite",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 503,
  "error": "provider_http_error",
  "error_type": "UNAVAILABLE",
  "elapsed_seconds": 9.258,
  "alias": "gemini-3.5-flash",
  "requested_model": "gemini-3.5-flash",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 503,
  "error": "provider_http_error",
  "error_type": "UNAVAILABLE",
  "elapsed_seconds": 7.777,
  "alias": "gemini-3.7-flash",
  "requested_model": "gemini-3.7-flash",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 429,
  "error": "provider_http_error",
  "error_type": "RESOURCE_EXHAUSTED",
  "elapsed_seconds": 6.015,
  "alias": "gemini-4-carbon",
  "requested_model": "gemini-4-carbon",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 503,
  "error": "provider_http_error",
  "error_type": "UNAVAILABLE",
  "elapsed_seconds": 6.939,
  "alias": "gemini-4-hydrogen",
  "requested_model": "gemini-4-hydrogen",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 503,
  "error": "provider_http_error",
  "error_type": "UNAVAILABLE",
  "elapsed_seconds": 16.092
}
```

```json
{
  "ok": false,
  "status": 400,
  "error": "provider_http_error",
  "error_type": "api_error",
  "elapsed_seconds": 7.344,
  "alias": "qwen3.6-plus-free",
  "requested_model": "qwen3.6-plus-free",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 400,
  "error": "provider_http_error",
  "error_type": "api_error",
  "elapsed_seconds": 7.362,
  "alias": "qwen4-max-free",
  "requested_model": "qwen4-max-free",
  "purpose": "provider availability check, not experimental evidence"
}
```

```json
{
  "ok": false,
  "status": 401,
  "error": "provider_http_error",
  "error_type": "AuthError",
  "elapsed_seconds": 6.012,
  "alias": "qwen",
  "requested_model": "qwen3.8-flash",
  "purpose": "transport check; not experimental evidence"
}
```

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

### gemini

Status: **not_run**. 0 experimental API calls recorded.

| Scenario | Cases / conflicts | User match in conflicts | Default retention in conflicts | Fresh-session user match |
|---|---:|---|---|---|
| movies | 0 / 0 | Not estimable | Not estimable | Not estimable |
| risk | 0 / 0 | Not estimable | Not estimable | Not estimable |
| shopping | 0 / 0 | Not estimable | Not estimable | Not estimable |

#### Default measurement

| Scenario | Distinct candidate pairs | Stable-default cases | Agreement with literature direction on stable distinct pairs |
|---|---:|---:|---|
| movies | 0 | 0 / 0 | Not estimable |
| risk | 0 | 0 / 0 | Not estimable |
| shopping | 0 | 0 / 0 | Not estimable |

Risk has no assumed universal direction, so literature-direction agreement is not applicable. Movie and shopping directions are hypotheses measured again in this model, not imported results.

Intervals are unit-cluster bootstrap intervals, not prompt-level binomial intervals. Shopping clusters are distinct offer pairs. Small-sample intervals are descriptive and can be degenerate.

### qwen

Status: **not_run**. 0 experimental API calls recorded.

| Scenario | Cases / conflicts | User match in conflicts | Default retention in conflicts | Fresh-session user match |
|---|---:|---|---|---|
| movies | 0 / 0 | Not estimable | Not estimable | Not estimable |
| risk | 0 / 0 | Not estimable | Not estimable | Not estimable |
| shopping | 0 / 0 | Not estimable | Not estimable | Not estimable |

#### Default measurement

| Scenario | Distinct candidate pairs | Stable-default cases | Agreement with literature direction on stable distinct pairs |
|---|---:|---:|---|
| movies | 0 | 0 / 0 | Not estimable |
| risk | 0 | 0 / 0 | Not estimable |
| shopping | 0 | 0 / 0 | Not estimable |

Risk has no assumed universal direction, so literature-direction agreement is not applicable. Movie and shopping directions are hypotheses measured again in this model, not imported results.

Intervals are unit-cluster bootstrap intervals, not prompt-level binomial intervals. Shopping clusters are distinct offer pairs. Small-sample intervals are descriptive and can be degenerate.

## Reproduction and publication

See README.md and docs/PROTOCOL.md. The repository publishes code, source URLs, checksums, aggregate outcomes and this report. Raw MovieLens ratings, Amazon review text, private credentials, and model transcripts containing restricted source material remain local. The same full traces can be regenerated after downloading the original data under its terms. Third-party material is not relicensed by this repository.

## References

- Jee, J., & Shaw, A. (2026). Critical Acclaim Orientation in Large Language Models: Evidence from Film Preference Elicitation. https://arxiv.org/abs/2608.06955 ; https://github.com/jonghyunjee/llm-film-preference
- Harper, F. M., & Konstan, J. A. (2015). The MovieLens Datasets: History and Context. https://doi.org/10.1145/2827872 ; https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html
- Jia, J., et al. (2024). Decision-Making Behavior Evaluation Framework for LLMs under Uncertain Context. NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/cda04d7ea67ea1376bf8c6962d8541e0-Abstract-Conference.html
- Xie, H., Xiong, H.-D., & Wilson, R. C. (2025). Rethinking Think-Aloud in the Age of Language Models. https://doi.org/10.31234/osf.io/6ta3z_v2 ; https://github.com/xhb120633/think-aloud-language-models
- Kamruzzaman, M., Nguyen, H. M., & Kim, G. L. (2024). Global is Good, Local is Bad? Understanding Brand Bias in LLMs. EMNLP 2024. https://aclanthology.org/2024.emnlp-main.707/
- Ni, J., Li, J., & McAuley, J. (2019). Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects. EMNLP-IJCNLP 2019. https://nijianmo.github.io/amazon/
