#!/usr/bin/env python3
"""Check a device/backup evidence pair without performing any boot operation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.recovery import evaluate_recovery_readiness


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", type=Path, help="JSON file containing positively identified board fields")
    parser.add_argument("backup", type=Path, help="JSON file containing backup and restore-test evidence")
    args = parser.parse_args(argv)
    try:
        device = json.loads(args.device.read_text(encoding="utf-8"))
        backup = json.loads(args.backup.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        parser.exit(2, f"[rtbm-recovery] invalid evidence input: {exc}\n")

    result = evaluate_recovery_readiness(device, backup)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
