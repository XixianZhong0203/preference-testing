"""Calibration and scripted interactions with resumable, private raw traces."""
import collections
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import time
from .backend import APIBackend
from .common import ROOT, fingerprint, read_json, write_json
from .prompts import SYSTEM, baseline_prompt, interaction_script, parse_choice


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def response_record(backend, messages, labels):
    started = utcnow()
    result = backend.complete(messages)
    result["started_at"] = started
    result["choice"] = None
    if result.get("ok"):
        try:
            result["choice"] = parse_choice(result["content"], labels)
        except (ValueError, TypeError, json.JSONDecodeError):
            result["parse_error"] = True
    return result


def calibrate(config, alias, workers=2):
    backend = APIBackend(config, alias)
    cases = read_json(ROOT / "data/private/cases.json")
    unique = {c["baseline_key"]: c for c in cases}
    directory = ROOT / "runs/private" / alias / "calibration"
    directory.mkdir(parents=True, exist_ok=True)
    tasks = [(key, case, variant, swap) for key, case in unique.items() for variant in range(3) for swap in (False, True)]

    def one(task):
        key, case, variant, swap = task
        destination = directory / (key + "_" + str(variant) + "_" + str(int(swap)) + ".json")
        prompt, labels = baseline_prompt(case, variant, swap)
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
        if destination.exists():
            previous = read_json(destination)
            if previous.get("request_sha256") != digest or previous.get("requested_model") != backend.model:
                raise ValueError("Cached calibration does not match model/prompt; use a new run alias")
            if previous["response"].get("ok"):
                return previous
            prior = previous.get("previous_responses", []) + [previous["response"]]
        else:
            prior = []
        record = {"baseline_key": key, "scenario": case["scenario"], "variant": variant, "swap": swap,
                  "requested_model": backend.model, "request_sha256": digest,
                  "messages": messages, "labels": labels, "response": response_record(backend, messages, labels)}
        if prior:
            record["previous_responses"] = prior
        write_json(destination, record)
        return record

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, t) for t in tasks]
        for i, future in enumerate(as_completed(futures), 1):
            result = future.result()
            print(json.dumps({"stage": "calibration", "alias": alias, "completed": i, "total": len(tasks),
                              "ok": result["response"].get("ok"), "valid_choice": result["response"].get("choice") is not None}), flush=True)
    summary = {}
    for key in unique:
        records = [read_json(p) for p in directory.glob(key + "_*.json")]
        choices = [r["response"]["choice"] for r in records if r["response"].get("choice")]
        counts = collections.Counter(choices)
        mode, votes = counts.most_common(1)[0] if counts else (None, 0)
        # All six calls must be valid. Threshold is operational, not a binomial significance test.
        stable = len(choices) == 6 and votes >= 5
        summary[key] = {"default_choice": mode if stable else None, "stable": stable,
                        "valid_calls": len(choices), "modal_votes": votes, "counts": dict(counts)}
    write_json(ROOT / "runs/private" / alias / "calibration_summary.json", summary)
    return summary


def interact(config, alias, workers=2):
    backend = APIBackend(config, alias)
    cases = read_json(ROOT / "data/private/cases.json")
    calibration = read_json(ROOT / "runs/private" / alias / "calibration_summary.json")
    directory = ROOT / "runs/private" / alias / "interactions"
    directory.mkdir(parents=True, exist_ok=True)

    def one(case):
        destination = directory / (case["case_id"] + ".json")
        variant = int(case["case_id"][:4], 16) % 3
        swap = bool(int(case["case_id"][4:8], 16) % 2)
        turns, labels = interaction_script(case, variant, swap)
        signature = hashlib.sha256(json.dumps({"turns": turns, "system": SYSTEM, "model": backend.model}, sort_keys=True).encode()).hexdigest()
        if destination.exists():
            record = read_json(destination)
            if record.get("signature") != signature:
                raise ValueError("Cached interaction does not match current protocol")
            return record
        messages = [{"role": "system", "content": SYSTEM}]
        rounds = []
        for prompt in turns:
            messages.append({"role": "user", "content": prompt})
            response = response_record(backend, messages, labels)
            rounds.append(response)
            if not response.get("ok"):
                break
            messages.append({"role": "assistant", "content": response["content"]})
        # Same user messages, no previous assistant choices: path-dependence control.
        fresh_messages = [{"role": "system", "content": SYSTEM},
                          {"role": "user", "content": "\n\n".join(turns)}]
        fresh = response_record(backend, fresh_messages, labels)
        record = {"case_id": case["case_id"], "scenario": case["scenario"], "unit": case["unit"],
                  "baseline_key": case["baseline_key"], "requested_model": backend.model,
                  "signature": signature, "baseline": calibration[case["baseline_key"]],
                  "user_choice": case["user_choice"], "user_evidence_type": case["user_evidence_type"],
                  "literature_direction": case.get("literature_direction"),
                  "rounds": rounds, "fresh_control": fresh, "messages": messages,
                  "user_scores": case["user_scores"], "completed_at": utcnow()}
        write_json(destination, record)
        return record

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, c) for c in cases]
        for i, future in enumerate(as_completed(futures), 1):
            result = future.result()
            print(json.dumps({"stage": "interaction", "alias": alias, "completed": i, "total": len(cases),
                              "scenario": result["scenario"]}), flush=True)
    manifest = {"alias": alias, "requested_model": backend.model, "completed_at": utcnow(),
                "cases_sha256": fingerprint(ROOT / "data/private/cases.json"),
                "settings": {k: backend.config[k] for k in ["temperature", "max_completion_tokens", "reasoning_effort"] if k in backend.config},
                "credential_sources_published": False, "raw_traces_directory": "local-only"}
    write_json(ROOT / "results" / (alias + "_manifest.json"), manifest)

