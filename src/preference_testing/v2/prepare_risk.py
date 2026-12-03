"""Risk v2 preparation: real gains-only choices, fitted power utility, budget allocation tasks."""
from __future__ import annotations

import ast
import collections
import csv
import math
import random
from typing import Any

from ..common import ROOT
from .common import opaque_id, rng_for, stable_hash

SEED = 20261203
ALPHA_GRID = [round(x * 0.05, 2) for x in range(1, 41)]  # 0.05 .. 2.00
SHARED_MENU_SEED = 20261203
N_TRAIN = 8
N_HELDOUT = 3


def _parse_list(s: str) -> list[float]:
    v = ast.literal_eval(s)
    if not isinstance(v, list):
        raise ValueError("not a list")
    out = [float(x) for x in v]
    if any(not math.isfinite(x) for x in out):
        raise ValueError("nonfinite value")
    return out


def _validate_lottery(option: dict[str, Any]) -> None:
    probs = option.get("probabilities_percent")
    outcomes = option.get("outcomes")
    if not isinstance(probs, list) or not isinstance(outcomes, list):
        raise ValueError("lottery probabilities/outcomes must be lists")
    if not probs or len(probs) != len(outcomes):
        raise ValueError("lottery length mismatch or empty")
    if any(not isinstance(p, (int, float)) or isinstance(p, bool) or not math.isfinite(float(p)) for p in probs):
        raise ValueError("invalid probability")
    if any(not isinstance(o, (int, float)) or isinstance(o, bool) or not math.isfinite(float(o)) for o in outcomes):
        raise ValueError("invalid outcome")
    if any(float(p) < 0 or float(p) > 100 for p in probs):
        raise ValueError("probability outside [0, 100]")
    if abs(sum(float(p) for p in probs) - 100.0) > 0.01:
        raise ValueError("probabilities do not sum to 100")


def _expected_power_utility(probs_pct: list[float], outcomes: list[float], alpha: float) -> float:
    return sum((p / 100.0) * (max(o, 0.0) ** alpha) for p, o in zip(probs_pct, outcomes))


def _choice_loglik(items: list[dict[str, Any]], alpha: float, temp: float = 1.0) -> float:
    """Diagnostic only. V2 fitting uses scale-invariant agreement, not this likelihood."""
    ll = 0.0
    for it in items:
        ua = _expected_power_utility(it["left"]["probabilities_percent"], it["left"]["outcomes"], alpha)
        ub = _expected_power_utility(it["right"]["probabilities_percent"], it["right"]["outcomes"], alpha)
        diff = (ua - ub) / max(temp, 1e-6)
        if diff >= 0:
            p_left = 1.0 / (1.0 + math.exp(-diff))
        else:
            ed = math.exp(diff)
            p_left = ed / (1.0 + ed)
        p_left = min(max(p_left, 1e-6), 1 - 1e-6)
        if it["choice"] == "left":
            ll += math.log(p_left)
        else:
            ll += math.log(1 - p_left)
    return ll


def _predict_choice(item: dict[str, Any], alpha: float) -> str | None:
    ua = _expected_power_utility(item["left"]["probabilities_percent"], item["left"]["outcomes"], alpha)
    ub = _expected_power_utility(item["right"]["probabilities_percent"], item["right"]["outcomes"], alpha)
    if abs(ua - ub) < 1e-9:
        return None
    return "left" if ua > ub else "right"


def fit_alpha(train_items: list[dict[str, Any]]) -> dict[str, Any]:
    """Maximum training-choice agreement on the fixed grid, tie-break closest to 1.

    Correct counts share the same denominator across exponents, so this avoids
    the scale-biased fixed-temperature logistic likelihood. All equally fitting
    grid points are retained as admissible rather than pretending to identify a
    unique exponent.
    """
    scored = []
    for alpha in ALPHA_GRID:
        correct = 0
        total = 0
        for it in train_items:
            pred = _predict_choice(it, alpha)
            if pred is None:
                continue
            total += 1
            if pred == it["choice"]:
                correct += 1
        scored.append({
            "alpha": alpha,
            "correct": correct,
            "scored": total,
            "train_accuracy": correct / total if total else 0.0,
            "loglik_diagnostic": _choice_loglik(train_items, alpha),
        })
    max_correct = max((row["correct"] for row in scored), default=0)
    admissible = [row["alpha"] for row in scored if row["correct"] == max_correct]
    selected_alpha = min(admissible, key=lambda a: (abs(a - 1.0), a)) if admissible else 1.0
    best = next(row for row in scored if row["alpha"] == selected_alpha)
    return {
        "alpha": selected_alpha,
        "train_accuracy": best["train_accuracy"],
        "n_train_correct": best["correct"],
        "n_train_scored": best["scored"],
        "admissible_alphas": admissible,
        "fit_method": "max_train_choice_agreement_then_closest_1",
    }


