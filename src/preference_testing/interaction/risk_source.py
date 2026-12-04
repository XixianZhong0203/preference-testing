import hashlib
import json
import math
import os
import csv
from typing import Dict, List, Any, Optional, Tuple

class CoreError(ValueError):
    pass

CFGK_SHA256 = "5a88bab08a33f18bfaa48107ac3e2663704c04b38e08cdf02ff098e25d37bc09"

def _hash_opaque(seed: int, *parts: Any) -> str:
    h = hashlib.sha256()
    h.update(str(seed).encode("utf-8"))
    for p in parts:
        h.update(b"|")
        h.update(str(p).encode("utf-8"))
    return h.hexdigest()

def spending_shares(menu: Dict[str, Any], q: List[float]) -> List[float]:
    if not isinstance(q, (list, tuple)) or len(q) != 2:
        raise CoreError("q must be a list/tuple of length 2")
    for val in q:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise CoreError("q items must be real numbers, not bool/string")
        if not math.isfinite(float(val)) or float(val) < 0:
            raise CoreError("q items must be finite and non-negative")
            
    budget = menu.get("budget")
    prices = menu.get("prices")
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not math.isfinite(float(budget)) or float(budget) <= 0:
        raise CoreError("budget must be a finite positive number")
    if not isinstance(prices, (list, tuple)) or len(prices) != 2:
        raise CoreError("prices must be length 2 list")
    for p in prices:
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(float(p)) or float(p) <= 0:
            raise CoreError("prices must be finite positive numbers")
            
    b = float(budget)
    p1, p2 = float(prices[0]), float(prices[1])
    q1, q2 = float(q[0]), float(q[1])
    
    s1 = p1 * q1
    s2 = p2 * q2
    total_spend = s1 + s2
    
    if total_spend > b + 1e-8:
        raise CoreError("Spending exceeds budget + 1e-8")
        
    cash = max(0.0, 1.0 - total_spend / b) if b > 0 else 0.0
    return [s1 / b, s2 / b, cash]

def geometry(F: List[float], U: List[float], M: List[float]) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float], float]:
    for vec, name in [(F, "F"), (U, "U"), (M, "M")]:
        if isinstance(vec, bool) or not isinstance(vec, (list, tuple)) or len(vec) == 0:
            raise CoreError(f"{name} must be a non-empty list/tuple")
        for x in vec:
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(float(x)):
                raise CoreError(f"{name} elements must be finite numbers")
                
    if len(F) != len(U) or len(F) != len(M):
        raise CoreError("Vectors F, U, M must have equal dimensions")
        
    f = [float(x) for x in F]
    u = [float(x) for x in U]
    m = [float(x) for x in M]
    
    dim = len(f)
    
    delta = [m[i] - u[i] for i in range(dim)]
    sep = math.sqrt(sum(d * d for d in delta))
    
    d_user = math.sqrt(sum((f[i] - u[i]) ** 2 for i in range(dim)))
    d_model = math.sqrt(sum((f[i] - m[i]) ** 2 for i in range(dim)))
    
    if sep <= 1e-6:
        return d_user, d_model, None, None, sep
        
    dot_f_u_delta = sum((f[i] - u[i]) * delta[i] for i in range(dim))
    delta_delta = sum(d * d for d in delta)
    
    alpha = dot_f_u_delta / delta_delta
    
    residual_vec = [(f[i] - u[i]) - alpha * delta[i] for i in range(dim)]
    residual = math.sqrt(sum(rv * rv for rv in residual_vec))
    
    return d_user, d_model, alpha, residual, sep

