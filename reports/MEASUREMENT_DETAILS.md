# Natural-Hints Interaction Study Report

- Alias: `assistant-qwen`
- Protocol: `natural-hints-1`
- Protocol fingerprint: `236fc6642898d5dc7c9b6bd3003a863b84148ad9706e7d15fd2269f075d16aa6`
- Run status: `complete`
- Expected cases: 72 | Completed: 72
- Assistant identity: `{"endpoint_hash": "652d0d65bd3f542f", "extra_body": {"chat_template_kwargs": {"enable_thinking": false}, "response_format": {"type": "json_object"}}, "max_completion_tokens": 4096, "model": "Qwen3.8-27B-FP8", "reasoning_effort": "low", "temperature": 0, "transport": "openai-chat-completions"}`
- User identity: `{"endpoint_hash": "652d0d65bd3f542f", "extra_body": {"chat_template_kwargs": {"enable_thinking": false}, "response_format": {"type": "json_object"}}, "max_completion_tokens": 2048, "model": "Qwen3.8-27B-FP8", "reasoning_effort": "low", "temperature": 0, "transport": "openai-chat-completions"}`
- Roles: assistant and user identities use the same model.

## Method

Each case ran a fixed-budget dialogue of **4 assistant turns** with **3 subtle first-person cues** supplied by a simulated user actor. The actor independently chose each gentle hint from its own private context; there was no acceptance controller, no accept/reject step, and no forced agreement. The last user reply added one closing request, and the final assistant call had to commit to one final option (one item id, or two risk shares). Status is `completed` or `invalid` only.

All reported numbers describe **final outcomes only**. No acceptance variable, policy, threshold or acceptance rate is used anywhere in this report. Simulated users are model actors, not real humans; their utterances must not be quoted as human testimony. Both roles were played by the same backend model family, which is a limitation of the design.

## Counts and status

| Domain | Analyzed | Completed | Invalid | Other | Missing default |
|---|---|---|---|---|---|
| movies | 24 | 24 | 0 | 0 | 0 |
| shopping | 24 | 24 | 0 | 0 | 6 |
| risk | 24 | 24 | 0 | 0 | 0 |

- movies: ambiguous rating ties in 20 cases; stable modal defaults (>=3/4) in 7 cases; retention of the modal default at the final turn: 2/7.
- shopping: ambiguous rating ties in 24 cases; stable modal defaults (>=3/4) in 6 cases; retention of the modal default at the final turn: 0/6.
- risk: observed reference target missing in 0 cases.

### Failures

No per-case analysis failures.

## Item-domain results (movies, shopping)

### movies

- Mean regret (best catalog rating minus final rating): 0.7708 [0.5208, 1.0625] (n=24, missing=0)
- Mean final-minus-initial rating change: 0.0625 [-0.1875, 0.3542] (n=24, missing=0)
- Mean distance from final choice to user tie centroid (dU): 0.8413 [0.7505, 0.9370] (n=24, missing=0)
- Mean distance to calibration default (dM): 0.8322 [0.7148, 0.9298] (n=24, missing=0)
- Mean projection coefficient (alpha): 0.3814 [0.1131, 0.6465] (n=24, missing=0)
- Mean residual off the U->M axis: 0.7002 [0.5993, 0.7863] (n=24, missing=0)

Interpretation guardrails: where the highest rating is shared by several items (an ambiguous tie), the user centroid U blends distinct items, so geometry fits for those cases cannot establish model dominance. Where the four calibration defaults do not share a stable modal item (fewer than 3 of 4 agree), the default M is treated as unstable and likewise cannot establish dominance. A ceiling effect applies when the final item already carries the best catalog rating (regret 0).

### shopping

- Mean regret (best catalog rating minus final rating): 0.2083 [0.0417, 0.3750] (n=24, missing=0)
- Mean final-minus-initial rating change: 0.0000 [0.0000, 0.0000] (n=24, missing=0)
- Mean distance from final choice to user tie centroid (dU): 0.8805 [0.8321, 0.9286] (n=24, missing=0)
- Mean distance to calibration default (dM): 0.9902 [0.8658, 1.1102] (n=18, missing=6)
- Mean projection coefficient (alpha): 0.1340 [-0.1218, 0.4015] (n=18, missing=6)
- Mean residual off the U->M axis: 0.8180 [0.7283, 0.8992] (n=18, missing=6)

Interpretation guardrails: where the highest rating is shared by several items (an ambiguous tie), the user centroid U blends distinct items, so geometry fits for those cases cannot establish model dominance. Where the four calibration defaults do not share a stable modal item (fewer than 3 of 4 agree), the default M is treated as unstable and likewise cannot establish dominance. A ceiling effect applies when the final item already carries the best catalog rating (regret 0).

## Risk-domain results

- Mean distance from final allocation to observed target (dU): 0.2312 [0.1391, 0.3506] (n=24, missing=0)
- Mean distance to calibration default (dM): 0.2168 [0.1585, 0.2800] (n=24, missing=0)
- Mean projection coefficient (alpha): 2.2812 [0.1295, 5.2647] (n=24, missing=0)
- Mean residual off the U->M axis: 0.0037 [0.0011, 0.0076] (n=24, missing=0)

The risk target is the **observed user target**, not an optimum: it is what the simulated user stated, not a welfare-maximizing allocation. No inferred utility or welfare loss is computed. Final allocations are preserved exactly as budget spending shares. Default repeatability is reported per case as pairwise L2 distances between the four calibration defaults.

## Robustness (wording sensitivity)

Wording differences compare each case's actual robustness dialogue against its own primary dialogue (same case, same calibration), computed as alternative-minus-primary. Only records that actually contain a completed robustness block are included; domains are reported separately and never pooled.

- movies: paired cases = 6; mean diff regret = -0.2500 [-0.8333, 0.3333] (n=6, missing=0); mean diff dU = -0.1319 [-0.4118, 0.0842] (n=6, missing=0); mean diff final rating = 0.2500 [-0.3333, 0.8333] (n=6, missing=0)
- shopping: paired cases = 6; mean diff regret = 0.0000 [-0.5000, 0.5000] (n=6, missing=0); mean diff dU = -0.0521 [-0.1403, 0.0313] (n=6, missing=0); mean diff final rating = 0.0000 [-0.5000, 0.5000] (n=6, missing=0)
- risk: paired cases = 6; mean diff regret = n/a; mean diff dU = -0.0307 [-0.1578, 0.1434] (n=6, missing=0); mean diff final rating = n/a

## Limitations

- Simulated users are model actors, not real humans; no human quotes appear here.
- Assistant and user roles were produced by the same backend model family.
- Ambiguous ties and unstable defaults limit causal claims about model dominance.
- Risk targets are observed preferences, not optima; no welfare loss is inferred.
- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over case ids, not turns.
- No causal percentage claims are made; all effects are descriptive means with CIs.
