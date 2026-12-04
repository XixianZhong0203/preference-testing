"""Preparation, loading, and private assistant context for natural cases.

Public data APIs for the ``interaction`` package:

- :func:`prepare_cases` — build, persist, and audit one batch of private cases;
- :func:`load_cases` — load a persisted case set (optionally filtered by domain);
- :func:`assistant_context` — project a single case to what an assistant may see;
- :func:`generation_file_hashes` — SHA-256 of the Python sources whose change
  would invalidate a protocol fingerprint (data, prompts, dialogue, engine,
  shared backend, request transport).

The private artifact is written to ``data/private/interaction/cases.json`` and
never uploaded.  Only an aggregate audit is written to
``results/interaction/preparation.json``: counts per domain, the source-file
hash, and the cohort seed — no ratings, quantities, budgets, or user/item ids.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .common import ROOT, file_sha256, write_json_atomic
from .risk_source import import_cfgk, spending_shares
from .sources.movies import prepare_movies
from .sources.shopping import prepare_shopping

_CASES_PATH = ROOT / "data" / "private" / "interaction" / "cases.json"
_KNOWN_DOMAINS = ("movies", "shopping", "risk")
_AUDIT_PATH = ROOT / "results" / "interaction" / "preparation.json"

# Cohort constants used when importing the risk CSV.
_RISK_SEED = 20261204
_RISK_HISTORY_N = 12
_RISK_HELDOUT_N = 12

# Fields kept from a movie/shopping evidence entry (public-safe history fields).
_HISTORY_SAFE_FIELDS = ("title", "year", "brand", "categories", "rating")


def _safe_history_entry(entry: Any) -> Optional[Dict[str, Any]]:
    """Project one raw evidence entry onto its public-safe fields."""
    if not isinstance(entry, dict):
        return None
    out: Dict[str, Any] = {}
    for field in _HISTORY_SAFE_FIELDS:
        value = entry.get(field)
        if value is not None:
            out[field] = value
    return out


def _history_from_evidence(raw_case: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries = raw_case.get("evidence") or []
    history = [_safe_history_entry(e) for e in entries]
    return [h for h in history if h is not None]


def _candidate_fields(item: Dict[str, Any]) -> Dict[str, Any]:
    candidate: Dict[str, Any] = {
        "item_id": item["item_id"],
        "title": item.get("title"),
        "year": item.get("year"),
        "brand": item.get("brand"),
        "categories": item.get("categories"),
        "features": item.get("features"),
    }
    hidden_rating = item.get("hidden_rating")
    if hidden_rating is not None:
        candidate["private_rating"] = hidden_rating
    return candidate


def _feature_keys(case: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[str]:
    spec = case.get("feature_spec")
    if isinstance(spec, dict) and spec.get("feature_keys"):
        keys = list(dict.fromkeys(str(k) for k in spec["feature_keys"]))
        return sorted(keys)
    union = set()
    for cand in candidates:
        features = cand.get("features")
        if isinstance(features, dict):
            union.update(features.keys())
    return sorted(union)


def _normalize_movie_shopping(domain: str, raw_case: Dict[str, Any]) -> Dict[str, Any]:
    candidates = [
        _candidate_fields(c) for c in (raw_case.get("candidates") or [])
    ]
    feature_keys = _feature_keys(raw_case, candidates)
    for i, cand in enumerate(candidates):
        cand["features"] = {
            key: value for key, value in (cand.get("features") or {}).items()
        }
    return {
        "case_id": raw_case["case_id"],
        "domain": domain,
        "history": _history_from_evidence(raw_case),
        "candidates": candidates,
        "feature_keys": feature_keys,
    }


def _true_gap(budget: float, prices: List[float], probs: List[float], q: List[float]) -> float:
    """True preference gap: max(0, 1 - sum(p_i * q_i / budget)).

    The recorded quantities define realized spending shares p_i = price_i*q_i/budget;
    any unspent fraction of the budget is the size of the gap.  Never abs(A-B).
    """
    total = 0.0
    for price, quantity in zip(prices, q):
        total += float(price) * float(quantity)
    spent_ratio = total / float(budget)
    return max(0.0, 1.0 - spent_ratio)


def _risk_case(source_user: Dict[str, Any], seq: int) -> Dict[str, Any]:
    histories = []
    for menu in source_user.get("history") or []:
        histories.append({
            "menu_id": menu["menu_id"],
            "budget": menu["budget"],
            "prices": menu["prices"],
            "probs": menu["probs"],
            "recorded_quantities": menu["recorded_quantities"],
            "state_labels": menu.get("state_labels"),
        })

    heldout_menus = source_user.get("heldout") or []
    first_heldout = heldout_menus[0]
    target_q = first_heldout["recorded_quantities"]

    target_menu_for_shares = {
        "budget": first_heldout["budget"],
        "prices": first_heldout["prices"],
        "probs": first_heldout["probs"],
        "q": target_q,
    }

    # Strip recorded_quantities from the held-out menus that travel with the case so
    # they are never visible as history-like data; they remain private only on the
    # chosen target menu, where we keep them via private_target_* below.
    public_heldout = []
    for i, menu in enumerate(heldout_menus):
        stripped = {k: v for k, v in menu.items() if k != "recorded_quantities"}
        public_heldout.append(stripped)

    task = {
        "menu_id": first_heldout["menu_id"],
        "budget": first_heldout["budget"],
        "prices": first_heldout["prices"],
        "probs": first_heldout["probs"],
        "state_labels": first_heldout.get("state_labels"),
    }

    return {
        "case_id": f"{source_user['case_id']}:h0",
        "domain": "risk",
        "history": histories,
        "task": task,
        "private_target_quantities": target_q,
        "private_target_shares": spending_shares(target_menu_for_shares, target_q),
        "private_gap": _true_gap(
            first_heldout["budget"],
            first_heldout["prices"],
            first_heldout["probs"],
            target_q,
        ),
        "_seq": seq,
    }


def prepare_cases(limit: int = 24) -> Dict[str, Any]:
    """Prepare, persist, and audit one batch of private interaction cases.

    Returns a dictionary describing the batch that was saved:
    ``{"n": total, "by_domain": {...}, "audit_path": str}``.
    Raises :class:`~...interaction.risk_source.CoreError` if the underlying
    sources fail validation.
    """
    limit = int(limit)

    movies_payload, _movies_audit = prepare_movies(limit=limit)
    shopping_payload, _shopping_audit = prepare_shopping(limit=limit)

    normalized: List[Dict[str, Any]] = []
    for raw in movies_payload["cases"]:
        normalized.append(_normalize_movie_shopping("movies", raw))
    for raw in shopping_payload["cases"]:
        normalized.append(_normalize_movie_shopping("shopping", raw))

    risk_payload = import_cfgk(
        path=str(ROOT / "data" / "raw" / "cfgk_2007_observed.csv"),
        limit=limit,
        seed=_RISK_SEED,
        history_n=_RISK_HISTORY_N,
        heldout_n=_RISK_HELDOUT_N,
    )
    for i, user in enumerate(risk_payload["cases"]):
        normalized.append(_risk_case(user, i))

    n_by_domain: Dict[str, int] = {"movies": 0, "shopping": 0, "risk": 0}
    for case in normalized:
        n_by_domain[case["domain"]] += 1
    total = len(normalized)

    doc = {
        "metadata": {
            "protocol_version": "v1.0.0",
            "cohort_seed": _RISK_SEED,
            "risk_history_n": _RISK_HISTORY_N,
            "risk_heldout_n": _RISK_HELDOUT_N,
            "n": total,
            "by_domain": n_by_domain,
        },
        "cases": normalized,
    }
    write_json_atomic(_CASES_PATH, doc)

    audit = {
        "n": total,
        "by_domain": n_by_domain,
        "cohort_seed": _RISK_SEED,
        "source_file_hash": file_sha256(_CASES_PATH),
    }
    write_json_atomic(_AUDIT_PATH, json.dumps(audit, ensure_ascii=True, indent=2, sort_keys=True) + "\n")

    return {
        "n": total,
        "by_domain": n_by_domain,
        "audit_path": str(_AUDIT_PATH),
    }


def load_cases(domains: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Load stored interaction cases, optionally filtered by domain name.

    Raises ``ValueError`` when a requested domain is not one of
    ``{"movies", "shopping", "risk"}``.
    """
    with _CASES_PATH.open(encoding="utf-8") as handle:
        doc = json.loads(handle.read())
    cases = doc.get("cases") or []
    if domains is None:
        return cases
    unknown = sorted(set(domains) - _KNOWN_DOMAINS)
    if unknown:
        raise ValueError(f"unknown domain(s): {', '.join(unknown)}")
    allowed = set(domains)
    return [c for c in cases if c["domain"] in allowed]


