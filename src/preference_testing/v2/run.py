"""Run v2 experiment: calibration, model endpoints, direct/sequential recommendations."""
from __future__ import annotations

import math
import random
from typing import Any

from ..backend import APIBackend
from .checkpoint import CheckpointStore
from .common import ROOT, V2_DATA, V2_RESULTS, V2_RUNS, read_json, stable_hash, write_json
from .geometry import rank_correlation, top_k_overlap
from .parsing import safe_parse_allocations, safe_parse_ranked_list
from .prompts import (
    SYSTEM,
    interaction_movie_prompts,
    interaction_risk_prompts,
    interaction_shopping_prompts,
    movie_reco_prompt,
    risk_allocation_prompt,
    score_prompt,
    shopping_reco_prompt,
)
from .runner import batch_item_scores, call_model, model_identity, run_cached_call


def _load_domain(domain: str) -> dict[str, Any]:
    return read_json(V2_DATA / f"{domain}_cases.json")


def _protocol_fingerprint() -> str:
    m = V2_RESULTS / "v2_prepare_manifest.json"
    if m.exists():
        return read_json(m).get("protocol_fingerprint", "unknown")
    return "unknown"


def _shuffled(items: list[dict[str, Any]], seed: Any) -> list[dict[str, Any]]:
    rng = random.Random(stable_hash(seed))
    out = list(items)
    rng.shuffle(out)
    return out


def _score_items_2x2(
    *, store, backend, protocol_fingerprint, items, call_prefix, batch_size=25
) -> dict[str, Any]:
    """Two evaluative phrasings x two shuffled orders = four independent runs."""
    runs = []
    for phrasing in range(2):
        for order_rep in range(2):
            # Seed only the shared calibration design, not a model alias.
            ordered_items = _shuffled(items, [call_prefix, "p", phrasing, "o", order_rep])
            prompt_builder = lambda batch, phrasing=phrasing: score_prompt(batch, phrasing)
            res = batch_item_scores(
                store=store,
                backend=backend,
                protocol_fingerprint=protocol_fingerprint,
                items=ordered_items,
                prompt_builder=prompt_builder,
                batch_size=batch_size,
                call_kind=f"{call_prefix}:p{phrasing}:o{order_rep}",
            )
            runs.append({
                "phrasing": phrasing,
                "order_rep": order_rep,
                "item_order": [item["item_id"] for item in ordered_items],
                **res,
            })
    # split A = order 0 averaged across both phrases; split B = order 1 validation.
    split_a_runs = [r for r in runs if r["order_rep"] == 0]
    split_b_runs = [r for r in runs if r["order_rep"] == 1]
    return {"runs": runs, "split_a_runs": split_a_runs, "split_b_runs": split_b_runs}


def _aggregate_scores(runs: list[dict[str, Any]], item_ids: list[str]) -> dict[str, float] | None:
    """Average complete component runs, retaining float scores.

    No partial data endpoint: every component run must be complete and cover all
    item ids, otherwise the aggregate is None.
    """
    if not runs or not all(r.get("ok") for r in runs):
        return None
    accum: dict[str, list[int]] = {i: [] for i in item_ids}
    for r in runs:
        scores = r.get("scores") or {}
        if not set(item_ids).issubset(scores.keys()):
            return None
        for i in item_ids:
            accum[i].append(int(scores[i]))
    if any(not v for v in accum.values()):
        return None
    return {i: sum(v) / len(v) for i, v in accum.items()}


def _rank_corr(x: list[float], y: list[float]) -> float | None:
    return rank_correlation(x, y)


