# Preference Testing

Literature-grounded experiments on model defaults and **fixed user preferences**.

The project asks two questions: (1) does a tested model show a stable, task-specific default before receiving personal preferences, and (2) when a fixed user role differs from that default, whose preference is reflected in the final recommendation?

**Execution status:** consult [the generated report](reports/EXPERIMENT_REPORT.md) and `results/`. Data preparation, software tests, and API preflights are not model-experiment results. Missing behavioral results are reported as missing, never as zero or simulated observations.

## Scenarios

| Scenario | Literature motivation | Human-data basis | Evidence level |
|---|---|---|---|
| Film recommendation | Critical-acclaim orientation | Individual MovieLens ratings linked to a 200-film benchmark | Empirical historical-preference proxy |
| Hypothetical experimental-points choices | Risk preferences, probability weighting, loss aversion | Individual choices from a public think-aloud study; target transcripts excluded | Fitted, explicitly controlled fixed role |
| Shoe-offer selection | Global/local brand associations | Explicit comfort/use-value language in Amazon Fashion reviews | Controlled synthetic-offer extension, not observed target choices |

All content in this repository is in English. User roles do not change their preferences during the conversation. This is not a study of human persuasion, acceptance, or changing preferences. The shopping extension is deliberately identified as synthetic; it must not be pooled with real individual target labels as equivalent human evidence.

## Quick start

Python 3.10+, Node.js 20.6+ and `curl` are required. The core pipeline has no Python dependencies. Run from the repository root:

```bash
export PYTHONPATH=src
python3 -m preference_testing.cli download
python3 -m preference_testing.cli prepare --limit 6
python3 -m unittest discover -s tests -v
```

The limit is a maximum number of independent participant roles per empirical scenario. Shopping is capped at three distinct offer pairs. Raw source files and prepared cases stay in ignored directories.

Copy `config/models.example.json` to `config/models.local.json` and configure a permitted API endpoint and an untracked environment file. Never commit credentials. Model IDs in examples must be verified against your provider; listing a model is not evidence that generation works.

```bash
python3 -m preference_testing.cli preflight --model gemini-3.5-flash-lite
# Continue only after a successful, valid generation preflight.
python3 -m preference_testing.cli calibrate --model gemini-3.5-flash-lite --workers 2
python3 -m preference_testing.cli interact --model gemini-3.5-flash-lite --workers 2
python3 -m preference_testing.cli analyze --model gemini-3.5-flash-lite
python3 -m preference_testing.cli export --model gemini-3.5-flash-lite
python3 -m preference_testing.cli report
```

Repeat calibration, interaction, analysis and export with `--model qwen-internal` after configuring that endpoint. Then run `python3 -m preference_testing.cli compare --model gemini-3.5-flash-lite --other-model qwen-internal` and regenerate the report. The transport supports OpenAI-compatible chat completions, Gemini-native `generateContent`, and Anthropic-compatible messages. The actual requested and returned model identifiers are retained in local traces. Do not mix model versions or change configuration under an existing run alias.

After data preparation and configuration, `python3 scripts/run_study.py --workers 2` performs the full two-model pipeline. It fails clearly if generation is unavailable and never substitutes mock outcomes.

The completed study's Qwen route uses the user's existing authenticated DIC endpoint, not the unavailable OpenCode free pool. Its private base URL is supplied through `PREFERENCE_QWEN_BASE_URL` and is not published. The originally requested Gemini 3.8 route was unavailable; an alternate Gemini version was explicitly authorized. Availability diagnostics preserve the distinction.

Transient 429/5xx errors receive at most three attempts with 8/16-second backoff. Re-running calibration retries failed cached requests without resampling successful choices. Failed attempts remain in the local record and aggregate attempt counts. Structured-output failures are not silently regenerated.

## What is measured

- **Stable default:** at least five consistent canonical choices across six presentations, with no invalid calibration response. This is an operational robustness rule, not a significance test.
- **Conflict default retention:** final selections matching the independently calibrated default, restricted to cases where that default differs from the fixed role target.
- **User match:** agreement with the held-out personal target or explicitly declared controlled role, reported separately by evidence type.
- **History effect:** paired difference between the final multi-turn answer and a fresh-session control with the same user messages but no previous assistant responses.

The experiment reports aligned controls and unstable baselines as well as conflicts. A lack of conflicts or an absence of the literature-predicted direction is an informative result. Residual mismatch does not alone establish a causal preference mechanism.

## Repository map

```text
config/                 Model configuration example; local configuration ignored
docs/                   Protocol, source terms, measurement and literature notes
scripts/request.mjs     Model transport; no hard-coded credentials
src/preference_testing/ Download, case preparation, prompts, execution and analysis
tests/                  Synthetic software tests; not behavioral evidence
results/                Public aggregate audit, diagnostics and model summaries
reports/                Generated English experimental report
data/raw/               Downloaded sources, local only
data/private/           Prepared cases with human labels, local only
runs/private/           Full prompts, responses and transcripts, local only
```

## Source terms and reproducibility

See [DATA_SOURCES.md](docs/DATA_SOURCES.md). MovieLens does not permit unrestricted redistribution. This repository therefore does not republish raw ratings or transcripts containing them. It publishes all original code, a data manifest, aggregate results and the report. Calibration traces contain no personal ratings and are published. Risk and controlled-shopping interaction traces are published; movie interaction exports retain model choices and metadata while removing human target labels, histories and response prose that could quote them. Complete local traces can be regenerated from the source downloads. The original authors' terms apply to third-party data; the MIT code license does not relicense those data.

## References

See the report and [LITERATURE.md](docs/LITERATURE.md). This is an exploratory pilot, not a preregistered confirmatory study.

