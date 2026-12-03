"""Geometry for preferred-item composition endpoints.

Endpoints are rank-weighted feature means of preferred items, not utility
coefficient vectors. Alpha is never clipped; weak or undefined separation is
reported explicitly. Invalid vectors are rejected rather than silently
truncated or coerced.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

EPS = 1e-6


def _validate_vector(vector: Sequence[float], name: str) -> list[float]:
    if not isinstance(vector, (list, tuple)):
        raise ValueError(f"{name} must be a feature vector")
    if len(vector) == 0:
        raise ValueError(f"{name} must not be empty")
    out = []
    for value in vector:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} contains a non-numeric value")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError(f"{name} contains a nonfinite value")
        out.append(value)
    return out


def rank_weights(n: int) -> list[float]:
    if n <= 0:
        return []
    raw = [1.0 / math.log2(rank + 1) for rank in range(1, n + 1)]
    total = sum(raw)
    return [w / total for w in raw]


def weighted_feature_mean(items: list[dict[str, Any]], feature_keys: list[str]) -> list[float]:
    if not items:
        raise ValueError("cannot build an endpoint from an empty item list")
    if not feature_keys:
        raise ValueError("feature_keys must not be empty")
    weights = rank_weights(len(items))
    vec = [0.0 for _ in feature_keys]
    for w, item in zip(weights, items):
        feats = item.get("features", {})
        for i, key in enumerate(feature_keys):
            value = float(feats.get(key, 0.0))
            if not math.isfinite(value):
                raise ValueError(f"feature {key!r} contains a nonfinite value")
            vec[i] += w * value
    return vec


def dot(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vectors must have equal dimensions")
    va = _validate_vector(a, "a")
    vb = _validate_vector(b, "b")
    return sum(x * y for x, y in zip(va, vb))


def sub(a: Sequence[float], b: Sequence[float]) -> list[float]:
    if len(a) != len(b):
        raise ValueError("vectors must have equal dimensions")
    va = _validate_vector(a, "a")
    vb = _validate_vector(b, "b")
    return [x - y for x, y in zip(va, vb)]


def norm(a: Sequence[float]) -> float:
    return math.sqrt(dot(a, a))


def project_alpha(f: list[float], u: list[float], m: list[float]) -> dict[str, Any]:
    vf = _validate_vector(f, "f")
    vu = _validate_vector(u, "u")
    vm = _validate_vector(m, "m")
    dimensions = {len(vf), len(vu), len(vm)}
    if len(dimensions) != 1:
        raise ValueError("f, u, and m must have equal dimensions")

    mu = sub(vm, vu)
    fu = sub(vf, vu)
    denom = dot(mu, mu)
    sep = math.sqrt(denom)
    if sep < EPS:
        return {
            "alpha": None,
            "undefined": True,
            "separation": sep,
            "d_u": norm(fu),
            "d_m": norm(sub(vf, vm)),
            "perpendicular_residual": None,
            "projection_point": None,
        }
    alpha = dot(fu, mu) / denom
    proj = [vu[i] + alpha * mu[i] for i in range(len(vu))]
    residual_vec = sub(vf, proj)
    return {
        "alpha": alpha,
        "undefined": False,
        "separation": sep,
        "d_u": norm(fu),
        "d_m": norm(sub(vf, vm)),
        "perpendicular_residual": norm(residual_vec),
        "projection_point": proj,
    }


def rank_correlation(x: list[float], y: list[float]) -> float | None:
    """Spearman rank correlation with average ranks; None if degenerate."""
    if len(x) != len(y) or len(x) < 2:
        return None
    if any(not math.isfinite(float(v)) for v in x) or any(not math.isfinite(float(v)) for v in y):
        raise ValueError("rank correlation vectors must be finite")

    def ranks(vals: list[float]) -> list[float]:
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j + 2) / 2.0  # 1-based average
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out

    rx, ry = ranks(x), ranks(y)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    denx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    deny = math.sqrt(sum((b - my) ** 2 for b in ry))
    if denx < EPS or deny < EPS:
        return None
    return num / (denx * deny)


def top_k_overlap(a: list[str], b: list[str], k: int) -> float | None:
    if k <= 0:
        return None
    sa, sb = set(a[:k]), set(b[:k])
    return len(sa & sb) / k