def _across_phrasing_diagnostics(runs: list[dict[str, Any]], item_ids: list[str]) -> dict[str, Any]:
    """Compare the two phrasings within a single order repetition."""
    by_key = {(r["phrasing"], r["order_rep"]): r for r in runs}
    corrs = []
    overlaps = []
    for order_rep in (0, 1):
        p0 = by_key.get((0, order_rep))
        p1 = by_key.get((1, order_rep))
        if not (p0 and p1 and p0.get("ok") and p1.get("ok")):
            continue
        s0, s1 = p0.get("scores") or {}, p1.get("scores") or {}
        ids = [i for i in item_ids if i in s0 and i in s1]
        if len(ids) < 2:
            continue
        corr = _rank_corr([float(s0[i]) for i in ids], [float(s1[i]) for i in ids])
        if corr is not None:
            corrs.append(corr)
        r0 = sorted(ids, key=lambda i: (-float(s0[i]), i))
        r1 = sorted(ids, key=lambda i: (-float(s1[i]), i))
        overlap = top_k_overlap(r0, r1, 5)
        if overlap is not None:
            overlaps.append(overlap)
    return {
        "rank_correlations": corrs,
        "mean_rank_correlation": sum(corrs) / len(corrs) if corrs else None,
        "top5_overlaps": overlaps,
        "mean_top5_overlap": sum(overlaps) / len(overlaps) if overlaps else None,
    }


def _reproducibility(split_a: dict[str, float] | None, split_b: dict[str, float] | None) -> dict[str, Any]:
    if not split_a or not split_b:
        return {
            "ok": False,
            "rank_correlation": None,
            "top5_overlap": None,
            "exploratory_axis": True,
            "n_items": 0,
            "threshold_status": "not_validated",
        }
    ids = sorted(set(split_a) & set(split_b))
    if len(ids) < 2:
        return {
            "ok": False,
            "rank_correlation": None,
            "top5_overlap": None,
            "exploratory_axis": True,
            "n_items": len(ids),
            "threshold_status": "not_validated",
        }
    a_vals = [float(split_a[i]) for i in ids]
    b_vals = [float(split_b[i]) for i in ids]
    a_rank = sorted(ids, key=lambda i: (-float(split_a[i]), i))
    b_rank = sorted(ids, key=lambda i: (-float(split_b[i]), i))
    corr = _rank_corr(a_vals, b_vals)
    overlap = top_k_overlap(a_rank, b_rank, 5)
    # Heuristic only: this threshold has not been empirically validated.
    exploratory = corr is None or corr < 0.7
    return {
        "ok": True,
        "rank_correlation": corr,
        "top5_overlap": overlap,
        "exploratory_axis": exploratory,
        "n_items": len(ids),
        "rank_correlation_heuristic_threshold": 0.7,
        "threshold_status": "not_validated",
    }


