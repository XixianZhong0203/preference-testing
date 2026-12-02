"""Live API access only. Mock results cannot enter the experiment runner."""
import json
import subprocess
import time
import threading
from pathlib import Path
from .common import ROOT, read_json


class APIBackend:
    def __init__(self, config_path, alias):
        self.config = read_json(config_path)[alias]
        self.alias = alias
        self.model = self.config["model"]
        self._rate_lock = threading.Lock()
        self._next_request = 0.0

    def complete(self, messages):
        attempts = []
        for attempt in range(3):
            with self._rate_lock:
                wait = max(0, self._next_request - time.monotonic())
                if wait:
                    time.sleep(wait)
                self._next_request = time.monotonic() + self.config.get("minimum_interval_seconds", 0)
            result = self._once(messages)
            attempts.append({k: v for k, v in result.items() if k != "content"})
            if result.get("ok") or result.get("status") not in (429, 500, 502, 503, 504):
                break
            if attempt < 2:
                time.sleep(8 * (attempt + 1))
        result["attempts"] = attempts
        return result

    def _once(self, messages):
        env_file = Path(self.config.get("env_file", ".env")).expanduser()
        args = ["node"]
        if env_file.exists():
            args.append("--env-file=" + str(env_file.resolve()))
        args.append(str(ROOT / "scripts/request.mjs"))
        started = time.monotonic()
        proc = subprocess.run(args, input=json.dumps({"config": self.config, "messages": messages}),
                              text=True, capture_output=True, timeout=135)
        try:
            result = json.loads(proc.stdout)
        except json.JSONDecodeError:
            result = {"ok": False, "error": "transport_output_not_json", "returncode": proc.returncode}
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        return result

