# Preference Testing

A data-grounded simulation of natural dialogue: **when a user and an AI assistant have different preferences, where does the assistant's final proposal end up?**

The assistant never receives the participant's full preference profile. A separate user actor consults private historical records and responds to the actual assistant messages with brief, qualitative first-person cues. There is no automated acceptance judgment or forced consensus. Evaluation happens after the final proposal.

## Current study

- Three domains: movies, music products, and hypothetical game-point allocation.
- 24 source participants per domain; four assistant turns and three simulated user replies.
- Four independent neutral default measurements per task.
- A separate second-wording robustness check for six participants per domain.
- Recorded ratings and observed allocation choices provide private evaluation references. No risk-utility parameters are fitted.

This is a simulation, not a real-user experiment. Generated user utterances are not statements made by the original participants. See the [protocol](docs/PROTOCOL.md), [sources](docs/DATA_SOURCES.md), [literature](docs/LITERATURE.md), and [experiment report](reports/EXPERIMENT_REPORT.md) for interpretation and limitations.

## Final pilot results (4 December 2026)

All 72 primary dialogues and 18 wording checks completed. The tested service reported Qwen3.8-27B-FP8 for both isolated roles; Gemini was not rerun.

| Initially conflicting cases | Result |
|---|---|
| Movies, n=5 | Final recorded rating improved by 0.20 on average; 95% bootstrap interval −0.20 to 0.70. |
| Music products, n=3 | All three finals reached a highest-rated candidate; the dataset has extensive rating ties. |
| Game-point allocation, n=24 | 12 finals were closer to the participant reference and 12 to the calibrated model mean; paired distance reduction 0.0283, interval −0.0709 to 0.1182. |

There is no evidence here of a uniform winner. Stable modal item defaults were identifiable in only 7/24 movie tasks and 5/24 product tasks. These are exploratory simulations, not measurements of human acceptance.

Read the [experiment report](reports/EXPERIMENT_REPORT.md), [conflict-conditioned results](reports/CONFLICT_ANALYSIS.md), and [generated dialogue examples](reports/DIALOGUE_EXAMPLES.md).

## Run

Requirements: Python 3.10+, Node.js with `--env-file` support, and an authenticated model route. No third-party Python package is required for execution or unit tests.

1. Obtain the raw source files listed in [DATA_SOURCES.md](docs/DATA_SOURCES.md).
2. Copy `config/models.example.json` to `config/natural.local.json`. Configure the assistant and actor aliases and keep credentials in a local environment file. Do not commit credentials.
3. Run from the repository root:

```bash
export PYTHONPATH=src
python3 -m preference_testing.interaction prepare --limit 24
python3 -m preference_testing.interaction run --config config/natural.local.json --model assistant-qwen --user-model user-qwen --workers 4 --limit 24 --domains movies,shopping,risk
python3 -m preference_testing.interaction analyze --alias assistant-qwen
python3 -m preference_testing.interaction export --alias assistant-qwen
python3 -m preference_testing.interaction report --alias assistant-qwen
python3 -m unittest discover -s tests/interaction -v
```

Private prepared cases and request checkpoints are excluded from Git. Public outputs contain aggregate results and generated conversations; they exclude source histories, held-out participant ratings, target allocations, instantiated private actor prompts and credentials. A generation fingerprint prevents silent reuse of responses produced by incompatible code.

## Historical versions

Earlier protocols and their results are withdrawn from the current study. A complete snapshot is preserved on [`archive/pre-natural-interaction-20261204`](https://github.com/XixianZhong0203/preference-testing/tree/archive/pre-natural-interaction-20261204). Historical results are not evidence for this protocol.

The generic prompt templates are available in [`prompts.py`](src/preference_testing/interaction/prompts.py). The assistant sees the public task and actual dialogue; participant-specific private grounding stays in the separate user-actor context.
