"""Read-only evidence gate for recovery readiness.

This module evaluates evidence supplied by a future recovery workflow. It does
not create backups, write boot media, alter partitions, or enable boot actions.
"""
from __future__ import annotations

import re
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DEVICE_FIELDS = ("device_id", "board_revision", "ram_variant", "panel_revision")


def evaluate_recovery_readiness(device: Any, backup: Any) -> dict[str, Any]:
    """Evaluate whether a recovery record is sufficiently specific and tested.

    A successful result means only that the supplied evidence meets this
    software gate. It is not proof of hardware compatibility and never enables
    bootloader or partition writes.
    """
    blockers: list[str] = []
    if not isinstance(device, dict):
        device = {}
        blockers.append("device evidence is missing")
    if not isinstance(backup, dict):
        backup = {}
        blockers.append("backup evidence is missing")

    device_id = device.get("device_id")
    for field in DEVICE_FIELDS:
        value = device.get(field)
        if not isinstance(value, str) or not value.strip() or value.strip().lower() in {"unknown", "n/a"}:
            blockers.append(f"device {field} is not positively identified")

    digest = backup.get("sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        blockers.append("backup SHA-256 is missing or invalid")
    if backup.get("backup_verified") is not True:
        blockers.append("backup read-back verification is not recorded")
    if backup.get("restore_tested") is not True:
        blockers.append("restore procedure has not been tested")
    restore_test_id = backup.get("restore_test_id")
    if not isinstance(restore_test_id, str) or not restore_test_id.strip():
        blockers.append("restore test evidence identifier is missing")
    recovery_medium = backup.get("recovery_medium")
    if not isinstance(recovery_medium, str) or not recovery_medium.strip():
        blockers.append("independent recovery medium is not identified")
    if backup.get("device_id") != device_id or not isinstance(device_id, str) or not device_id.strip():
        blockers.append("backup does not identify the same target device")

    ready = not blockers
    return {
        "status": "RECOVERY_EVIDENCE_READY" if ready else "BLOCKED",
        "ready": ready,
        "blockers": blockers,
        "write_operations_enabled": False,
        "hardware_validation_required": True,
    }
