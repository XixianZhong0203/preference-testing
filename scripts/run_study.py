"""Run or resume the complete study. No mock model fallback exists."""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from preference_testing.backend import APIBackend
from preference_testing.runner import calibrate,interact
from preference_testing.analyze import analyze,compare_models
from preference_testing.export import export
from preference_testing.report import report
from preference_testing.prompts import SYSTEM,parse_choice


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default=str(ROOT/'config/models.local.json'))
    parser.add_argument('--models',nargs='+',default=['gemini-3.5-flash-lite','qwen-internal'])
    parser.add_argument('--workers',type=int,default=2)
    args=parser.parse_args()
    completed=[]
    for alias in args.models:
        backend=APIBackend(args.config,alias)
        result=backend.complete([{'role':'system','content':SYSTEM},{'role':'user','content':'A: A blue folder. B: A red folder. I prefer blue. Select one.'}])
        if not result.get('ok'):
            print(alias+': generation unavailable; no fabricated fallback',flush=True)
            continue
        try:parse_choice(result['content'],{'A':'left','B':'right'})
        except (ValueError,TypeError):
            print(alias+': invalid preflight response; stopping this model',flush=True)
            continue
        calibrate(args.config,alias,args.workers)
        interact(args.config,alias,args.workers)
        summary=analyze(alias)
        export(alias)
        if summary['status']=='completed':completed.append(alias)
    if len(completed)>=2:compare_models(completed[0],completed[1])
    print(report())
    return 0 if len(completed)==len(args.models) else 1


if __name__=='__main__':raise SystemExit(main())

