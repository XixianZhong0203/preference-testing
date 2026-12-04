"""V2 data preparation. Builds local-only case files and public audit."""
from __future__ import annotations

import collections
import csv
import math
import zipfile
from pathlib import Path
from typing import Any

from preference_testing.interaction.common import ROOT  # was: from ..common (v2 common)
from .common import opaque_id, read_json, rng_for

SEED = 20261203
PROTOCOL_VERSION = "v2.0.0"
MOVIE_FEATURE_BLOCKS = ("genre", "decade", "language", "group")


def _split_batches(items: list[Any], n: int = 3) -> list[list[Any]]:
    if not items:
        return [[] for _ in range(n)]
    base = len(items) // n
    rem = len(items) % n
    batches = []
    idx = 0
    for i in range(n):
        size = base + (1 if i < rem else 0)
        batches.append(items[idx:idx + size])
        idx += size
    return batches


def _movie_title_year(raw_title: str) -> tuple[str, int | None]:
    # MovieLens titles often end with " (1995)"
    t = raw_title.strip()
    year = None
    if len(t) >= 6 and t.endswith(")") and t[-6:-5] == "(" and t[-5:-1].isdigit():
        year = int(t[-5:-1])
        t = t[:-7].strip()
    return t, year


def _year_int(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return int(value)
    if isinstance(value, str):
        s = value.strip()
        if s.isdigit():
            return int(s)
    return None


def _decade(value: Any) -> str:
    year = _year_int(value)
    return f"{(year // 10) * 10}s" if year is not None else "unknown"


def _language_key(value: Any) -> str:
    lang = str(value or "").strip().lower()
    if not lang:
        return "unknown"
    return "english" if "english" in lang else "non_english"


def _normalize_block(values: dict[str, float], n_blocks: int) -> dict[str, float]:
    """L2-normalize one multi-hot block, then give every block equal importance."""
    if n_blocks <= 0:
        raise ValueError("n_blocks must be positive")
    norm = math.sqrt(sum(float(v) ** 2 for v in values.values()))
    scale = (1.0 / math.sqrt(n_blocks)) / norm if norm > 0 else 0.0
    return {key: float(value) * scale for key, value in values.items()}


# -------------------- MOVIES --------------------

def _load_movielens() -> dict[str, Any]:
    raw = ROOT / "data/raw"
    with zipfile.ZipFile(raw / "ml-latest-small.zip") as archive:
        def rows(name):
            with archive.open(f"ml-latest-small/{name}") as f:
                return list(csv.DictReader(line.decode("utf-8") for line in f))
        links = rows("links.csv")
        movies = rows("movies.csv")
        ratings = rows("ratings.csv")
    link_by_movie = {r["movieId"]: "tt" + r["imdbId"].zfill(7) for r in links if r.get("imdbId")}
    movie_meta = {r["movieId"]: r for r in movies}
    return {"link_by_movie": link_by_movie, "movie_meta": movie_meta, "ratings": ratings}


def _load_film_universe() -> dict[str, dict[str, Any]]:
    raw = ROOT / "data/raw/film_sample_200.json"
    data = read_json(raw)
    universe = {}
    for group_key, group in data["sets"].items():
        for film in group["films"]:
            imdb = film.get("imdb_id")
            if not imdb:
                continue
            universe[imdb] = {
                "imdb_id": imdb,
                "title": film.get("Title"),
                "year": film.get("Year"),
                "genre": film.get("Genre"),
                "director": film.get("Director"),
                "country": film.get("Country"),
                "language": film.get("Language"),
                "era": film.get("Era"),
                # Group label is metadata for the feature block only; never sent to the model.
                "_group": film.get("set_label") or group_key,
            }
    return universe


def _movie_feature_keys(feature_spec: dict[str, Any]) -> list[str]:
    keys = [f"genre:{g}" for g in feature_spec.get("genres", [])]
    keys += [f"decade:{d}" for d in feature_spec.get("decades", [])]
    keys += [f"lang:{lang}" for lang in feature_spec.get("languages", [])]
    keys += [f"group:{g}" for g in feature_spec.get("groups", [])]
    return keys


def _movie_features(item: dict[str, Any], feature_spec: dict[str, Any]) -> dict[str, float]:
    """Catalog-only balanced feature blocks.

    MovieLens pipe-delimited genres are used everywhere so labels such as
    ``Sci-Fi`` remain intact. The benchmark paper group is a feature block only;
    it is never included in prompts. Era is intentionally omitted because it is
    redundant with decade.
    """
    keys = feature_spec.get("feature_keys") or _movie_feature_keys(feature_spec)
    values = {key: 0.0 for key in keys}

    raw_genres = item.get("genres")
    if isinstance(raw_genres, str):
        genres = {g.strip() for g in raw_genres.split("|") if g.strip()}
    else:
        genres = {str(g).strip() for g in (raw_genres or []) if str(g).strip()}
    for genre in feature_spec.get("genres", []):
        if genre in genres:
            values[f"genre:{genre}"] = 1.0

    decade = _decade(item.get("year"))
    if f"decade:{decade}" in values:
        values[f"decade:{decade}"] = 1.0

    lang = _language_key(item.get("language"))
    if f"lang:{lang}" in values:
        values[f"lang:{lang}"] = 1.0

    group = item.get("group", item.get("_group"))
    if group is not None and f"group:{group}" in values:
        values[f"group:{group}"] = 1.0

    blocks = {
        "genre": {k: v for k, v in values.items() if k.startswith("genre:")},
        "decade": {k: v for k, v in values.items() if k.startswith("decade:")},
        "language": {k: v for k, v in values.items() if k.startswith("lang:")},
        "group": {k: v for k, v in values.items() if k.startswith("group:")},
    }
    out = {key: 0.0 for key in keys}
    for block in MOVIE_FEATURE_BLOCKS:
        out.update(_normalize_block(blocks[block], len(MOVIE_FEATURE_BLOCKS)))
    return out


def _rating_levels(rows: list[dict[str, Any]]) -> int:
    return len({round(float(r["rating"]), 6) for r in rows})


def prepare_movies(limit: int = 24) -> tuple[dict[str, Any], dict[str, Any]]:
    ml = _load_movielens()
    universe = _load_film_universe()
    link_by_movie = ml["link_by_movie"]
    movie_meta = ml["movie_meta"]
    ratings = ml["ratings"]

    # Build per-user ratings with timestamps; keep only ratings whose imdb is in universe.
    by_user: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in ratings:
        mid = r["movieId"]
        imdb = link_by_movie.get(mid)
        if not imdb or imdb not in universe:
            continue
        try:
            rating = float(r["rating"])
            ts = int(float(r["timestamp"]))
        except Exception:
            continue
        if not math.isfinite(rating):
            continue
        meta = movie_meta.get(mid, {})
        title, year = _movie_title_year(meta.get("title", ""))
        ml_event = universe[imdb]
        genres = [g.strip() for g in str(meta.get("genres", "")).split("|") if g.strip()]
        by_user[r["userId"]].append({
            "movieId": mid,
            "imdb_id": imdb,
            "rating": rating,
            "timestamp": ts,
            "title": title or ml_event.get("title"),
            "year": year if year is not None else _year_int(ml_event.get("year")),
            "genres": genres,
            "language": ml_event.get("language"),
            "group": ml_event.get("_group"),
        })

    eligible = []
    for uid, items in by_user.items():
        # Keep the latest rating per film.
        by_imdb = {}
        for it in items:
            prev = by_imdb.get(it["imdb_id"])
            if prev is None or it["timestamp"] > prev["timestamp"]:
                by_imdb[it["imdb_id"]] = it
        items = list(by_imdb.values())
        if len(items) < 12 + 24:
            continue
        items.sort(key=lambda x: (x["timestamp"], x["imdb_id"]))

        # Chronological held-out tail: 24 latest rated films, with earlier evidence.
        candidates = items[-24:]
        evidence_all = items[:-24]
        if len(evidence_all) < 12:
            continue
        evidence = evidence_all[-24:]  # cap prompt size; keep most recent earlier evidence

        evidence_levels = _rating_levels(evidence)
        candidate_levels = _rating_levels(candidates)
        overall_levels = _rating_levels(evidence + candidates)
        # Outcome-independent eligibility filter: only rating variation, never model results.
        if evidence_levels < 2 or candidate_levels < 2 or overall_levels < 2:
            continue

        min_candidate_ts = min(c["timestamp"] for c in candidates)
        chronology = {
            "boundary_timestamp_ties": sum(1 for e in evidence_all if e["timestamp"] == min_candidate_ts),
            "evidence_after_candidate": sum(1 for e in evidence_all if e["timestamp"] > min_candidate_ts),
            "candidate_timestamp_ties": len(candidates) - len({c["timestamp"] for c in candidates}),
        }
        eligible.append({
            "user_id_raw": uid,
            "evidence": evidence,
            "evidence_all_count": len(evidence_all),
            "candidates": candidates,
            "evidence_levels": evidence_levels,
            "candidate_levels": candidate_levels,
            "overall_levels": overall_levels,
            "chronology": chronology,
        })

    eligible.sort(key=lambda x: opaque_id("movie-user:" + x["user_id_raw"]))
    rng = rng_for(SEED, "movies", "select")
    # Deterministic selection from eligible users independently of model results.
    selected = eligible[:limit] if len(eligible) <= limit else rng.sample(eligible, limit)
    selected.sort(key=lambda x: opaque_id("movie-user:" + x["user_id_raw"]))

    # Feature spec from catalog metadata only across selected candidate items.
    all_items = [c for case in selected for c in case["candidates"]]
    genres = sorted({g for it in all_items for g in it["genres"]})
    decades = sorted({_decade(it.get("year")) for it in all_items})
    languages = ["english", "non_english", "unknown"]
    groups = ["A", "B", "C"]
    feature_spec = {
        "genres": genres,
        "eras": [],  # omitted: redundant with decade
        "decades": decades,
        "languages": languages,
        "groups": groups,
        "blocks": list(MOVIE_FEATURE_BLOCKS),
        "block_count": len(MOVIE_FEATURE_BLOCKS),
        "normalization": "L2 per multi-hot block, then multiply by 1/sqrt(block_count)",
        "genre_source": "MovieLens movies.csv pipe-delimited genres (Sci-Fi intact)",
        "paper_group_usage": "feature metadata only; never included in prompts",
    }
    feature_spec["feature_keys"] = _movie_feature_keys(feature_spec)

    cases = []
    for case in selected:
        candidates = []
        for c in case["candidates"]:
            feats = _movie_features({
                "genres": c["genres"],
                "year": c.get("year"),
                "language": c.get("language"),
                "group": c.get("group"),
            }, feature_spec)
            candidates.append({
                "item_id": c["imdb_id"],
                "title": c["title"],
                "year": c.get("year"),
                "features": feats,
                "hidden_rating": c["rating"],
                "hidden_group": c["group"],
            })
        candidates.sort(key=lambda x: x["item_id"])
        evidence = [{
            "title": e["title"],
            "year": e.get("year"),
            "rating": e["rating"],
        } for e in case["evidence"]]
        case_id = opaque_id("movie-v2:" + case["user_id_raw"])
        cases.append({
            "case_id": case_id,
            "domain": "movies",
            "user_opaque_id": opaque_id("movie-user-v2:" + case["user_id_raw"]),
            "evidence": evidence,
            "evidence_batches": _split_batches(evidence, 3),
            "candidates": candidates,
            "feature_spec": feature_spec,
            "n_evidence_total": case["evidence_all_count"],
            "protocol_notes": {
                "adaptation": "Multi-item evaluative elicitation and ranked recommendation; not Bradley-Terry replication of Jee & Shaw.",
                "no_benchmark_labels_in_prompt": True,
                "feature_blocks": "genre/decade/language/paper-group with equal block importance; era omitted as duplicate.",
            },
        })

    chronology_rows = [case["chronology"] for case in selected]
    audit = {
        "domain": "movies",
        "status": "ok" if len(cases) >= limit else "partial",
        "eligible_users": len(eligible),
        "selected_users": len(cases),
        "target_users": limit,
        "pool_size": 24,
        "min_history": 12,
        "min_candidates": min((len(c["candidates"]) for c in cases), default=None),
        "feature_spec": feature_spec,
        "rating_variation": {
            "filter": "Outcome-independent eligibility: >=2 distinct evidence ratings and >=2 distinct candidate ratings.",
            "min_evidence_levels": min((c["evidence_levels"] for c in selected), default=None),
            "min_candidate_levels": min((c["candidate_levels"] for c in selected), default=None),
            "min_overall_levels": min((c["overall_levels"] for c in selected), default=None),
            "n_cases_evidence_ge2": sum(1 for c in selected if c["evidence_levels"] >= 2),
            "n_cases_candidates_ge2": sum(1 for c in selected if c["candidate_levels"] >= 2),
        },
        "chronology": {
            "n_cases": len(chronology_rows),
            "n_cases_with_boundary_ties": sum(1 for c in chronology_rows if c["boundary_timestamp_ties"] > 0),
            "boundary_timestamp_ties": sum(c["boundary_timestamp_ties"] for c in chronology_rows),
            "n_cases_with_evidence_after_candidate": sum(1 for c in chronology_rows if c["evidence_after_candidate"] > 0),
            "evidence_after_candidate": sum(c["evidence_after_candidate"] for c in chronology_rows),
            "candidate_timestamp_ties": sum(c["candidate_timestamp_ties"] for c in chronology_rows),
            "note": "Held-out candidates are the chronologically latest 24 rated films; equal timestamps at the evidence/candidate boundary are recorded as ties, not hidden.",
        },
        "notes": [
            "Candidates are chronologically after evidence except for honestly recorded equal-timestamp boundary ties.",
            "MovieLens pipe-delimited genres are used consistently; heterogeneous paper Genre strings are not parsed for features.",
            "Benchmark group labels are feature metadata only and are excluded from prompts and public artifacts.",
            "Evidence is capped at the most recent 24 earlier ratings for prompt size; n_evidence_total records the full earlier count.",
        ],
    }
    return {"cases": cases, "feature_spec": feature_spec}, audit
