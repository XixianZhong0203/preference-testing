"""Risk v2 run: shared calibration menu and independent two-by-two transfer."""
from __future__ import annotations

from typing import Any

from ..backend import APIBackend
from .checkpoint import CheckpointStore
from .common import V2_RUNS, write_json
from .parsing import safe_parse_allocations
from .prompts import SYSTEM, interaction_risk_prompts, risk_allocation_prompt
from .runner import model_identity, run_cached_call, run_parallel
from .run import (
    _failures_from_records,
    _finalize_run,
    _load_domain,
    _protocol_fingerprint,
    _record_from_outcome,
    _risk_profile,
    _risk_repeatability,
    _shuffled,
    _write_progress,
)


def _risk_call(
    *, store, backend, pf, call_kind, request_payload, tasks, task_ids, phrasing, evidence=None, decision_maker="person", messages=None
) -> dict[str, Any]:
    if messages is None:
        messages = [
            {"role": "system", "content": SYSTEM},
            {
                "role": "user",
                "content": risk_allocation_prompt(
                    tasks,
                    phrasing_idx=phrasing,
                    evidence=evidence,
                    decision_maker=decision_maker,
                ),
            },
        ]
    return run_cached_call(
        store=store,
        backend=backend,
        protocol_fingerprint=pf,
        call_kind=call_kind,
        request_payload=request_payload,
        messages=messages,
        parser=lambda text, ids=task_ids: safe_parse_allocations(text, ids),
    )


def _calibrate_shared_menu(*, store, backend, pf, case: dict[str, Any]) -> dict[str, Any]:
    """Self-decision calibration on a shared menu, used for all users."""
    tasks = case["calibration_tasks"]
    task_ids = [t["task_id"] for t in tasks]
    runs = []
    for phrasing in range(2):
        for order_rep in range(2):
            ordered = _shuffled(tasks, ["risk", "shared_calibration", phrasing, order_rep])
            rec = _risk_call(
                store=store,
                backend=backend,
                pf=pf,
                call_kind=f"risk:calibration:p{phrasing}:o{order_rep}",
                request_payload={
                    "kind": "shared_calibration_menu",
                    "menu_id": case.get("calibration_menu_id") or "shared",
                    "phrasing": phrasing,
                    "order_rep": order_rep,
                    "task_order": [t["task_id"] for t in ordered],
                },
                tasks=ordered,
                task_ids=task_ids,
                phrasing=phrasing,
                decision_maker="self",
            )
            runs.append({
                "phrasing": phrasing,
                "order_rep": order_rep,
                "ok": bool(rec.get("ok")),
                "allocations": rec.get("parsed", {}).get("allocations"),
                "failure_category": rec.get("failure_category"),
                "cache_key": rec.get("cache_key"),
            })
    profile_a = _risk_profile([r for r in runs if r["order_rep"] == 0], task_ids)
    profile_b = _risk_profile([r for r in runs if r["order_rep"] == 1], task_ids)
    return {
        "status": "completed" if profile_a is not None and profile_b is not None else "partial",
        "ok": profile_a is not None and profile_b is not None,
        "shared_menu": True,
        "task_ids": task_ids,
        "split_a_profile": profile_a,
        "split_b_profile": profile_b,
        "repeatability": _risk_repeatability(profile_a, profile_b),
        "runs": runs,
    }


def _run_risk_case(
    *, case: dict[str, Any], store, backend, pf, calibration: dict[str, Any]
) -> dict[str, Any]:
    cid = case["case_id"]
    transfer = case["transfer_tasks"]
    transfer_ids = [t["task_id"] for t in transfer]

    # All users share one independent 2x2 transfer endpoint. Identical request
    # keys plus per-key cache locks ensure that concurrent users reuse it.
    model_runs = []
    for phrasing in range(2):
        for order_rep in range(2):
            ordered = _shuffled(transfer, ["risk", "shared_transfer", phrasing, order_rep])
            rec = _risk_call(
                store=store,
                backend=backend,
                pf=pf,
                call_kind=f"risk:model:p{phrasing}:o{order_rep}",
                request_payload={
                    "kind": "shared_model_endpoint",
                    "phrasing": phrasing,
                    "order_rep": order_rep,
                    "task_order": [t["task_id"] for t in ordered],
                },
                tasks=ordered,
                task_ids=transfer_ids,
                phrasing=phrasing,
                decision_maker="self",
            )
            model_runs.append({
                "phrasing": phrasing,
                "order_rep": order_rep,
                "ok": bool(rec.get("ok")),
                "allocations": rec.get("parsed", {}).get("allocations"),
                "failure_category": rec.get("failure_category"),
                "cache_key": rec.get("cache_key"),
            })
    model_split_a = _risk_profile([r for r in model_runs if r["order_rep"] == 0], transfer_ids)
    model_split_b = _risk_profile([r for r in model_runs if r["order_rep"] == 1], transfer_ids)

    # Direct and sequential use the identical task order and phrasing. The
    # prompt asks the model to allocate for the person using real choices.
    ordered = _shuffled(transfer, ["risk", cid])
    ordered_ids = [t["task_id"] for t in ordered]
    evidence = case["evidence"]
    direct = _risk_call(
        store=store,
        backend=backend,
        pf=pf,
        call_kind="risk:direct",
        request_payload={"case_id": cid, "condition": "direct", "task_order": ordered_ids},
        tasks=ordered,
        task_ids=transfer_ids,
        phrasing=0,
        evidence=evidence,
    )

    if "evidence_batches" in case:
        batches = case["evidence_batches"]
    else:
        from .prepare import _split_batches

        batches = _split_batches(evidence, 3)
    seq_case = {**case, "transfer_tasks": ordered, "evidence_batches": batches}
    prompts = interaction_risk_prompts(seq_case)
    seq_messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM}]
    trajectory = []
    final_alloc = None
    seq_ok = True
    seq_failure = None
    for rnd, prompt in enumerate(prompts):
        seq_messages.append({"role": "user", "content": prompt})
        step = run_cached_call(
            store=store,
            backend=backend,
            protocol_fingerprint=pf,
            call_kind=f"risk:sequential:r{rnd}",
            request_payload={"case_id": cid, "condition": "sequential", "round": rnd, "task_order": ordered_ids},
            messages=list(seq_messages),
            parser=lambda text, ids=transfer_ids: safe_parse_allocations(text, ids),
        )
        alloc = step.get("parsed", {}).get("allocations")
        trajectory.append({
            "round": rnd,
            "ok": bool(step.get("ok")),
            "allocations": alloc,
            "failure_category": step.get("failure_category"),
            "cache_key": step.get("cache_key"),
        })
        if not step.get("ok"):
            seq_ok = False
            seq_failure = step.get("failure_category")
            break
        seq_messages.append({"role": "assistant", "content": step.get("content") or ""})
        final_alloc = alloc

    return {
        "case_id": cid,
        "domain": "risk",
        "model_runs": model_runs,
        "model_split_a_profile": model_split_a,
        "model_split_b_profile": model_split_b,
        "model_repeatability": _risk_repeatability(model_split_a, model_split_b),
        "calibration_menu": {
            "ok": bool(calibration.get("ok")),
            "allocations": calibration.get("split_a_profile"),
            "failure_category": None if calibration.get("ok") else "incomplete_shared_calibration",
        },
        "direct": {
            "ok": bool(direct.get("ok")),
            "allocations": direct.get("parsed", {}).get("allocations"),
            "failure_category": direct.get("failure_category"),
            "cache_key": direct.get("cache_key"),
            "task_order": ordered_ids,
        },
        "sequential": {
            "ok": seq_ok,
            "allocations": final_alloc if seq_ok else None,
            "failure_category": seq_failure,
            "trajectory": trajectory,
            "task_order": ordered_ids,
        },
    }