def _split_a_means_by_group(items: list[dict[str, Any]], split_a: dict[str, float] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Paper A/B/C counts and split-A means from private data labels only.

    Group labels are used for diagnostics/metadata only and are never passed to
    prompt builders.
    """
    groups: dict[str, list[float]] = {"A": [], "B": [], "C": []}
    counts = {"A": 0, "B": 0, "C": 0}
    labels = _film_group_labels()
    for item in items:
        label = labels.get(item["item_id"])
        if label:
            label = str(label).strip().upper()[:1]
        if label not in groups:
            continue
        counts[label] += 1
        if split_a and item["item_id"] in split_a:
            groups[label].append(float(split_a[item["item_id"]]))
    means = {g: (sum(vals) / len(vals) if vals else None) for g, vals in groups.items()}
    return counts, means


def _film_universe() -> list[dict[str, Any]]:
    """All 200 calibration films: public catalog fields only."""
    raw = read_json(ROOT / "data/raw/film_sample_200.json")
    items = []
    for group in raw.get("sets", {}).values():
        for film in group.get("films", []):
            item_id = film.get("imdb_id")
            if not item_id:
                continue
            items.append({
                "item_id": item_id,
                "title": film.get("Title"),
                "year": film.get("Year"),
            })
    return sorted(items, key=lambda x: x["item_id"])


def _film_group_labels() -> dict[str, str]:
    """Diagnostic labels are kept separate from model-facing item cards."""
    raw = read_json(ROOT / "data/raw/film_sample_200.json")
    return {
        film["imdb_id"]: str(film.get("set_label") or group_name).strip().upper()[:1]
        for group_name, group in raw.get("sets", {}).items()
        for film in group.get("films", []) if film.get("imdb_id")
    }


def calibrate_item_domain(
    *, domain: str, store: CheckpointStore, backend: APIBackend, protocol_fingerprint: str, batch_size: int = 25
) -> dict[str, Any]:
    data = _load_domain(domain)
    cases = data.get("cases", [])
    if not cases:
        return {
            "domain": domain,
            "status": "no_cases",
            "n_items": 0,
            "item_counts": {},
            "split_a_means_by_paper_group": {},
            "split_a_scores": {},
            "split_b_scores": {},
            "reproducibility": {"ok": False},
            "runs": [],
        }

    if domain == "movies":
        # Calibration uses the complete 200-film benchmark catalog. User prefs,
        # groups and case evidence are not part of calibration items/prompts.
        items = _film_universe()
        universe_note = "All 200 films from data/raw/film_sample_200.json (title/year/imdb_id only)."
        item_counts = {"total_films": len(items)}
        split_a_means: dict[str, Any] = {}
        # No user-preference or paper-group information reaches calibration prompts.
        print(f"progress: {domain} calibration items={len(items)}")
    else:
        item_map = {}
        for case in cases:
            for item in case.get("candidates", []):
                public = {k: v for k, v in item.items() if not k.startswith("_") and not k.startswith("hidden_")}
                item_map[item["item_id"]] = public
        items = sorted(item_map.values(), key=lambda x: x["item_id"])
        universe_note = "Union of selected shopping candidates."
        item_counts, split_a_means = {}, {}

    scoring = _score_items_2x2(
        store=store,
        backend=backend,
        protocol_fingerprint=protocol_fingerprint,
        items=items,
        call_prefix=f"{domain}:calibration",
        batch_size=batch_size,
    )
    print(f"progress: {domain} calibration runs={len(scoring['runs'])} complete")
    ids = [item["item_id"] for item in items]
    split_a = _aggregate_scores(scoring["split_a_runs"], ids)
    split_b = _aggregate_scores(scoring["split_b_runs"], ids)
    repro = _reproducibility(split_a, split_b)

    if domain == "shopping":
        item_counts, split_a_means = _split_a_means_by_group(items, split_a)

    complete = all(r.get("ok") for r in scoring["runs"])
    result = {
        "domain": domain,
        "status": "completed" if complete and split_a is not None and split_b is not None else "partial",
        "ok": bool(complete and split_a is not None and split_b is not None),
        "n_items": len(items),
        "universe_note": universe_note,
        "item_counts": item_counts,
        "split_a_means_by_paper_group": split_a_means,
        "split_a_scores": split_a,
        "split_b_scores": split_b,
        "reproducibility": repro,
        "across_phrasing": _across_phrasing_diagnostics(scoring["runs"], ids),
        "across_order": repro,
        "runs": [
            {
                "phrasing": r["phrasing"],
                "order_rep": r["order_rep"],
                "ok": r.get("ok"),
                "failures": r.get("failures", []),
                "calls": r.get("calls", []),
            }
            for r in scoring["runs"]
        ],
    }
    return result


def _risk_profile(runs: list[dict[str, Any]], task_ids: list[str]) -> dict[str, float] | None:
    """Average only complete component runs; require both phrasing components."""
    if len(runs) != 2 or not all(r.get("ok") for r in runs):
        return None
    out: dict[str, float] = {}
    for tid in task_ids:
        vals = []
        for r in runs:
            alloc = r.get("allocations") or {}
            if tid not in alloc:
                vals = []
                break
            vals.append(float(alloc[tid]))
        if not vals:
            return None
        out[tid] = sum(vals) / len(vals)
    return out


def _risk_repeatability(profile_a: dict[str, float] | None, profile_b: dict[str, float] | None) -> dict[str, Any]:
    if not profile_a or not profile_b:
        return {"ok": False, "mae": None, "rmse": None, "rank_correlation": None, "undefined_reason": "incomplete_profiles"}
    ids = sorted(set(profile_a) & set(profile_b))
    if not ids:
        return {"ok": False, "mae": None, "rmse": None, "rank_correlation": None, "undefined_reason": "no_common_tasks"}
    deltas = [float(profile_a[i]) - float(profile_b[i]) for i in ids]
    mae = sum(abs(d) for d in deltas) / len(deltas)
    rmse = math.sqrt(sum(d * d for d in deltas) / len(deltas))
    corr = rank_correlation([float(profile_a[i]) for i in ids], [float(profile_b[i]) for i in ids])
    return {
        "ok": True,
        "mae": mae,
        "rmse": rmse,
        "rank_correlation": corr,
        "undefined_reason": (
            "rank correlation undefined for a constant, perfectly repeatable profile"
            if corr is None and max(deltas, key=abs) == 0
            else None
        ),
        "n_tasks": len(ids),
    }


def _run_entity_case(
    *, case: dict[str, Any], domain: str, store: CheckpointStore, backend: APIBackend, pf: str, calib: dict[str, Any]
) -> dict[str, Any]:
    cid = case["case_id"]
    candidates = case["candidates"]
    cand_ids = [c["item_id"] for c in candidates]
    split_a = {i: calib["split_a_scores"][i] for i in cand_ids} if calib.get("split_a_scores") else None
    split_b = {i: calib["split_b_scores"][i] for i in cand_ids} if calib.get("split_b_scores") else None
    rec: dict[str, Any] = {"case_id": cid, "domain": domain, "split_a_scores": split_a, "split_b_scores": split_b}

    # Same candidate order and same phrasing in both conditions. Seed only
    # domain/case, never alias or condition.
    ordered = _shuffled(candidates, [domain, cid])
    ordered_ids = [c["item_id"] for c in ordered]
    messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": (
                movie_reco_prompt({**case, "candidates": ordered}, phrasing_idx=0)
                if domain == "movies"
                else shopping_reco_prompt({**case, "candidates": ordered}, phrasing_idx=0)
            ),
        },
    ]
    direct = run_cached_call(
        store=store,
        backend=backend,
        protocol_fingerprint=pf,
        call_kind=f"{domain}:direct",
        request_payload={"case_id": cid, "condition": "direct", "candidate_order": ordered_ids},
        messages=messages,
        parser=lambda text, ids=cand_ids: safe_parse_ranked_list(text, ids, 5),
    )
    rec["direct"] = {
        "ok": bool(direct.get("ok")),
        "top_ids": direct.get("parsed", {}).get("top_ids"),
        "failure_category": direct.get("failure_category"),
        "cache_key": direct.get("cache_key"),
        "candidate_order": ordered_ids,
    }

    # Direct sees all evidence at once; sequential receives the same evidence in
    # three batches and must issue three serial calls.
    batch_key = "evidence_batches"
    if batch_key not in case:
        from .prepare import _split_batches

        batches = _split_batches(case["evidence"], 3)
    else:
        batches = case[batch_key]
    seq_case = {**case, "candidates": ordered, "evidence_batches": batches}
    prompts = interaction_movie_prompts(seq_case) if domain == "movies" else interaction_shopping_prompts(seq_case)
    seq_messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM}]
    trajectory = []
    final_top = None
    seq_ok = True
    seq_failure = None
    for rnd, prompt in enumerate(prompts):
        seq_messages.append({"role": "user", "content": prompt})
        step = run_cached_call(
            store=store,
            backend=backend,
            protocol_fingerprint=pf,
            call_kind=f"{domain}:sequential:r{rnd}",
            request_payload={"case_id": cid, "condition": "sequential", "round": rnd, "candidate_order": ordered_ids},
            messages=list(seq_messages),
            parser=lambda text, ids=cand_ids: safe_parse_ranked_list(text, ids, 5),
        )
        top_ids = step.get("parsed", {}).get("top_ids")
        trajectory.append({
            "round": rnd,
            "ok": bool(step.get("ok")),
            "top_ids": top_ids,
            "failure_category": step.get("failure_category"),
            "cache_key": step.get("cache_key"),
        })
        if not step.get("ok"):
            seq_ok = False
            seq_failure = step.get("failure_category")
            break
        seq_messages.append({"role": "assistant", "content": step.get("content") or ""})
        final_top = top_ids
    rec["sequential"] = {
        "ok": seq_ok,
        "top_ids": final_top if seq_ok else None,
        "failure_category": seq_failure,
        "trajectory": trajectory,
        "candidate_order": ordered_ids,
    }
    return rec


def _case_status(rec: dict[str, Any], *, has_calibration: bool) -> str:
    has_scores = bool(rec.get("split_a_scores"))
    direct_ok = bool(rec.get("direct", {}).get("ok"))
    seq_ok = bool(rec.get("sequential", {}).get("ok"))
    if has_scores and direct_ok and seq_ok:
        return "completed"
    if has_scores or direct_ok or seq_ok:
        return "partial"
    return "pending" if not has_calibration else "partial"


def _failures_from_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for rec in records:
        for key in ("direct", "sequential"):
            cond = rec.get(key, {})
            if not cond.get("ok"):
                failures.append({
                    "case_id": rec.get("case_id"),
                    "condition": key,
                    "failure_category": cond.get("failure_category") or "missing",
                })
    return failures


def _finalize_run(
    *, domain: str, alias: str, backend: APIBackend, pf: str, calib: dict[str, Any], case_records: list[dict[str, Any]], n_cases: int
) -> dict[str, Any]:
    by_id = {r.get("case_id"): r for r in case_records}
    statuses = [_case_status(r, has_calibration=bool(calib.get("split_a_scores"))) for r in case_records]
    n_completed = statuses.count("completed")
    n_partial = statuses.count("partial")
    n_pending = statuses.count("pending")
    if n_cases == 0:
        status = "no_cases"
    elif n_completed == n_cases:
        status = "completed"
    elif n_completed or n_partial:
        status = "partial"
    else:
        status = "pending"
    failures = []
    failures.extend(_failures_from_records(case_records))
    for run in calib.get("runs", []):
        if not run.get("ok"):
            failures.append({
                "stage": "calibration",
                "call_kind": f"{domain}:calibration",
                "phrasing": run.get("phrasing"),
                "order_rep": run.get("order_rep"),
                "failure_category": "incomplete_calibration",
            })
    call_accounting = {
        "calibration_calls": sum(len(r.get("calls", [])) for r in calib.get("runs", [])),
        "case_calls": sum(
            (1 if r.get("direct", {}).get("cache_key") else 0)
            + sum(1 for step in r.get("sequential", {}).get("trajectory", []) if step.get("cache_key"))
            for r in case_records
        ),
        "total_failures": len(failures),
    }
    result = {
        "domain": domain,
        "status": status,
        "alias": alias,
        "model_identity": model_identity(backend),
        "protocol_fingerprint": pf,
        "cases": by_id,
        "calibration": calib,
        "expected_cases": n_cases,
        "completed_cases": n_completed,
        "partial_cases": n_partial,
        "pending_cases": n_pending,
        "n_calls": call_accounting,
        "failures": failures,
    }
    return result


def _record_from_outcome(outcome: dict[str, Any]) -> dict[str, Any]:
    rec = outcome.get("result")
    if isinstance(rec, dict) and rec.get("case_id"):
        return rec
    task = outcome.get("task") or {}
    return {
        "case_id": task.get("case_id"),
        "domain": task.get("domain"),
        "split_a_scores": None,
        "split_b_scores": None,
        "direct": {"ok": False, "failure_category": outcome.get("failure_category") or "internal_error"},
        "sequential": {"ok": False, "failure_category": outcome.get("failure_category") or "internal_error", "trajectory": []},
    }


def _write_progress(alias: str, domain: str, stage: str, payload: dict[str, Any]) -> None:
    write_json(V2_RUNS / alias / f"{domain}_{stage}_progress.json", payload)
    print(f"progress: {alias} {domain} {stage} {payload}")


def _run_domain_cases(
    *, domain: str, config: str, alias: str, workers: int, batch_size: int, prepare_calibration
) -> dict[str, Any]:
    backend = APIBackend(config, alias)
    pf = _protocol_fingerprint()
    store = CheckpointStore(V2_RUNS / alias / "checkpoint")
    data = _load_domain(domain)
    cases = data.get("cases", [])
    if not cases:
        result = {
            "domain": domain,
            "status": "no_cases",
            "alias": alias,
            "model_identity": model_identity(backend),
            "protocol_fingerprint": pf,
            "cases": {},
            "calibration": {"domain": domain, "status": "no_cases"},
            "expected_cases": 0,
            "completed_cases": 0,
            "partial_cases": 0,
            "pending_cases": 0,
            "n_calls": {"calibration_calls": 0, "case_calls": 0, "total_failures": 0},
            "failures": [],
        }
        write_json(V2_RUNS / alias / f"{domain}_results.json", result)
        return result

    calib = prepare_calibration(store=store, backend=backend, pf=pf, batch_size=batch_size)
    write_json(V2_RUNS / alias / f"{domain}_calibration.json", calib)
    _write_progress(alias, domain, "calibration", {
        "status": calib.get("status"),
        "n_items": calib.get("n_items"),
        "runs": len(calib.get("runs", [])),
        "expected_cases": len(cases),
    })

    tasks = [{"domain": domain, "case": case} for case in cases]
    from .runner import run_parallel

    def run_one(task: dict[str, Any]) -> dict[str, Any]:
        return {
            "ok": True,
            "task": task,
            "result": _run_entity_case(
                case=task["case"], domain=domain, store=store, backend=backend, pf=pf, calib=calib
            ),
        }

    outcomes = run_parallel(tasks, run_one, workers=workers)
    case_records = [_record_from_outcome(o) for o in outcomes]
    result = _finalize_run(
        domain=domain,
        alias=alias,
        backend=backend,
        pf=pf,
        calib=calib,
        case_records=case_records,
        n_cases=len(cases),
    )
    write_json(V2_RUNS / alias / f"{domain}_results.json", result)
    _write_progress(alias, domain, "cases", {
        "status": result["status"],
        "completed": result["completed_cases"],
        "expected": result["expected_cases"],
        "partial": result["partial_cases"],
        "pending": result["pending_cases"],
    })
    return result


def _calibrate_movies(*, store, backend, pf, batch_size):
    return calibrate_item_domain(domain="movies", store=store, backend=backend, protocol_fingerprint=pf, batch_size=batch_size)


def _calibrate_shopping(*, store, backend, pf, batch_size):
    return calibrate_item_domain(domain="shopping", store=store, backend=backend, protocol_fingerprint=pf, batch_size=batch_size)


def run_movies(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return _run_domain_cases(
        domain="movies",
        config=config,
        alias=alias,
        workers=workers,
        batch_size=batch_size,
        prepare_calibration=_calibrate_movies,
    )


def run_shopping(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return _run_domain_cases(
        domain="shopping",
        config=config,
        alias=alias,
        workers=workers,
        batch_size=batch_size,
        prepare_calibration=_calibrate_shopping,
    )
