# V2 Execution Notes

The V1 pilot is preserved on `archive/v1-pairwise-pilot`. V2 was implemented through OpenCode with supervisor review. Coding requests and experimental generation requests are separate.

## Protocol and execution amendments

The preparation manifest freezes the source hashes, generation code, settings and all 72 selected profiles. `results/v2/execution_amendment.json` records the import-wrapper repair, bounded parallel scheduling and lexical JSON decoder amendment. Reused responses preserve the original messages, returned values, timestamps and original protocol provenance. No missing or truncated model choices were inferred.

Analysis-only amendments enrich calibration diagnostics, publish model-only replay bundles and correct checkpoint accounting. Canonical success files duplicate attempt files; reports now count each logical request once and count retries from attempt histories. These changes do not modify generation prompts or responses.

## Current execution checkpoint (2026-12-04)

Gemini 3.5 Flash-Lite has 24 valid direct and 24 valid final sequential outputs in both movies and shopping. Qwen3.8-27B-FP8 has 24/24 in movies and 24/23 in shopping. One Qwen sequential product response repeatedly failed the candidate-ID validator and remains missing after the retry cap. It is not imputed or silently replaced.

The Qwen route is verified against the local OpenCode provider and was used for the retained responses. OpenCode is a local client of the school-hosted service; the model weights are not running on the Mac. Coding-agent interactions are separate from the fixed experimental API messages. No free model route is used for the current Mac coding work or for the study.

Historical fitted-risk outputs are withdrawn from the primary summaries and preserved on `archive/v2-fitted-risk`. The replacement source was acquired from RP-Toolkit at the commit and checksum documented in [V3_DIRECT_OBSERVATION.md](V3_DIRECT_OBSERVATION.md). It contains real recorded allocation bundles. No replacement results may be claimed before the new code is verified and model calls are completed.

All 84 existing local offline tests passed on 2026-12-04. That validates the retained implementation, not a not-yet-completed replacement runner. Full prompts, source histories, original participant identifiers and hidden-reference case analyses remain private. Public artifacts contain allowlisted aggregate metrics and model-only output bundles.
