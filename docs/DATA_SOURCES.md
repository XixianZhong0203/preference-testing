# Data Sources and Publication Terms

| Source | Use | Public repository policy |
|---|---|---|
| MovieLens latest-small, GroupLens | Personal film ratings and chronological non-target evidence | Download locally. Do not redistribute raw ratings or traces reproducing them. Source: https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html |
| Jee and Shaw film benchmark | Critical-only/commercial-only groups and IMDb identifiers | Upstream README describes data as CC BY 4.0. Cite the paper and upstream repository; download automatically rather than vendor the source. https://github.com/jonghyunjee/llm-film-preference |
| Xie et al. think-aloud data, small experiment | Individual hypothetical choices; transcripts excluded from prompts | Upstream CSV datasets are CC BY 4.0. Source hashes and aggregate audit published; no audio or identities downloaded. https://github.com/xhb120633/think-aloud-language-models |
| Amazon Reviews 2018 Fashion 5-core | Explicit positive comfort/use-value text to motivate controlled shopping roles | Research-source access does not imply a grant to republish all review text. Download locally; no review text or reviewer names in the public repository. https://nijianmo.github.io/amazon/ |
| Amazon Fashion metadata | Feasibility and quality audit | Local only. The small review core has few distinct products, duplicated descriptions and malformed metadata; it is not treated as sufficient evidence of real cross-brand target choices. |

All original code is MIT licensed. Original reports and documentation may be reused under the same repository license. Third-party data retain their own terms. Model API use follows the account/provider's terms. No API keys are stored in public files.

The full Amazon Fashion review download was explored separately but is not required by the benchmark. Partial downloads are not analyzed as complete datasets. Prepared cases and full raw model traces are regenerated locally rather than being silently omitted without explanation.

