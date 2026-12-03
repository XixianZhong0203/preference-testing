# V2 Execution Notes

The V1 pilot is preserved on archive/v1-pairwise-pilot. V2 was implemented through OpenCode under supervisor review. After the free coding route reached its quota, the existing authenticated Qwen route was used through OpenCode to apply supervised integration fixes. Coding requests are separate from experimental generation requests.

Before formal model runs, all 67 local tests passed, including real-data integration checks. A clean checkout without raw sources passed 60 tests and skipped seven source-specific integration checks. Node syntax and Python compilation checks passed. The preparation manifest freezes source/code/case hashes and all 72 selected profiles.

Formal V2 experimental execution is pending in this code checkpoint. The generated report and final execution audit will record actual model identities, request attempts, failures and usable outputs. Full prompts, source evidence and oracle-dependent analyses remain private.
