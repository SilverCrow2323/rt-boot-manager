import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.catalog import CatalogError, load_profiles, validate_profile
from rtbm.planner import make_plan


class ProfileTests(unittest.TestCase):
    def test_catalog_loads_unique_profiles(self):
        profiles = load_profiles(ROOT / "catalog" / "os")
        self.assertGreaterEqual(len(profiles), 8)
        self.assertEqual(len({p["id"] for p in profiles}), len(profiles))

    def test_three_main_systems(self):
        profiles = load_profiles(ROOT / "catalog" / "os")
        main_ids = {p["id"] for p in profiles if p["tier"] == "main"}
        self.assertEqual(main_ids, {"muos", "rocknix", "knulli"})

    def test_no_profile_can_enable_writes(self):
        for profile in load_profiles(ROOT / "catalog" / "os"):
            self.assertIs(profile["boot"]["write_capable"], False)

    def test_write_capability_is_rejected(self):
        profile = copy.deepcopy(load_profiles(ROOT / "catalog" / "os")[0])
        profile["boot"]["write_capable"] = True
        with self.assertRaises(CatalogError):
            validate_profile(profile)

    def test_unknown_ram_blocks_native_rocknix(self):
        profile = next(p for p in load_profiles(ROOT / "catalog" / "os") if p["id"] == "rocknix")
        device = {"device_id": "anbernic-rg35xx-h", "ram_type": "unknown", "panel_revision": "unknown"}
        plan = make_plan(profile, device)
        self.assertEqual(plan["compatibility"], "needs_verification")
        self.assertFalse(plan["destructive_operations_enabled"])
        self.assertTrue(plan["dry_run"])

    def test_known_panel_revision_outside_profile_requirements_is_blocked(self):
        profile = next(p for p in load_profiles(ROOT / "catalog" / "os") if p["id"] == "rocknix")
        device = {
            "device_id": "anbernic-rg35xx-h",
            "ram_type": "ddr4",
            "panel_revision": "rg35xx-h-rev7",
        }
        plan = make_plan(profile, device)
        self.assertEqual(plan["compatibility"], "blocked")
        self.assertIn("Panel/PCB mismatch", plan["warnings"][0])
        self.assertFalse(plan["destructive_operations_enabled"])

    def test_known_supported_panel_keeps_native_profile_in_research_only(self):
        profile = next(p for p in load_profiles(ROOT / "catalog" / "os") if p["id"] == "rocknix")
        device = {
            "device_id": "anbernic-rg35xx-h",
            "ram_type": "ddr4",
            "panel_revision": "rg35xx-h-rev6",
        }
        plan = make_plan(profile, device)
        self.assertEqual(plan["compatibility"], "research_only")
        self.assertFalse(plan["destructive_operations_enabled"])

    def test_minos_is_disabled(self):
        profile = next(p for p in load_profiles(ROOT / "catalog" / "os") if p["id"] == "minos")
        plan = make_plan(profile, {"device_id": "anbernic-rg35xx-h", "ram_type": "unknown", "panel_revision": "unknown"})
        self.assertEqual(plan["compatibility"], "disabled")

    def test_release_source_rejects_userinfo_fragment_and_missing_host(self):
        profile = copy.deepcopy(load_profiles(ROOT / "catalog" / "os")[0])
        for url in (
            "https://user:pass@example.com/releases",
            "https://example.com/releases#download",
            "https:///missing-host",
            "https://example.com:bad/releases",
        ):
            with self.subTest(url=url):
                profile["release"]["source"] = url
                with self.assertRaises(CatalogError):
                    validate_profile(profile)

    def test_release_source_accepts_https_with_query(self):
        profile = copy.deepcopy(load_profiles(ROOT / "catalog" / "os")[0])
        profile["release"]["source"] = "https://example.com/releases?channel=stable"
        self.assertIs(validate_profile(profile), profile)

    def test_profile_catalog_rejects_symlinked_json_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "catalog"
            root.mkdir()
            outside = Path(td) / "outside.json"
            outside.write_text(json.dumps(load_profiles(ROOT / "catalog" / "os")[0]), encoding="utf-8")
            link = root / "linked.json"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable on this platform")
            with self.assertRaises(CatalogError):
                load_profiles(root)

    def test_profile_catalog_rejects_symlinked_directory(self):
        with tempfile.TemporaryDirectory() as td:
            link = Path(td) / "catalog-link"
            try:
                link.symlink_to(ROOT / "catalog" / "os", target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable on this platform")
            with self.assertRaises(CatalogError):
                load_profiles(link)


if __name__ == "__main__":
    unittest.main()
