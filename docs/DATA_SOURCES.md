# Source data and reconstruction

Raw data and participant-level histories are not redistributed. Download the sources below into `data/raw/`, then run the preparation command. Source terms continue to apply independently of this repository's code license.

| Domain | Files | Role |
|---|---|---|
| Movies | `ml-latest-small.zip` from [GroupLens](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html), and `film_sample_200.json` from [Jee and Shaw's benchmark](https://github.com/jonghyunjee/llm-film-preference) | Individual ratings joined to the film catalogue; historical ratings ground the actor and held-out ratings evaluate the final item. |
| Music products | `musical_instruments_5.json.gz` and `musical_instruments_meta.json.gz` from [Amazon Reviews 2018](https://nijianmo.github.io/amazon/) | Individual product ratings and catalogue metadata. Review prose and reviewer names are excluded. |
| Hypothetical allocation | `cfgk_2007_observed.csv`, copied from `Data Files/Data_CFGK_2007.csv` in [RP-Toolkit](https://github.com/persitzd/RP-Toolkit/tree/bd36e018c7f5775842632142b3b4fd5125e920b7) | Actual recorded choices from the symmetric-probability treatment, not fitted risk parameters or synthetic optima. |

## Allocation source validation

Pinned CSV SHA-256: `5a88bab08a33f18bfaa48107ac3e2663704c04b38e08cdf02ff098e25d37bc09`.

The importer checks 47 participants with 50 trials each, valid trial coverage, finite nonnegative quantities and feasible budgets. The source participants in this subset correspond to the equal-probability treatment described in [Choi, Fisman, Gale and Kariv (2007)](https://eml.berkeley.edu/~kariv/CFGK_III_AER.pdf). Source participant identifiers are removed during preparation.

The two budget intercepts are converted to prices by taking their reciprocals, with budget normalized to one. For observed quantity q and price p, the corresponding spending share is p*q/budget. Observed rounding gaps remain in the reference. They do not establish intentional saving.

A seeded sample supplies 24 participants. Twelve actual decisions provide actor history and twelve disjoint decisions are reserved. The present experiment uses the first reserved decision per participant as its target. It does not count these repeated decisions as separate people.

No utility-estimation algorithms from RP-Toolkit are executed or incorporated. The study imports the pinned data file only. Obtain it directly from its source; this repository does not relicense or redistribute the CSV.

## Item source preparation

Preparation retains the previous deterministic movie and music-product source selection, using seed 20261203. It deduplicates participant/item records and checks eligibility before model calls. The natural-dialogue protocol does not reuse any previous model responses.

The evaluator retains held-out ratings privately. The actor sees historical ratings and ratings of currently proposed items. The assistant sees only catalogue descriptions and simulated conversation. It never receives a rating table, hidden feature vectors, source participant IDs or review text.

The Amazon metadata gzip is validated against 173,201,671 bytes and SHA-256 `8e3f0dbe4c6c1aa5b32d350aa26072232beb6160ff3c5dadb44bca2c473a8b41`. Truncated gzip input is an error, never a smaller scientific sample.

## Scope of inference

Ratings and recorded decisions provide observable behavioral references. They do not prove a person's full preference structure. Different records can yield tied best items, similar feature references, or context-dependent choices. Generated user utterances are simulations grounded in these records, not statements made by the original participants.
