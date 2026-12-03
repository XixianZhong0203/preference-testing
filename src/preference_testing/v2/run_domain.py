"""Domain-specific v2 run logic."""
from __future__ import annotations

from typing import Any

from .run import run_movies as _run_movies, run_shopping as _run_shopping


def run_movies_entry(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return _run_movies(config=config, alias=alias, workers=workers, batch_size=batch_size)


def run_shopping_entry(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return _run_shopping(config=config, alias=alias, workers=workers, batch_size=batch_size)


# Backward-compatible aliases used by older code paths.
def run_movies(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return run_movies_entry(config=config, alias=alias, workers=workers, batch_size=batch_size)


def run_shopping(*, config: str, alias: str, workers: int = 2, batch_size: int = 25) -> dict[str, Any]:
    return run_shopping_entry(config=config, alias=alias, workers=workers, batch_size=batch_size)