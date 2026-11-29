import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "check_recovery_readiness.py"


def test_recovery_cli_reports_blockers_and_returns_nonzero(tmp_path):
    device = tmp_path / "device.json"
    backup = tmp_path / "backup.json"
    device.write_text(json.dumps({"device_id": "board-a"}), encoding="utf-8")
    backup.write_text(json.dumps({"device_id": "board-a"}), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(device), str(backup)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["ready"] is False
    assert payload["write_operations_enabled"] is False
    assert payload["blockers"]


def test_recovery_cli_rejects_malformed_evidence_file(tmp_path):
    device = tmp_path / "device.json"
    backup = tmp_path / "backup.json"
    device.write_text("{", encoding="utf-8")
    backup.write_text("{}", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(device), str(backup)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "invalid evidence input" in result.stderr