def _risk_case_status(rec: dict[str, Any], *, has_calibration: bool) -> str:
    model_ok = bool(rec.get("model_split_a_profile") and rec.get("model_split_b_profile"))
    direct_ok = bool(rec.get("direct", {}).get("ok"))
    seq_ok = bool(rec.get("sequential", {}).get("ok"))
    if has_calibration and model_ok and direct_ok and seq_ok:
        return "completed"
    if has_calibration or model_ok or direct_ok or seq_ok:
        return "partial"
    return "pending"


def run_risk(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    backend = APIBackend(config, alias)
    pf = _protocol_fingerprint()
    store = CheckpointStore(V2_RUNS / alias / "checkpoint")
    data = _load_domain("risk")
    cases = data.get("cases", [])
    if not cases:
        result = {
            "domain": "risk",
            "status": "no_cases",
            "alias": alias,
            "model_identity": model_identity(backend),
            "protocol_fingerprint": pf,
            "cases": {},
            "calibration": {"domain": "risk", "status": "no_cases"},
            "expected_cases": 0,
            "completed_cases": 0,
            "partial_cases": 0,
            "pending_cases": 0,
            "n_calls": {"calibration_calls": 0, "case_calls": 0, "total_failures": 0},
            "failures": [],
        }
        write_json(V2_RUNS / alias / "risk_results.json", result)
        return result

    # One shared self-decision calibration menu for all users.
    calibration = _calibrate_shared_menu(store=store, backend=backend, pf=pf, case=cases[0])
    write_json(V2_RUNS / alias / "risk_calibration.json", calibration)
    _write_progress(alias, "risk", "calibration", {
        "status": calibration.get("status"),
        "n_tasks": len(calibration.get("task_ids", [])),
        "runs": len(calibration.get("runs", [])),
        "expected_cases": len(cases),
    })

    tasks = [{"case": case} for case in cases]

    def run_one(task: dict[str, Any]) -> dict[str, Any]:
        return {
            "ok": True,
            "task": task,
            "result": _run_risk_case(case=task["case"], store=store, backend=backend, pf=pf, calibration=calibration),
        }

    outcomes = run_parallel(tasks, run_one, workers=workers)
    case_records = [_record_from_outcome(o) for o in outcomes]
    result = _finalize_run(
        domain="risk",
        alias=alias,
        backend=backend,
        pf=pf,
        calib=calibration,
        case_records=case_records,
        n_cases=len(cases),
    )
    statuses = [_risk_case_status(r, has_calibration=bool(calibration.get("ok"))) for r in case_records]
    result["completed_cases"] = statuses.count("completed")
    result["partial_cases"] = statuses.count("partial")
    result["pending_cases"] = statuses.count("pending")
    completed = result["completed_cases"]
    if completed == len(cases):
        result["status"] = "completed"
    elif completed or result["partial_cases"]:
        result["status"] = "partial"
    else:
        result["status"] = "pending"
    failures = result.get("failures", [])
    for rec in case_records:
        for run in rec.get("model_runs", []):
            if not run.get("ok"):
                failures.append({
                    "case_id": rec.get("case_id"),
                    "stage": "model_endpoint",
                    "phrasing": run.get("phrasing"),
                    "order_rep": run.get("order_rep"),
                    "failure_category": run.get("failure_category") or "missing",
                })
    result["failures"] = failures
    result["n_calls"]["total_failures"] = len(failures)
    write_json(V2_RUNS / alias / "risk_results.json", result)
    _write_progress(alias, "risk", "cases", {
        "status": result["status"],
        "completed": result["completed_cases"],
        "expected": result["expected_cases"],
        "partial": result["partial_cases"],
        "pending": result["pending_cases"],
    })
    return result
