"""Command line interface."""
import argparse
import json
from .common import ROOT, write_json


def main():
    parser = argparse.ArgumentParser(description="Fixed-user preference experiments")
    parser.add_argument("command", choices=["download", "prepare", "preflight", "calibrate", "interact", "analyze", "compare", "export", "report", "v2-prepare", "v2-run", "v2-analyze", "v2-export", "v2-report"])
    parser.add_argument("--config", default=str(ROOT / "config/models.local.json"))
    parser.add_argument("--model", default="gemini")
    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--other-model", default="qwen-internal")
    args = parser.parse_args()
    if args.command == "download":
        from .download import download_all
        result = download_all()
    elif args.command == "prepare":
        from .prepare import prepare
        result = prepare(args.limit)
    elif args.command == "preflight":
        from .backend import APIBackend
        from .prompts import SYSTEM
        backend = APIBackend(args.config, args.model)
        r = backend.complete([{"role": "system", "content": SYSTEM}, {"role": "user", "content": "A: A blue folder. B: A red folder. I prefer blue. Select one."}])
        result = {k: v for k, v in r.items() if k != "content"}
        result.update({"alias": args.model, "requested_model": backend.model, "purpose": "transport check; not experimental evidence"})
        write_json(ROOT / "results" / (args.model + "_preflight.json"), result)
    elif args.command == "calibrate":
        from .runner import calibrate
        result = calibrate(args.config, args.model, args.workers)
    elif args.command == "interact":
        from .runner import interact
        result = interact(args.config, args.model, args.workers)
    elif args.command == "analyze":
        from .analyze import analyze
        result = analyze(args.model)
    elif args.command == "export":
        from .export import export
        result = export(args.model)
    elif args.command == "compare":
        from .analyze import compare_models
        result = compare_models(args.model,args.other_model)
    elif args.command.startswith("v2-"):
        from .v2.cli import main as v2_main
        sub = args.command.split("-", 1)[1]
        argv = [sub, "--config", args.config, "--limit", str(args.limit), "--workers", str(args.workers)]
        if args.model:
            argv += ["--model", args.model]
        raise SystemExit(v2_main(argv))
    else:
        from .report import report
        result = report()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

