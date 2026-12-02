import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.releases import ReleaseCatalogError, load_release_history, load_release_manifests, validate_release_manifest
import rtbm.releases as release_module

class ReleaseManifestTests(unittest.TestCase):
    def test_release_catalog_loads_all_verified_and_legacy_manifests(self):
        releases = load_release_manifests(ROOT / "catalog" / "releases")
        expected = {
            ("rocknix", "20261101"), ("rocknix", "20261001"),
            ("rocknix", "20260901"), ("rocknix", "20260801"),
            ("rocknix", "20260701"), ("rocknix", "20260601"),
            ("knulli", "20260511"), ("knulli", "20250813"),
            ("knulli", "20250505"), ("knulli", "20241204"),
            ("knulli", "20240721"),
        }
        self.assertEqual({(item["os_id"], item["tag"]) for item in releases}, expected)

    def test_rocknix_latest_has_distinct_ram_assets_and_real_sha256(self):
        releases = load_release_manifests(ROOT / "catalog" / "releases")
        manifest = next(item for item in releases if item["os_id"] == "rocknix" and item["tag"] == "20261101")
        self.assertEqual({asset["ram_variant"] for asset in manifest["assets"]}, {"ddr3", "ddr4"})
        self.assertTrue(all(len(asset["sha256"]) == 64 for asset in manifest["assets"]))

    def test_historical_rocknix_assets_keep_release_specific_checksums(self):
        releases = load_release_manifests(ROOT / "catalog" / "releases")
        historical = [item for item in releases if item["os_id"] == "rocknix" and item["tag"] != "20261101"]
        self.assertEqual(len(historical), 5)
        for manifest in historical:
            self.assertTrue(all(len(asset["sha256"]) == 64 for asset in manifest["assets"]))
            self.assertTrue(manifest["validation"]["dtb_match_required"])

    def test_legacy_knulli_images_require_local_checksum_verification(self):
        releases = load_release_manifests(ROOT / "catalog" / "releases")
        legacy = [item for item in releases if item["os_id"] == "knulli" and item["channel"] == "legacy"]
        self.assertEqual(len(legacy), 4)
        for manifest in legacy:
            self.assertIsNone(manifest["asset"]["sha256"])
            self.assertIn("sha256_policy", manifest["asset"])
            self.assertTrue(manifest["validation"]["hardware_revision_required"])

    def test_muos_archive_is_history_only_until_provider_asset_is_resolved(self):
        history = json.loads((ROOT / "catalog" / "release-history" / "muos.json").read_text())
        self.assertEqual(history["current"]["tag"], "2606.0")
        self.assertEqual(len(history["archived"]), 15)
        self.assertTrue(all(item["sha256"] is None for item in history["archived"]))
        self.assertTrue(all(item["asset_state"] == "provider_download_not_yet_resolved" for item in history["archived"]))

    def test_history_indexes_load_and_are_kept_separate_from_install_manifests(self):
        histories = load_release_history(ROOT / "catalog" / "release-history")
        self.assertEqual([item["os_id"] for item in histories], ["muos"])
        self.assertEqual(histories[0]["current"]["tag"], "2606.0")
        manifests = load_release_manifests(ROOT / "catalog" / "releases")
        self.assertFalse(any(item["os_id"] == "muos" for item in manifests))

    def test_release_source_requires_a_well_formed_https_origin(self):
        base = {"schema_version":1,"os_id":"example","tag":"1.0","channel":"stable",
                "source":"https://downloads.example.test/releases/1","device_family":"h700",
                "device":"test-device","installation_model":"full_image","validation":{},
                "asset":{"filename":"image.img.gz","sha256":"a"*64}}
        self.assertEqual(validate_release_manifest(base)["source"], base["source"])
        for invalid in ("https://", "https:///release", "https://user:secret@example.test/release",
                        "https://example.test:99999/release", "https://example.test/release\n",
                        "https://example.test/release\u202e"):
            with self.subTest(source=invalid), self.assertRaises(ReleaseCatalogError):
                validate_release_manifest({**base, "source": invalid})

    def test_release_manifest_rejects_malformed_identity_and_enum_types(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "rg35xx-h", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": "a" * 64}}
        invalid = (
            ("schema_version", True), ("os_id", "../rocknix"), ("tag", "2026\n"),
            ("channel", []), ("device_family", []), ("device", "../h700"),
            ("installation_model", []),
        )
        for field, value in invalid:
            with self.subTest(field=field, value=value), self.assertRaises(ReleaseCatalogError):
                validate_release_manifest({**base, field: value})

    def test_release_history_source_uses_the_strict_https_validator(self):
        history = {"schema_version": 1, "os_id": "muos", "source": "https:///missing-host",
                   "current": {"tag": "1.0"}, "archived": []}
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "muos.json").write_text(json.dumps(history), encoding="utf-8")
            with self.assertRaises(ReleaseCatalogError):
                load_release_history(Path(directory))

    def test_archived_release_page_rejects_embedded_credentials(self):
        history = {"schema_version": 1, "os_id": "muos", "source": "https://example.test/releases",
                   "current": {"tag": "1.0"},
                   "archived": [{"tag": "0.9", "release_page": "https://user:secret@example.test/0.9", "sha256": None}]}
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "muos.json").write_text(json.dumps(history), encoding="utf-8")
            with self.assertRaises(ReleaseCatalogError):
                load_release_history(Path(directory))

    def test_missing_checksum_policy_is_rejected(self):
        manifest = {"schema_version":1,"os_id":"example","tag":"1.0","channel":"stable","source":"https://example.com/release","device_family":"h700","device":"test-device","installation_model":"full_image","validation":{},"asset":{"filename":"image.img.gz","sha256":None}}
        with self.assertRaises(ReleaseCatalogError): validate_release_manifest(manifest)

    def test_asset_filename_rejects_paths_and_control_characters(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": "a" * 64}}
        for filename in ("../image.img", "..\\\\image.img", "/image.img",
                         "C:/image.img", "bad\\nname.img", "bad\\u202ename.img"):
            with self.subTest(filename=filename), self.assertRaises(ReleaseCatalogError):
                validate_release_manifest({**base, "asset": {**base["asset"], "filename": filename}})

    def test_release_loader_rejects_symlinked_manifest(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": "a" * 64}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "manifest.json"
            target.write_text(json.dumps(base), encoding="utf-8")
            alias = root / "alias.json"
            try:
                alias.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not supported on this runner")
            with self.assertRaises(ReleaseCatalogError):
                load_release_manifests(root)


    def test_release_loader_rejects_symlinked_parent_component(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": "a" * 64}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            catalog = real / "catalog"
            catalog.mkdir(parents=True)
            (catalog / "manifest.json").write_text(json.dumps(base), encoding="utf-8")
            alias = root / "alias"
            try:
                alias.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are not supported on this runner")
            with self.assertRaisesRegex(ReleaseCatalogError, "symlink component"):
                load_release_manifests(alias / "catalog")

    def test_release_loader_rejects_non_regular_json_entries(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFO creation is not supported on this runner")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            os.mkfifo(root / "pipe.json")
            with self.assertRaisesRegex(ReleaseCatalogError, "regular file"):
                load_release_manifests(root)


    def test_release_manifest_rejects_case_colliding_asset_names(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "assets": [{"filename": "Image.img", "sha256": "a" * 64},
                           {"filename": "image.IMG", "sha256": "b" * 64}]}
        with self.assertRaisesRegex(ReleaseCatalogError, "duplicate or case-colliding"):
            validate_release_manifest(base)

    def test_release_manifest_rejects_ambiguous_asset_fields(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img", "sha256": "a" * 64},
                "assets": [{"filename": "image.img", "sha256": "a" * 64}]}
        with self.assertRaisesRegex(ReleaseCatalogError, "either asset or assets"):
            validate_release_manifest(base)

    def test_release_manifest_rejects_excessive_asset_count(self):
        from rtbm.releases import MAX_RELEASE_ASSETS
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "assets": [{"filename": f"image-{index}.img", "sha256": "a" * 64}
                           for index in range(MAX_RELEASE_ASSETS + 1)]}
        with self.assertRaisesRegex(ReleaseCatalogError, "exceeds"):
            validate_release_manifest(base)

    def test_asset_filename_rejects_unicode_format_controls_and_non_nfc(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "test-device", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img", "sha256": "a" * 64}}
        for filename in ("image\u202e.gmi", "e\u0301.img"):
            with self.subTest(filename=filename), self.assertRaises(ReleaseCatalogError):
                validate_release_manifest({**base, "asset": {**base["asset"], "filename": filename}})

    def test_current_history_page_requires_valid_https_url_and_channel(self):
        base = {"schema_version": 1, "os_id": "muos", "source": "https://example.test/archive",
                "current": {"tag": "2606.0", "channel": "stable",
                            "release_page": "https://example.test/releases/2606.0"},
                "archived": []}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "muos.json"
            path.write_text(json.dumps(base), encoding="utf-8")
            self.assertEqual(load_release_history(Path(directory))[0]["current"]["tag"], "2606.0")
            for invalid in (
                {**base, "current": {**base["current"], "release_page": "https:///missing-host"}},
                {**base, "current": {**base["current"], "release_page": "https://user:pass@example.test/release"}},
                {**base, "current": {**base["current"], "channel": "preview"}},
                {**base, "current": {**base["current"], "tag": "../2606.0"}},
            ):
                path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.subTest(current=invalid["current"]), self.assertRaises(ReleaseCatalogError):
                    load_release_history(Path(directory))

    def test_history_schema_rejects_boolean_version_and_invalid_os_id(self):
        base = {"schema_version": 1, "os_id": "muos", "source": "https://example.test/archive",
                "current": {"tag": "2606.0", "channel": "stable",
                            "release_page": "https://example.test/releases/2606.0"},
                "archived": []}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "muos.json"
            for invalid in ({**base, "schema_version": True}, {**base, "os_id": "../muos"}):
                path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.subTest(schema=invalid["schema_version"], os_id=invalid["os_id"]), self.assertRaises(ReleaseCatalogError):
                    load_release_history(Path(directory))

class ChecksumPolicyTests(unittest.TestCase):
    def test_legacy_checksum_policy_requires_known_policy_and_safe_sidecar(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "legacy",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "rg35xx-h", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": None,
                          "sha256_policy": "download_upstream_sidecar_and_verify_or_calculate_local_sha256",
                          "checksum_sidecar": "image.img.gz.sha256"}}
        self.assertEqual(validate_release_manifest(base)["asset"]["checksum_sidecar"], "image.img.gz.sha256")
        invalid_assets = (
            {**base["asset"], "sha256_policy": "trust-upstream"},
            {**base["asset"], "sha256_policy": []},
            {**base["asset"], "checksum_sidecar": "../image.sha256"},
            {**base["asset"], "checksum_sidecar": "image.img.gz"},
            {key: value for key, value in base["asset"].items() if key != "checksum_sidecar"},
        )
        for asset in invalid_assets:
            with self.subTest(asset=asset), self.assertRaises(ReleaseCatalogError):
                validate_release_manifest({**base, "asset": asset})

    def test_local_checksum_policy_does_not_require_an_upstream_sidecar(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "rg35xx-h", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "image.img.gz", "sha256": None,
                          "sha256_policy": "calculate_on_download_and_store_local_verification"}}
        self.assertIsNone(validate_release_manifest(base)["asset"]["sha256"])


    def test_release_catalog_rejects_excessive_manifest_count_before_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(release_module.MAX_CATALOG_FILES + 1):
                (root / f"manifest-{index:03d}.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(
                ReleaseCatalogError,
                f"catalog exceeds {release_module.MAX_CATALOG_FILES} JSON files",
            ):
                load_release_manifests(root)


class CatalogDocumentBudgetTests(unittest.TestCase):
    def test_release_history_rejects_oversized_json_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_bytes(b'{"payload":"' + b"x" * 64 + b'"}')
            with unittest.mock.patch.object(release_module, "MAX_CATALOG_JSON_BYTES", 32):
                with self.assertRaisesRegex(ReleaseCatalogError, "exceeds 32-byte limit"):
                    load_release_history(Path(directory))

    def test_release_manifest_rejects_oversized_json_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "release.json"
            path.write_bytes(b'{"payload":"' + b"x" * 64 + b'"}')
            with unittest.mock.patch.object(release_module, "MAX_CATALOG_JSON_BYTES", 32):
                with self.assertRaisesRegex(ReleaseCatalogError, "exceeds 32-byte limit"):
                    load_release_manifests(Path(directory))



class UnicodeAssetFilenameBoundaryTests(unittest.TestCase):
    def _base(self, filenames):
        return {
            "schema_version": 1,
            "os_id": "example",
            "tag": "1.0",
            "channel": "stable",
            "source": "https://example.test/releases/1",
            "device_family": "h700",
            "device": "rg35xx-h",
            "installation_model": "full_image",
            "validation": {},
            "assets": [
                {"filename": name, "sha256": ("%064x" % (index + 1))}
                for index, name in enumerate(filenames)
            ],
        }

    def test_asset_filename_uses_utf8_byte_boundary(self):
        accepted = "é" * 127 + "a"  # 255 UTF-8 bytes
        self.assertEqual(
            validate_release_manifest(self._base([accepted]))["assets"][0]["filename"],
            accepted,
        )
        rejected = "é" * 128  # 256 UTF-8 bytes
        with self.assertRaisesRegex(ReleaseCatalogError, "safe single path component"):
            validate_release_manifest(self._base([rejected]))

    def test_asset_filenames_use_unicode_casefold_for_collisions(self):
        with self.assertRaisesRegex(ReleaseCatalogError, "duplicate or case-colliding"):
            validate_release_manifest(self._base(["Straße.img", "STRASSE.IMG"]))


if __name__ == "__main__":
    unittest.main()


class StrictCatalogJsonTests(unittest.TestCase):
    def test_asset_filename_is_limited_by_utf8_bytes(self):
        base = {"schema_version": 1, "os_id": "example", "tag": "1.0", "channel": "stable",
                "source": "https://example.test/releases/1", "device_family": "h700",
                "device": "rg35xx-h", "installation_model": "full_image", "validation": {},
                "asset": {"filename": "a" * 255, "sha256": "a" * 64}}
        self.assertEqual(validate_release_manifest(base)["asset"]["filename"], "a" * 255)
        with self.assertRaisesRegex(ReleaseCatalogError, "safe single path component"):
            validate_release_manifest({**base, "asset": {**base["asset"], "filename": "a" * 256}})

    def test_release_catalog_rejects_duplicate_json_keys_at_root_and_nested_levels(self):
        payloads = (
            '{"schema_version": 1, "schema_version": 1}',
            '{"schema_version": 1, "asset": {"filename": "safe.img", "filename": "other.img"}}',
        )
        for payload in payloads:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "manifest.json").write_text(payload, encoding="utf-8")
                with self.assertRaisesRegex(ReleaseCatalogError, "duplicate JSON object key"):
                    load_release_manifests(root)

    def test_release_history_rejects_duplicate_nested_json_keys(self):
        payload = '{"schema_version": 1, "os_id": "muos", "source": "https://example.test/archive", "current": {"tag": "1.0", "tag": "2.0"}, "archived": []}'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "history.json").write_text(payload, encoding="utf-8")
            with self.assertRaisesRegex(ReleaseCatalogError, "duplicate JSON object key"):
                load_release_history(root)


