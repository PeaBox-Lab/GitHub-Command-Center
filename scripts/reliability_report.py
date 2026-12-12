from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(args):
    start = time.perf_counter()
    process = subprocess.run(
        args, cwd=ROOT, text=True, capture_output=True, encoding="utf-8", errors="replace"
    )
    return {
        "args": args,
        "returncode": process.returncode,
        "seconds": round(time.perf_counter() - start, 4),
        "stdout": process.stdout[-5000:],
        "stderr": process.stderr[-5000:],
    }


def main():
    report = {
        "python": sys.version,
        "platform": platform.platform(),
        "checks": [
            run([sys.executable, "-m", "compileall", "-q", "."]),
            run([sys.executable, "-m", "pytest", "-q"]),
        ],
    }
    target = ROOT / "reliability-report.json"
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(target)
    return 0 if all(check["returncode"] == 0 for check in report["checks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