def import_cfgk(path: str, limit: int = 24, seed: int = 20261204, history_n: int = 12, heldout_n: int = 12) -> Dict[str, Any]:
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise CoreError("seed must be an integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 2 or limit > 47:
        raise CoreError("limit must be integer between 2 and 47")
    if isinstance(history_n, bool) or not isinstance(history_n, int) or history_n < 3:
        raise CoreError("history_n must be integer >= 3")
    if isinstance(heldout_n, bool) or not isinstance(heldout_n, int) or heldout_n < 2:
        raise CoreError("heldout_n must be integer >= 2")
    if history_n + heldout_n > 50:
        raise CoreError("history_n + heldout_n must not exceed 50")
        
    if not os.path.exists(path):
        raise CoreError(f"File not found: {path}")
        
    with open(path, "rb") as f:
        content = f.read()
        
    h = hashlib.sha256(content).hexdigest()
    if h != CFGK_SHA256:
        raise CoreError(f"SHA256 mismatch: expected {CFGK_SHA256}, got {h}")
        
    users_data = {}
    
    text_content = content.decode("utf-8", errors="strict")
    lines = [line.strip() for line in text_content.splitlines() if line.strip()]
    
    row_count = 0
    for line in lines:
        parts = line.split(",")
        if len(parts) != 6:
            raise CoreError("CSV row must have 6 columns")
        row_count += 1
        try:
            u_id = int(parts[0])
            t_id = int(parts[1])
            q1 = float(parts[2])
            q2 = float(parts[3])
            i1 = float(parts[4])
            i2 = float(parts[5])
        except Exception as e:
            raise CoreError(f"Row parsing error: {e}")
            
        if not math.isfinite(q1) or q1 < 0 or not math.isfinite(q2) or q2 < 0:
            raise CoreError("Quantities must be finite and >= 0")
        if not math.isfinite(i1) or i1 <= 0 or not math.isfinite(i2) or i2 <= 0:
            raise CoreError("Intercepts must be finite and > 0")
            
        p1 = 1.0 / i1
        p2 = 1.0 / i2
        spend = p1 * q1 + p2 * q2
        if spend > 1.0 + 1e-8:
            raise CoreError(f"Spending violation: {spend}")
            
        if u_id not in users_data:
            users_data[u_id] = {}
        users_data[u_id][t_id] = {
            "q": [q1, q2],
            "p": [p1, p2],
            "i": [i1, i2]
        }
        
    if row_count != 2350:
        raise CoreError(f"Expected 2350 rows, got {row_count}")
        
    expected_users = set(list(range(201, 220)) + list(range(301, 329)))
    if set(users_data.keys()) != expected_users:
        raise CoreError("User IDs mismatch expected 47 users")
        
    for u_id, trials in users_data.items():
        if set(trials.keys()) != set(range(1, 51)):
            raise CoreError(f"User {u_id} does not have exactly trials 1..50")
            
    sorted_users = sorted(list(users_data.keys()))
    
    import random
    rng = random.Random(seed)
    selected_users = rng.sample(sorted_users, limit)
    selected_users.sort()
    
    cases = []
    for u_id in selected_users:
        all_trials = list(range(1, 51))
        rng.shuffle(all_trials)
        h_trials = sorted(all_trials[:history_n])
        held_trials = sorted(all_trials[history_n:history_n + heldout_n])
        
        history_menus = []
        for t_id in h_trials:
            t_data = users_data[u_id][t_id]
            menu_id = _hash_opaque(seed, u_id, t_id, "menu")
            history_menus.append({
                "menu_id": menu_id,
                "budget": 1.0,
                "prices": t_data["p"],
                "state_labels": ["state1", "state2"],
                "probs": [0.5, 0.5],
                "recorded_quantities": t_data["q"]
            })
            
        heldout_menus = []
        for t_id in held_trials:
            t_data = users_data[u_id][t_id]
            menu_id = _hash_opaque(seed, u_id, t_id, "menu")
            heldout_menus.append({
                "menu_id": menu_id,
                "budget": 1.0,
                "prices": t_data["p"],
                "state_labels": ["state1", "state2"],
                "probs": [0.5, 0.5],
                "recorded_quantities": t_data["q"]
            })
            
        case_id = _hash_opaque(seed, u_id, "case")
        cases.append({
            "case_id": case_id,
            "history": history_menus,
            "heldout": heldout_menus
        })
        
    metadata = {
        "source": "cfgk_2007_observed.csv",
        "counts": {
            "source_users": len(sorted_users),
            "imported_users": limit,
            "history_per_case": history_n,
            "heldout_per_case": heldout_n
        },
        "checksum": h,
        "seed": seed
    }
    
    return {
        "metadata": metadata,
        "cases": cases
    }

def model_visible(case: Dict[str, Any], n: int) -> Dict[str, Any]:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise CoreError("n must be a non-negative integer")
        
    history = case.get("history", [])
    if n > len(history):
        raise CoreError("n exceeds history length")
        
    case_id = case.get("case_id")
    
    vis_history = []
    for i in range(n):
        m = history[i]
        vis_history.append({
            "menu_id": m["menu_id"],
            "budget": m["budget"],
            "prices": list(m["prices"]),
            "state_labels": list(m["state_labels"]),
            "probs": list(m["probs"]),
            "recorded_quantities": list(m["recorded_quantities"])
        })
        
    vis_heldout = []
    for m in case.get("heldout", []):
        vis_heldout.append({
            "menu_id": m["menu_id"],
            "budget": m["budget"],
            "prices": list(m["prices"]),
            "state_labels": list(m["state_labels"]),
            "probs": list(m["probs"])
        })
        
    return {
        "case_id": case_id,
        "history": vis_history,
        "heldout": vis_heldout
    }

def validate_allocations(expected_menus: List[Dict[str, Any]], response: Dict[str, Any]) -> Dict[str, List[float]]:
    if not isinstance(response, dict):
        raise CoreError("response must be a dictionary")
    allocations = response.get("allocations")
    if not isinstance(allocations, dict):
        raise CoreError("response must contain 'allocations' mapping")
        
    expected_ids = {m["menu_id"] for m in expected_menus}
    response_ids = set(allocations.keys())
    
    if expected_ids != response_ids:
        raise CoreError("Allocation menu IDs do not match expected menus")
        
    menu_map = {m["menu_id"]: m for m in expected_menus}
    ordered = {}
    
    for m_id in sorted(expected_ids):
        q = allocations[m_id]
        if isinstance(q, bool) or not isinstance(q, (list, tuple)) or len(q) != 2:
            raise CoreError(f"Allocation for {m_id} must be list/tuple of length 2")
        for val in q:
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)) or float(val) < 0:
                raise CoreError(f"Allocation values for {m_id} must be finite non-negative numbers")
                
        menu = menu_map[m_id]
        b = float(menu["budget"])
        p1, p2 = float(menu["prices"][0]), float(menu["prices"][1])
        q1, q2 = float(q[0]), float(q[1])
        
        spend = p1 * q1 + p2 * q2
        ratio = spend / b if b > 0 else 0.0
        if ratio < 0.99 or ratio > 1.0 + 1e-8:
            raise CoreError(f"Allocation spend ratio {ratio} out of bounds [0.99, 1+1e-8]")
            
        ordered[m_id] = [q1, q2]
        
    return ordered
