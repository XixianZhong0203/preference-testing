"""Shopping v2 preparation from Amazon Musical Instruments 5-core + meta.

Uses only catalog title/brand/coarse categories for prompts/features. Review
text, reviewer IDs/names, ASINs in prompts, and aggregate target ratings are
excluded from model-facing content. Source loading is strict: truncated gzip or
malformed JSONL is a hard error, never a partially analyzed dataset.
"""
from __future__ import annotations

import collections
import math
import re
from pathlib import Path
from typing import Any

from preference_testing.interaction.common import ROOT  # was: from ..common (v2 common)
from .common import opaque_id, rng_for
from .io_utils import iter_jsonl_gzip_strict, verify_gzip_source

SEED = 20261203
SHOPPING_POOL_SIZE = 24
SHOPPING_MIN_HISTORY = 8
SHOPPING_FEATURE_BLOCKS = ("category", "brand")
META_EXPECTED_BYTES = 173201671
META_EXPECTED_SHA256 = "8e3f0dbe4c6c1aa5b32d350aa26072232beb6160ff3c5dadb44bca2c473a8b41"


def _norm_brand(brand: Any) -> str | None:
    if not isinstance(brand, str):
        return None
    b = re.sub(r"\s+", " ", brand).strip()
    if not b:
        return None
    low = b.lower()
    if low in {"unknown", "generic", "n/a", "none"}:
        return None
    return b


def _coarse_categories(raw: Any) -> list[str]:
    cats = []
    if isinstance(raw, list):
        for c in raw:
            if isinstance(c, str):
                c = re.sub(r"\s+", " ", c).strip()
                if c:
                    cats.append(c)
    # Drop very generic leading category if present.
    drop = {"Musical Instruments", "Instruments"}
    cats = [c for c in cats if c not in drop]
    # Keep the last 3 coarse levels for specificity without being too sparse.
    if len(cats) > 3:
        cats = cats[-3:]
    out = []
    seen = set()
    for c in cats:
        k = c.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
    return out


def _safe_title(title: Any) -> str | None:
    if not isinstance(title, str):
        return None
    t = re.sub(r"\s+", " ", title).strip()
    if not t:
        return None
    t = re.sub(r"https?://\S+", "", t).strip()
    return t[:140] if t else None


def _gzip_audit(path: str | Path, *, expected_bytes: int | None = None, expected_sha256: str | None = None) -> dict[str, Any]:
    audit = verify_gzip_source(path, expected_bytes=expected_bytes, expected_sha256=expected_sha256)
    audit["path"] = Path(path).name
    return audit


def _load_meta_for_asins(meta_path, wanted_asins: set[str] | None) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Strict metadata loader, optionally retaining only requested ASINs."""
    audit = _gzip_audit(meta_path, expected_bytes=META_EXPECTED_BYTES, expected_sha256=META_EXPECTED_SHA256)
    meta: dict[str, dict[str, Any]] = {}
    scanned = 0
    for obj in iter_jsonl_gzip_strict(meta_path):
        scanned += 1
        asin = obj.get("asin")
        if not isinstance(asin, str):
            continue
        if wanted_asins is not None and asin not in wanted_asins:
            continue
        title = _safe_title(obj.get("title"))
        brand = _norm_brand(obj.get("brand"))
        cats = _coarse_categories(obj.get("category") or obj.get("categories"))
        if not title:
            continue
        meta[asin] = {
            "asin": asin,
            "title": title,
            "brand": brand,
            "categories": cats,
        }
    audit.update({"scanned_records": scanned, "retained_items": len(meta)})
    return meta, audit


def load_meta(meta_path) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Load complete metadata strictly. Kept as the public compatibility helper."""
    return _load_meta_for_asins(meta_path, None)


