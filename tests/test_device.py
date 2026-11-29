import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.device import probe_device


class DeviceProbeTests(unittest.TestCase):
    def test_probe_never_guesses_ram_or_panel(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            proc = root / "proc"
            (proc / "device-tree").mkdir(parents=True)
            (proc / "device-tree/model").write_text("Anbernic RG35XX H")
            (proc / "device-tree/compatible").write_text("anbernic,rg35xx-h allwinner,sun50i-h700")
            (proc / "cpuinfo").write_text("Hardware : sun50iw9")
            (proc / "meminfo").write_text("MemTotal:       950000 kB")
            result = probe_device(temp)
            self.assertEqual(result["device_id"], "anbernic-rg35xx-h")
            self.assertEqual(result["soc_family"], "allwinner-h700")
            self.assertEqual(result["memory_total_kib"], 950000)
            self.assertEqual(result["ram_type"], "unknown")
            self.assertEqual(result["panel_revision"], "unknown")

    def test_probe_rejects_non_positive_or_malformed_memtotal(self):
        for value in ("0 kB", "-1 kB", "not-a-number kB", "1024 MB"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "proc").mkdir()
                (root / "proc" / "meminfo").write_text(f"MemTotal: {value}\n")
                result = probe_device(temp)
                self.assertIsNone(result["memory_total_kib"])

    def test_probe_falls_back_to_sys_firmware_device_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "sys" / "firmware" / "devicetree" / "base"
            base.mkdir(parents=True)
            (base / "model").write_text("Anbernic RG35XX H")
            (base / "compatible").write_text(
                "anbernic,rg35xx-h\x00allwinner,sun50i-h700\x00"
            )
            result = probe_device(temp)
            self.assertEqual(result["device_id"], "anbernic-rg35xx-h")
            self.assertEqual(result["soc_family"], "allwinner-h700")


if __name__ == "__main__":
    unittest.main()
