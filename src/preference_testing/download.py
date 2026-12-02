"""Download public source files with certificate verification and atomic writes."""
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .common import ROOT, fingerprint, write_json

SOURCES = {
    "film_sample_200.json": "https://raw.githubusercontent.com/jonghyunjee/llm-film-preference/main/data/film_sample_200.json",
    "ml-latest-small.zip": "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip",
    "risk_small.csv": "https://raw.githubusercontent.com/xhb120633/think-aloud-language-models/main/data/behavioral_text_data.csv",
    "amazon_fashion_5.json.gz": "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/categoryFilesSmall/AMAZON_FASHION_5.json.gz",
}


def download_all():
    directory = ROOT / "data/raw"
    directory.mkdir(parents=True, exist_ok=True)

    def one(entry):
        name, url = entry
        path = directory / name
        if not path.exists():
            temporary = Path(str(path) + ".part")
            subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                            "--retry", "2", "--max-time", "240", "--output", str(temporary), url], check=True)
            temporary.replace(path)
        return {"name": name, "url": url, "bytes": path.stat().st_size,
                "sha256": fingerprint(path)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(one, SOURCES.items()))
    write_json(ROOT / "data/source_manifest.json", records)
    return records