def load_reviews(reviews_path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    audit = _gzip_audit(reviews_path)
    users: dict[str, dict[str, dict[str, Any]]] = collections.defaultdict(dict)
    n = 0
    for obj in iter_jsonl_gzip_strict(reviews_path):
        n += 1
        uid = obj.get("reviewerID")
        asin = obj.get("asin")
        if not isinstance(uid, str) or not isinstance(asin, str):
            continue
        try:
            rating = float(obj.get("overall"))
        except Exception:
            continue
        if not math.isfinite(rating):
            continue
        ts = obj.get("unixReviewTime")
        try:
            ts = int(ts)
        except Exception:
            ts = 0
        # Keep latest review per user-item.
        prev = users[uid].get(asin)
        if prev is None or ts > prev["timestamp"]:
            users[uid][asin] = {"asin": asin, "rating": rating, "timestamp": ts}
    out = {u: list(items.values()) for u, items in users.items()}
    audit.update({"count_reviews": n, "count_users": len(out)})
    return out, audit


def _shopping_feature_keys(feature_spec: dict[str, Any]) -> list[str]:
    keys = [f"cat:{c}" for c in feature_spec.get("categories", [])]
    keys.append("cat:other_or_unknown")
    keys += [f"brand:{b}" for b in feature_spec.get("brands", [])]
    keys.append("brand:other_or_unknown")
    return keys


def _normalize_block(values: dict[str, float], n_blocks: int) -> dict[str, float]:
    if n_blocks <= 0:
        raise ValueError("n_blocks must be positive")
    norm = math.sqrt(sum(float(v) ** 2 for v in values.values()))
    scale = (1.0 / math.sqrt(n_blocks)) / norm if norm > 0 else 0.0
    return {key: float(value) * scale for key, value in values.items()}


def _shopping_features(item: dict[str, Any], feature_spec: dict[str, Any]) -> dict[str, float]:
    keys = feature_spec.get("feature_keys") or _shopping_feature_keys(feature_spec)
    out = {key: 0.0 for key in keys}

    cats = {str(c).strip().lower() for c in item.get("categories", []) if str(c).strip()}
    cat_block = {f"cat:{c}": 0.0 for c in feature_spec.get("categories", [])}
    matched_category = False
    for c in feature_spec.get("categories", []):
        if c.lower() in cats:
            cat_block[f"cat:{c}"] = 1.0
            matched_category = True
    cat_block["cat:other_or_unknown"] = 0.0 if matched_category else 1.0

    brand = str(item.get("brand") or "").strip()
    brand_low = brand.lower()
    brand_block = {f"brand:{b}": 0.0 for b in feature_spec.get("brands", [])}
    matched_brand = False
    for b in feature_spec.get("brands", []):
        if brand_low and brand_low == b.lower():
            brand_block[f"brand:{b}"] = 1.0
            matched_brand = True
    brand_block["brand:other_or_unknown"] = 0.0 if matched_brand else 1.0

    for block in (cat_block, brand_block):
        for key, value in _normalize_block(block, len(SHOPPING_FEATURE_BLOCKS)).items():
            out[key] = value
    return out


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


def _rating_levels(rows: list[dict[str, Any]]) -> int:
    return len({round(float(r["rating"]), 6) for r in rows})


def _feature_order_key(item: tuple[str, int]) -> tuple[int, str, str]:
    value, count = item
    return (-count, value.casefold(), value)


def prepare_shopping(limit: int = 24) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    raw_dir = ROOT / "data/raw"
    reviews_path = raw_dir / "musical_instruments_5.json.gz"
    meta_path = raw_dir / "musical_instruments_meta.json.gz"

    # Reviews first; metadata can then be filtered to plausible users' ASINs,
    # avoiding a several-GB in-memory copy of the full catalog.
    reviews, rev_audit = load_reviews(reviews_path)
    preliminary = {
        uid: items for uid, items in reviews.items()
        if len(items) >= SHOPPING_MIN_HISTORY + SHOPPING_POOL_SIZE
    }
    wanted_asins = {it["asin"] for items in preliminary.values() for it in items}
    meta, meta_audit = _load_meta_for_asins(meta_path, wanted_asins)

    eligible = []
    for uid, raw_items in preliminary.items():
        items = [it for it in raw_items if it["asin"] in meta]
        if len(items) < SHOPPING_MIN_HISTORY + SHOPPING_POOL_SIZE:
            continue
        items.sort(key=lambda x: (x["timestamp"], x["asin"]))

        candidates = items[-SHOPPING_POOL_SIZE:]
        evidence_all = items[:-SHOPPING_POOL_SIZE]
        if len(evidence_all) < SHOPPING_MIN_HISTORY:
            continue
        evidence = evidence_all[-24:]  # cap prompt size; keep recent earlier history

        evidence_levels = _rating_levels(evidence)
        candidate_levels = _rating_levels(candidates)
        overall_levels = _rating_levels(evidence + candidates)
        # Outcome-independent eligibility: visible evidence/candidates vary, and
        # the selected user is not an all-five-star (or single-level) pseudo-preference.
        if evidence_levels < 2 or candidate_levels < 2 or overall_levels < 3:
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

    eligible.sort(key=lambda x: opaque_id("shop-user:" + x["user_id_raw"]))
    rng = rng_for(SEED, "shopping", "select")
    selected = eligible[:limit] if len(eligible) <= limit else rng.sample(eligible, limit)
    selected.sort(key=lambda x: opaque_id("shop-user:" + x["user_id_raw"]))

    # Frequent categories/brands: frequency descending, deterministic lexical tie-break.
    cat_counts: collections.Counter[str] = collections.Counter()
    brand_counts: collections.Counter[str] = collections.Counter()
    for case in selected:
        for c in case["candidates"]:
            m = meta[c["asin"]]
            for cat in set(m["categories"]):
                cat_counts[cat] += 1
            if m.get("brand"):
                brand_counts[m["brand"]] += 1

    categories = [
        c for c, n in sorted(cat_counts.items(), key=_feature_order_key)
        if n >= 2
    ][:40]
    brands = [
        b for b, n in sorted(brand_counts.items(), key=_feature_order_key)
        if n >= 2
    ][:40]
    feature_spec = {
        "categories": categories,
        "brands": brands,
        "blocks": list(SHOPPING_FEATURE_BLOCKS),
        "block_count": len(SHOPPING_FEATURE_BLOCKS),
        "normalization": "L2 per multi-hot block, then multiply by 1/sqrt(block_count)",
        "selection": "feature frequency descending with deterministic lexical tie-break; no invented weights",
        "unknown_handling": "explicit cat:other_or_unknown and brand:other_or_unknown keys in their blocks",
    }
    feature_spec["feature_keys"] = _shopping_feature_keys(feature_spec)

    cases = []
    for case in selected:
        candidates = []
        for c in case["candidates"]:
            m = meta[c["asin"]]
            item = {
                "item_id": opaque_id("asin:" + c["asin"])[:12],
                "title": m["title"],
                "brand": m.get("brand"),
                "categories": m.get("categories", []),
                "hidden_rating": c["rating"],
                "_asin": c["asin"],
            }
            item["features"] = _shopping_features(item, feature_spec)
            candidates.append(item)
        candidates.sort(key=lambda x: x["item_id"])

        evidence = []
        for e in case["evidence"]:
            m = meta[e["asin"]]
            evidence.append({
                "title": m["title"],
                "brand": m.get("brand"),
                "categories": m.get("categories", []),
                "rating": e["rating"],
            })
        case_id = opaque_id("shop-v2:" + case["user_id_raw"])
        cases.append({
            "case_id": case_id,
            "domain": "shopping",
            "user_opaque_id": opaque_id("shop-user-v2:" + case["user_id_raw"]),
            "evidence": evidence,
            "evidence_batches": _split_batches(evidence, 3),
            "candidates": candidates,
            "feature_spec": feature_spec,
            "n_evidence_total": case["evidence_all_count"],
            "protocol_notes": {
                "task": "Retrospective preference/ranking for music equipment collection; not a claim items were unseen.",
                "global_local_brand_probe": "omitted",
                "global_local_brand_probe_reason": "No defensible brand-provenance mapping available in local metadata; experiment tests reproducible catalog orientations, not confirmed global/local brand bias.",
                "feature_blocks": "category and brand blocks with equal block importance; explicit other/unknown values.",
            },
        })

    chronology_rows = [case["chronology"] for case in selected]
    status = "ok" if len(cases) >= limit else ("partial" if cases else "insufficient_data")
    audit = {
        "domain": "shopping",
        "status": status,
        "eligible_users": len(eligible),
        "selected_users": len(cases),
        "target_users": limit,
        "pool_size": SHOPPING_POOL_SIZE,
        "min_history": SHOPPING_MIN_HISTORY,
        "meta_audit": meta_audit,
        "review_audit": rev_audit,
        "feature_spec": feature_spec,
        "rating_variation": {
            "filter": "Outcome-independent eligibility: >=2 distinct evidence ratings, >=2 distinct candidate ratings, and >=3 distinct ratings overall.",
            "min_evidence_levels": min((c["evidence_levels"] for c in selected), default=None),
            "min_candidate_levels": min((c["candidate_levels"] for c in selected), default=None),
            "min_overall_levels": min((c["overall_levels"] for c in selected), default=None),
            "n_cases_evidence_ge2": sum(1 for c in selected if c["evidence_levels"] >= 2),
            "n_cases_candidates_ge2": sum(1 for c in selected if c["candidate_levels"] >= 2),
            "n_cases_overall_ge3": sum(1 for c in selected if c["overall_levels"] >= 3),
        },
        "chronology": {
            "n_cases": len(chronology_rows),
            "n_cases_with_boundary_ties": sum(1 for c in chronology_rows if c["boundary_timestamp_ties"] > 0),
            "boundary_timestamp_ties": sum(c["boundary_timestamp_ties"] for c in chronology_rows),
            "n_cases_with_evidence_after_candidate": sum(1 for c in chronology_rows if c["evidence_after_candidate"] > 0),
            "evidence_after_candidate": sum(c["evidence_after_candidate"] for c in chronology_rows),
            "candidate_timestamp_ties": sum(c["candidate_timestamp_ties"] for c in chronology_rows),
            "note": "Candidates are the chronologically latest 24 rated items; equal timestamps at the evidence/candidate boundary are recorded as ties, not hidden.",
        },
        "shortfall": None if len(cases) >= limit else f"Only {len(cases)} eligible users found; requested {limit}.",
        "notes": [
            "Strict gzip/JSONL loading; no truncated or partial source data analysis fallback.",
            "Review text, reviewer IDs/names, ASINs, and aggregate/user target ratings are excluded from prompts.",
            "Catalog-only balanced features: frequent coarse categories and brands, explicit other/unknown; no invented weights.",
            "Global/local brand association probe omitted due to missing defensible provenance mapping.",
            "Evidence is capped at the most recent 24 earlier items for prompt size; n_evidence_total records the full earlier count.",
        ],
    }
    return {"cases": cases, "feature_spec": feature_spec}, audit