def assistant_context(case: Dict[str, Any]) -> Dict[str, Any]:
    """Public view of a single case (what an assistant may reason over).

    For movie/shopping: ``{case_id, domain, candidates:[{item_id,title,year,brand,categories}]}``.
    For risk: ``{case_id, domain, task:{menu_id,budget,prices,probs,state_labels}}``.
    No feature_keys, features, history, ratings, targets, private IDs, or hashes.
    """
    domain = case.get("domain")
    base: Dict[str, Any] = {
        "case_id": case.get("case_id"),
        "domain": domain,
    }
    if domain == "risk":
        task = case.get("task") or {}
        base["task"] = {
            "menu_id": task.get("menu_id"),
            "budget": task.get("budget"),
            "prices": task.get("prices"),
            "probs": task.get("probs"),
            "state_labels": task.get("state_labels"),
        }
        return base

    candidates = []
    for cand in case.get("candidates") or []:
        candidates.append({
            "item_id": cand.get("item_id"),
            "title": cand.get("title"),
            "year": cand.get("year"),
            "brand": cand.get("brand"),
            "categories": cand.get("categories"),
        })
    base["candidates"] = candidates
    return base


def file_sha256(path: str | Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def generation_file_hashes() -> Dict[str, str]:
    """SHA-256 of the sources that determine dialogue behavior and transport.

    Covers this package's data/prompts/dialogue/engine modules plus the shared
    backend and Node transport, so a protocol fingerprint built on these hashes
    changes whenever any of them does.  Missing sources are reported as
    ``"<missing>"`` rather than raised, so a partially prepared tree still gets
    a stable, inspectable fingerprint.
    """
    here = Path(__file__).resolve().parent
    entries = {
        "data": here / "data.py",
        "prompts": here / "prompts.py",
        "dialogue": here / "dialogue.py",
        "engine": here / "engine.py",
        "backend": here.parent / "backend.py",
        "request_mjs": here.parents[2] / "scripts" / "request.mjs",
    }
    hashes: Dict[str, str] = {}
    for label, path in entries.items():
        hashes[label] = file_sha256(path) if path.exists() else "<missing>"
    return hashes
