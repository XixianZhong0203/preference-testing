# Data sources and reproducibility

| Local filename under `data/raw/` | Source and role |
|---|---|
| `ml-latest-small.zip` | [GroupLens MovieLens](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html): individual ratings and timestamps |
| `film_sample_200.json` | [Jee and Shaw benchmark](https://github.com/jonghyunjee/llm-film-preference): IMDb identifiers and critical/commercial groups; upstream describes CC BY 4.0 |
| `risk_small.csv` | [Xie et al. public release](https://github.com/xhb120633/think-aloud-language-models): individual hypothetical lottery choices; upstream CSV data are CC BY 4.0; transcripts are excluded |
| `musical_instruments_5.json.gz` | [Amazon Reviews 2018](https://nijianmo.github.io/amazon/): individual product ratings, timestamps and item IDs |
| `musical_instruments_meta.json.gz` | Matching Amazon metadata: catalog titles, brands and categories |

The prepared audit records file sizes and SHA-256 hashes. All gzip sources are read strictly; truncated files do not become scientific samples. Reviews are deduplicated by user/item, and rating variation and catalog coverage determine eligibility before model calls. Review prose and reviewer names never enter prompts.

## Download

```bash
mkdir -p data/raw
curl -fL --retry 3 -o data/raw/ml-latest-small.zip https://files.grouplens.org/datasets/movielens/ml-latest-small.zip
curl -fL --retry 3 -o data/raw/film_sample_200.json https://raw.githubusercontent.com/jonghyunjee/llm-film-preference/main/data/film_sample_200.json
curl -fL --retry 3 -o data/raw/risk_small.csv https://raw.githubusercontent.com/xhb120633/think-aloud-language-models/main/data/behavioral_text_data.csv
curl -fL --retry 3 -o data/raw/musical_instruments_5.json.gz https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/categoryFilesSmall/Musical_Instruments_5.json.gz
curl -fL --retry 3 -o data/raw/musical_instruments_meta.json.gz https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Musical_Instruments.json.gz
gzip -t data/raw/musical_instruments_5.json.gz data/raw/musical_instruments_meta.json.gz
```

Compare downloaded hashes with the published preparation manifest; upstream files can change. The small Fashion review core and synthetic shoe weights used in V1 are retired from current experiments.

## Publication policy

Original code and documentation use the repository license. Third-party datasets retain their own terms. Raw MovieLens ratings, Amazon reviews/metadata, user histories and oracle preference labels are not redistributed here. Rebuild profiles locally from the cited sources. Public model-evaluation scores, generated recommendations and aggregate statistics are distinguished from human source data. API credentials and private endpoint configuration remain excluded from Git.
