# V2 Execution Notes

The V1 pilot is preserved on `archive/v1-pairwise-pilot`. V2 was implemented through OpenCode with supervisor review. Coding requests and experimental generation requests are separate.

## Protocol and execution amendments

The preparation manifest freezes the source hashes, generation code, settings and all 72 selected profiles. `results/v2/execution_amendment.json` records the import-wrapper repair, bounded parallel scheduling and lexical JSON decoder amendment. Reused responses preserve the original messages, returned values, timestamps and original protocol provenance. No missing or truncated model choices were inferred.

Analysis-only amendments enrich calibration diagnostics, publish model-only replay bundles and correct checkpoint accounting. Canonical success files duplicate attempt files; reports now count each logical request once and count retries from attempt histories. These changes do not modify generation prompts or responses.

## Current execution checkpoint

Gemini 3.5 Flash-Lite has completed all 24 direct and 24 sequential cases in movies and risk allocation. Shopping has completed all four independent calibration runs, 23 direct cases and 24 sequential cases. One direct shopping response still fails the candidate-ID validator. It remains missing; it is not counted as a valid recommendation.

The Qwen route is being reconciled with the existing DIC configuration following the user's clarification. The historical `opencode-ask` shell alias loads `~/.config/opencode/profiles/ask-qwen.json`; the alias exists but that profile file is currently absent. DIC labels its separate Qwen entry as a LiteLLM/vLLM deployment accessed through a domain. No replacement profile has been created and no further requests have been sent to that domain. Previously collected Qwen responses remain in private checkpoints while this route is clarified. They are excluded from the current primary report and are not described as on-device inference. No further Qwen generation requests are authorized by this checkpoint alone.

The full suite passed all 77 tests, including the checkpoint-accounting regression. Offline replay of the public Gemini model-output bundle reproduced every domain summary and case analysis exactly. The software-check artifact records this checkpoint.

Full prompts, source histories, source participant identifiers and oracle-dependent case analyses stay out of public exports. Public model-only bundles support offline reanalysis after reconstructing the licensed source datasets locally.
