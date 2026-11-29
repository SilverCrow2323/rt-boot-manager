import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.recovery import evaluate_recovery_readiness


DEVICE = {
    "device_id": "rg35xx-h-board-a",
    "board_revision": "rev-1",
    "ram_variant": "ddr4",
    "panel_revision": "panel-a",
}
BACKUP = {
    "device_id": "rg35xx-h-board-a",
    "sha256": "a" * 64,
    "backup_verified": True,
    "restore_tested": True,
    "restore_test_id": "restore-lab-2026-001",
    "recovery_medium": "independent-test-card",
}


class RecoveryReadinessTests(unittest.TestCase):
    def test_complete_evidence_is_ready_but_never_enables_writes(self):
        result = evaluate_recovery_readiness(DEVICE, BACKUP)
        self.assertTrue(result["ready"])
        self.assertEqual(result["status"], "RECOVERY_EVIDENCE_READY")
        self.assertFalse(result["write_operations_enabled"])
        self.assertTrue(result["hardware_validation_required"])

    def test_unknown_hardware_variant_blocks_recovery(self):
        device = dict(DEVICE, ram_variant="unknown")
        result = evaluate_recovery_readiness(device, BACKUP)
        self.assertFalse(result["ready"])
        self.assertIn("device ram_variant is not positively identified", result["blockers"])

    def test_unverified_backup_and_untested_restore_are_blockers(self):
        backup = dict(BACKUP, backup_verified=False, restore_tested=False)
        result = evaluate_recovery_readiness(DEVICE, backup)
        self.assertIn("backup read-back verification is not recorded", result["blockers"])
        self.assertIn("restore procedure has not been tested", result["blockers"])

    def test_backup_for_another_board_is_rejected(self):
        backup = dict(BACKUP, device_id="different-board")
        result = evaluate_recovery_readiness(DEVICE, backup)
        self.assertIn("backup does not identify the same target device", result["blockers"])

    def test_invalid_digest_and_missing_restore_reference_are_rejected(self):
        backup = dict(BACKUP, sha256="not-a-digest", restore_test_id="")
        result = evaluate_recovery_readiness(DEVICE, backup)
        self.assertIn("backup SHA-256 is missing or invalid", result["blockers"])
        self.assertIn("restore test evidence identifier is missing", result["blockers"])

    def test_non_object_evidence_fails_closed(self):
        result = evaluate_recovery_readiness(None, None)
        self.assertFalse(result["ready"])
        self.assertFalse(result["write_operations_enabled"])


if __name__ == "__main__":
    unittest.main()
