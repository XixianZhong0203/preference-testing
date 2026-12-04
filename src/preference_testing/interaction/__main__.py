"""CLI for the natural-hints interaction study.

Usage:
    python -m preference_testing.interaction prepare --config C --limit 24
    python -m preference_testing.interaction run --config C --model M \
        --user-model U --workers 4 --limit 24 --domains movies,shopping,risk \
        --max-turns 4
    python -m preference_testing.interaction analyze|export|report --alias A
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional


def _parse_domains(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [d.strip() for d in value.split(",") if d.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m preference_testing.interaction")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prepare = sub.add_parser("prepare", help="prepare the private case cohort")
    p_prepare.add_argument("--config", default="config/natural.local.json")
    p_prepare.add_argument("--limit", type=int, default=24)

    p_run = sub.add_parser("run", help="run (or resume) the study")
    p_run.add_argument("--config", default="config/natural.local.json")
    p_run.add_argument("--model", required=True)
    p_run.add_argument("--user-model", required=True)
    p_run.add_argument("--workers", type=int, default=4)
    p_run.add_argument("--limit", type=int, default=24)
    p_run.add_argument("--domains", default=None)
    p_run.add_argument("--max-turns", type=int, default=4)

    for name in ("analyze", "export", "report"):
        p = sub.add_parser(name, help=f"{name} the stored study")
        p.add_argument("--alias", required=True)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    from . import engine

    args = build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            result = engine.cmd_prepare(limit=args.limit)
        elif args.command == "run":
            result = engine.run_study(
                config_path=args.config,
                model=args.model,
                user_model=args.user_model,
                workers=args.workers,
                limit=args.limit,
                domains=_parse_domains(args.domains),
                max_turns=args.max_turns,
            )
        elif args.command == "analyze":
            result = engine.cmd_analyze(args.alias)
        elif args.command == "export":
            result = engine.cmd_export(args.alias)
        else:
            result = engine.cmd_report(args.alias)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