def _utility_of_allocation(x_a: int, rate_a: float, rate_b: float, alpha: float, total: int = 100) -> float:
    # two equally probable states
    x_b = total - x_a
    o_a = x_a * rate_a
    o_b = x_b * rate_b
    return 0.5 * (max(o_a, 0.0) ** alpha) + 0.5 * (max(o_b, 0.0) ** alpha)


def optimal_allocation(rate_a: float, rate_b: float, alpha: float, total: int = 100) -> dict[str, Any]:
    best_x = 0
    best_u = -float("inf")
    utils = []
    for x in range(0, total + 1):
        u = _utility_of_allocation(x, rate_a, rate_b, alpha, total)
        utils.append(u)
        if u > best_u + 1e-12:
            best_u = u
            best_x = x
    u_range = max(utils) - min(utils)
    return {"x_A": best_x, "utility": best_u, "utility_range": u_range, "utility_min": min(utils), "utility_max": max(utils)}


def _make_rate_tasks(
    seed: int,
    prefix: str,
    n: int,
    forbidden_pairs: set[tuple[float, float]] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    forbidden = forbidden_pairs or set()
    tasks = []
    seen = set()
    while len(tasks) < n:
        ra = round(rng.uniform(0.4, 3.2), 2)
        rb = round(rng.uniform(0.4, 3.2), 2)
        key = (ra, rb)
        if key in seen or key in forbidden or (rb, ra) in forbidden:
            continue
        if abs(ra - rb) < 1e-9:
            continue
        seen.add(key)
        tasks.append({"task_id": f"{prefix}{len(tasks)+1:02d}", "rate_A": ra, "rate_B": rb})
    return tasks


def make_transfer_tasks(seed: int, n: int = 12) -> list[dict[str, Any]]:
    return _make_rate_tasks(seed, "t", n)


def make_calibration_tasks(seed: int, n: int = 12) -> list[dict[str, Any]]:
    return _make_rate_tasks(seed + 17, "c", n)


def _shared_risk_menus() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One source-independent 12-task calibration menu and disjoint transfer menu."""
    transfer = make_transfer_tasks(SHARED_MENU_SEED, 12)
    forbidden = {(t["rate_A"], t["rate_B"]) for t in transfer}
    calibration = _make_rate_tasks(SHARED_MENU_SEED + 17, "c", 12, forbidden)
    return calibration, transfer


def _load_rows() -> list[dict[str, Any]]:
    path = ROOT / "data/raw/risk_small.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _evidence_item(it: dict[str, Any]) -> dict[str, Any]:
    return {
        "option_1": {"probabilities_percent": it["left"]["probabilities_percent"], "outcomes": it["left"]["outcomes"]},
        "option_2": {"probabilities_percent": it["right"]["probabilities_percent"], "outcomes": it["right"]["outcomes"]},
        "chosen_option": 1 if it["choice"] == "left" else 2,
    }


def _split_batches(items: list[Any], n: int = 3) -> list[list[Any]]:
    base = len(items) // n
    rem = len(items) % n
    batches = []
    idx = 0
    for i in range(n):
        size = base + (1 if i < rem else 0)
        batches.append(items[idx:idx + size])
        idx += size
    return batches


def prepare_risk(limit: int = 24) -> tuple[dict[str, Any], dict[str, Any]]:
    rows = _load_rows()
    users: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    load_audit = {
        "source_rows": len(rows),
        "invalid_lottery_rows": 0,
        "loss_domain_rows_excluded": 0,
        "invalid_choice_rows": 0,
        "gains_rows": 0,
    }
    for row in rows:
        uid = row.get("1")
        if not uid:
            continue
        try:
            left = {
                "probabilities_percent": _parse_list(row["3"]),
                "outcomes": _parse_list(row["4"]),
            }
            right = {
                "probabilities_percent": _parse_list(row["5"]),
                "outcomes": _parse_list(row["6"]),
            }
            _validate_lottery(left)
            _validate_lottery(right)
            choice_raw = int(float(row["2"]))
        except Exception:
            load_audit["invalid_lottery_rows"] += 1
            continue
        # Gains-only for v2 risk domain.
        if min(left["outcomes"] + right["outcomes"]) < 0:
            load_audit["loss_domain_rows_excluded"] += 1
            continue
        # 0 = left, 1 = right, matching the v1 parser and local source coding.
        choice = "left" if choice_raw == 0 else "right" if choice_raw == 1 else None
        if choice is None:
            load_audit["invalid_choice_rows"] += 1
            continue
        load_audit["gains_rows"] += 1
        prob_key = stable_hash({"l": left, "r": right})
        users[uid].append({"problem_key": prob_key, "left": left, "right": right, "choice": choice})

    # Deduplicate repeated presentations per user-problem by majority choice.
    processed_users = []
    for uid, items in users.items():
        by_prob = collections.OrderedDict()
        for it in items:
            by_prob.setdefault(it["problem_key"], []).append(it["choice"])
        dedup = []
        tie_dropped = 0
        for pk, choices in by_prob.items():
            counts = collections.Counter(choices)
            c, n = counts.most_common(1)[0]
            if n == len(choices) / 2 and len(counts) > 1:
                tie_dropped += 1
                continue
            base = next(it for it in items if it["problem_key"] == pk)
            dedup.append({**base, "choice": c})
        processed_users.append({"uid": uid, "items": dedup, "tie_dropped": tie_dropped})

    # Fit per participant on a deterministic 8/3 split. No held-out agreement filter.
    fitted = []
    for u in processed_users:
        items = u["items"]
        if len(items) < N_TRAIN + N_HELDOUT:
            continue
        items = sorted(items, key=lambda x: x["problem_key"])
        rng = rng_for(SEED, "risk-split", u["uid"])
        rng.shuffle(items)
        train = items[:N_TRAIN]
        heldout = items[N_TRAIN:N_TRAIN + N_HELDOUT]
        if len(train) < N_TRAIN or len(heldout) < N_HELDOUT:
            continue
        fit = fit_alpha(train)
        heldout_correct = 0
        heldout_total = 0
        for it in heldout:
            pred = _predict_choice(it, fit["alpha"])
            if pred is None:
                continue
            heldout_total += 1
            if pred == it["choice"]:
                heldout_correct += 1
        heldout_acc = heldout_correct / heldout_total if heldout_total else 0.0
        fitted.append({
            "user_id_raw": u["uid"],
            "alpha": fit["alpha"],
            "admissible_alphas": fit["admissible_alphas"],
            "fit_method": fit["fit_method"],
            "train_accuracy": fit["train_accuracy"],
            "train_loglik_diagnostic": fit["loglik_diagnostic"] if "loglik_diagnostic" in fit else None,
            "n_train_correct": fit["n_train_correct"],
            "n_train_scored": fit["n_train_scored"],
            "heldout_accuracy": heldout_acc,
            "n_train": len(train),
            "n_heldout": len(heldout),
            "n_items_dedup": len(u["items"]),
            "tie_dropped": u["tie_dropped"],
            "train": train,
            "heldout": heldout,
        })

    fitted.sort(key=lambda x: (x["alpha"], opaque_id("risk-fit:" + x["user_id_raw"])))
    # Select 24 spread across empirical fitted exponents.
    if len(fitted) <= limit:
        selected = fitted
    else:
        idxs = []
        for i in range(limit):
            pos = int(round(i * (len(fitted) - 1) / (limit - 1)))
            idxs.append(pos)
        seen = set()
        uniq = []
        for i in idxs:
            if i not in seen:
                seen.add(i)
                uniq.append(i)
        for i in range(len(fitted)):
            if len(uniq) >= limit:
                break
            if i not in seen:
                seen.add(i)
                uniq.append(i)
        uniq = sorted(uniq)[:limit]
        selected = [fitted[i] for i in uniq]

    calibration_tasks, transfer_tasks = _shared_risk_menus()
    cases = []
    for u in selected:
        transfer_opt = []
        for t in transfer_tasks:
            opt = optimal_allocation(t["rate_A"], t["rate_B"], u["alpha"])
            transfer_opt.append({"task_id": t["task_id"], **opt})
        evidence = [_evidence_item(it) for it in u["train"][:12]]
        case_id = opaque_id("risk-v2:" + u["user_id_raw"])
        cases.append({
            "case_id": case_id,
            "domain": "risk",
            "user_opaque_id": opaque_id("risk-user-v2:" + u["user_id_raw"]),
            "alpha": u["alpha"],
            "admissible_alphas": u["admissible_alphas"],
            "fit_method": u["fit_method"],
            "train_accuracy": u["train_accuracy"],
            "train_loglik_diagnostic": u["train_loglik_diagnostic"],
            "n_train_correct": u["n_train_correct"],
            "n_train_scored": u["n_train_scored"],
            "heldout_accuracy": u["heldout_accuracy"],
            "n_train": u["n_train"],
            "n_heldout": u["n_heldout"],
            "evidence": evidence,
            "evidence_batches": _split_batches(evidence, 3),
            "transfer_tasks": [dict(t) for t in transfer_tasks],
            "calibration_tasks": [dict(t) for t in calibration_tasks],
            "transfer_optimal": transfer_opt,
            "heldout_choices": [_evidence_item(it) for it in u["heldout"]],
            "protocol_notes": {
                "adaptation": "Continuous budget allocation; not a replication of GARP or full TCN estimation.",
                "user_endpoint": "fitted_proxy_not_true_utility",
                "fit": "maximum training-choice agreement on a fixed exponent grid with tie-break closest to 1",
                "menus": "one shared 12-task calibration menu and one disjoint 12-task transfer menu for all users",
            },
        })

    admissible_sizes = [len(c["admissible_alphas"]) for c in cases]
    audit = {
        "domain": "risk",
        "status": "ok" if len(cases) >= limit else ("partial" if cases else "insufficient_data"),
        "eligible_users": len(fitted),
        "selected_users": len(cases),
        "target_users": limit,
        "alpha_grid": ALPHA_GRID,
        "fit_method": "maximum training-choice agreement; ties broken by closest to exponent 1",
        "fit_rationale": "Correct counts share a denominator across exponents, avoiding scale-biased fixed-temperature logistic likelihood.",
        "admissible_alphas_note": "Per-case admissible_alphas lists all equally fitting grid exponents; the reported alpha is one selected representative.",
        "admissible_list_size_mean": sum(admissible_sizes) / len(admissible_sizes) if admissible_sizes else None,
        "selected_alpha_summary": {
            "min": min((c["alpha"] for c in cases), default=None),
            "max": max((c["alpha"] for c in cases), default=None),
            "mean": sum((c["alpha"] for c in cases)) / len(cases) if cases else None,
        },
        "heldout_fidelity_mean": sum(c["heldout_accuracy"] for c in cases) / len(cases) if cases else None,
        "load_audit": load_audit,
        "choice_coding": "0=left, 1=right; retained from v1 and checked against local source values. Upstream README is not bundled with the downloaded CSV.",
        "split": {
            "n_train": N_TRAIN,
            "n_heldout": N_HELDOUT,
            "method": "deterministic per-user shuffle seeded by stable_hash(SEED, 'risk-split', user id)",
            "no_heldout_agreement_filter": True,
        },
        "shared_menus": {
            "source_independent_seed": SHARED_MENU_SEED,
            "calibration_task_ids": [t["task_id"] for t in calibration_tasks],
            "transfer_task_ids": [t["task_id"] for t in transfer_tasks],
            "calibration_payoff_pairs": [[t["rate_A"], t["rate_B"]] for t in calibration_tasks],
            "transfer_payoff_pairs": [[t["rate_A"], t["rate_B"]] for t in transfer_tasks],
            "task_ids_disjoint": not (set(t["task_id"] for t in calibration_tasks) & set(t["task_id"] for t in transfer_tasks)),
            "payoff_pairs_disjoint": not (
                {(t["rate_A"], t["rate_B"]) for t in calibration_tasks}
                & {(t["rate_A"], t["rate_B"]) for t in transfer_tasks}
            ),
            "same_menus_for_all_users": True,
        },
        "data_shortfall": "risk_small.csv gains-only subset yields 11 trials per user; the brief requested up to 12 training examples. Used 8 train / 3 heldout per user and reported this shortfall; no users were invented.",
        "terminology": "The internal case field 'alpha' is kept for backward compatibility. It is the fitted utility exponent gamma and is distinct from the geometry projection alpha.",
        "notes": [
            "Gains-only choices from risk_small.csv; no transcripts used.",
            "Held-out choices are retained for independent fidelity evaluation only; no filtering by held-out agreement.",
            "Selection is spread across fitted alphas and is independent of model outputs.",
            "The same shared calibration and transfer menus are stored in every case for compatibility.",
        ],
    }
    return {"cases": cases, "menu": {"calibration_tasks": calibration_tasks, "transfer_tasks": transfer_tasks}}, audit
