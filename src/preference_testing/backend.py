"""Live API access only. Mock results cannot enter the experiment runner."""
import json
import subprocess
import time
from pathlib import Path
from .common import ROOT, read_json


class APIBackend:
    def __init__(self, config_path, alias):
        self.config = read_json(config_path)[alias]
        self.alias = alias
        self.model = self.config["model"]

    def complete(self, messages):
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

