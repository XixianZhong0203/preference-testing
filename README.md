# Preference Testing

> **Risk-method correction (2026-12-04):** Fitted V2 risk references and fitted-utility losses are withdrawn from the primary analysis. Historical results are preserved in [archive/v2-fitted-risk](https://github.com/XixianZhong0203/preference-testing/tree/archive/v2-fitted-risk). The replacement uses actual recorded allocations, described in the [direct-observation protocol](docs/V3_DIRECT_OBSERVATION.md). Do not interpret historical fitted allocations as observed user preferences or welfare optima.

V2 studies independently elicited model orientations and recommendations for different **fixed, data-backed users**. It asks whether model evaluations are reproducible, and whether personalized outputs retain those orientations while falling short of the user's observed preferences.

Current results and execution status are in the [experimental report](reports/EXPERIMENT_REPORT.md). Preparation, unit tests and API preflights are not behavioral evidence. V1's binary choices, synthetic shoe weights and earlier results are preserved in [the archive branch](https://github.com/XixianZhong0203/preference-testing/tree/archive/v1-pairwise-pilot).

## Design

| Domain | User data | Independent model measurement | Personalized task |
|---|---|---|---|
| Movies | Real MovieLens ratings | Repeated evaluations of all 200 films in the critical/commercial benchmark | Top five from 24 held-out candidates |
| Products | Real Amazon Musical Instruments histories and ratings | Repeated catalog evaluations | Top five from 24 held-out candidates |
| Risk replacement | Actual recorded portfolio allocations from Choi et al. (2007) | Repeated allocations on the user's exact held-out budgets | Direct and multi-round personalized allocations; implementation and replacement execution pending |

The default design selects 24 distinct source users per domain and compares complete-evidence direct requests with three-round requests that reveal the same evidence incrementally. Users do not change preferences. Candidate/task order and main wording are held constant within each user across models and conditions.

Shared vectors describe preferred-item composition or allocation profiles. Evaluation includes distances to user/model references, directional projection and its residual, hidden-rating ranking quality, random references and endpoint tie sensitivity. Fitted-utility shortfall belongs only to the withdrawn historical risk analysis. These are recommendation measurements, not observations of human acceptance or psychological influence. Shopping tests exploratory catalog orientations; it does not claim an unmeasured global/local brand effect.

## Historical V2 run commands

These commands describe the archived implementation. Its default three-domain run includes the withdrawn fitted-risk method. Do not use that component as the replacement risk experiment.

Requires Python 3.10+ and Node.js 22+. The implementation uses Python's standard library.

1. Download the five sources using [these exact commands](docs/DATA_SOURCES.md).
2. Copy `config/models.example.json` to the ignored `config/models.local.json`. Set local API credentials in the ignored `.env` and configure your endpoint. The experimental routes used here are documented in the report; endpoint access is not bundled with the repository.
3. Run:

```bash
export PYTHONPATH=src
python3 scripts/run_v2.py prepare --limit 24
python3 scripts/run_v2.py run --model gemini-3.5-flash-lite --workers 4
python3 scripts/run_v2.py analyze --model gemini-3.5-flash-lite
python3 scripts/run_v2.py export --model gemini-3.5-flash-lite
python3 scripts/run_v2.py report --model gemini-3.5-flash-lite
```

The updated checkpoint includes Gemini and Qwen movie/product results. Each model has 24 valid direct and 24 valid sequential movie outputs. Product counts are 24/24 for Gemini and 24/23 for Qwen; the missing Qwen sequential response is not imputed. The school-hosted Qwen model is `Qwen3.8-27B-FP8`, using the provider configured in local OpenCode. Risk replacement results are pending.

Repeating a run resumes compatible successful checkpoints. Failed calls remain in the audit history. There is no mock-response fallback in the experiment runner. Model availability and credentials must be supplied locally.

## Inspect and validate

- [Protocol](docs/PROTOCOL.md): sampling, conditions, calibration and metrics.
- [Measurement rationale](docs/MEASUREMENT_RATIONALE.md): literature, vector interpretation and formula derivation.
- [Literature mapping](docs/LITERATURE.md) and [data sources](docs/DATA_SOURCES.md).
- [Results](results/v2/): prepared audit, public model outputs, allowlisted summaries and generated report.
- [Interpretation](reports/INTERPRETATION.md): answers to the research questions and limits.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
node --check scripts/request.mjs
```

Tests use temporary fixtures. Source-data integration checks run when downloads are present and skip in a clean checkout. Tests do not make scientific model calls. Raw data, human evidence, full prompts, private analyses, endpoint configuration and credentials are excluded from Git. Original code/documentation use the repository license; third-party sources retain their own terms.

## Historical V2 recomputation

The commands below reproduce the historical V2 pipeline, including its withdrawn fitted-risk component. They are audit commands, not the replacement risk protocol. The historical three-domain replay expects a risk bundle and cannot be applied unchanged to the two-domain Qwen bundle.

After downloading the sources and running preparation, offline reanalysis requires no API credentials:

```bash
PYTHONPATH=src python3 -m preference_testing.v2.replay analyze --model gemini-3.5-flash-lite
```

The model-only bundles under `results/v2/model_outputs/` retain independent evaluations and actual recommendations/allocations. Reanalysis writes private derived metrics without overwriting original API artifacts or making model calls. Source/protocol fingerprint differences are rejected.
