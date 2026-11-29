import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.releases import (
    ReleaseCatalogError,
    load_release_history,
    load_release_manifests,
    validate_release_manifest,
)


def manifest(source="https://example.org/releases"):
    return {
        "schema_version": 1,
        "os_id": "example",
        "tag": "1.0",
        "channel": "stable",
        "source": source,
        "device_family": "h700",
        "device": "example-h700",
        "installation_model": "full_image",
        "validation": {},
        "asset": {
            "filename": "image.img.gz",
            "sha256": "0" * 64,
        },
    }


class CatalogPathSafetyTests(unittest.TestCase):
    def test_release_source_requires_clean_https_authority(self):
        invalid_sources = (
            "http://example.org/releases",
            "https:///missing-host",
            "https://user:password@example.org/releases",
            "https://example.org/releases#fragment",
            "https://example.org/releases\nX-Injected: yes",
        )
        for source in invalid_sources:
            with self.subTest(source=source):
                with self.assertRaises(ReleaseCatalogError):
                    validate_release_manifest(manifest(source))

    def test_release_source_rejects_malformed_or_out_of_range_ports(self):
        for source in (
            "https://example.org:invalid/releases",
            "https://example.org:65536/releases",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ReleaseCatalogError):
                    validate_release_manifest(manifest(source))

    def test_release_source_accepts_https_host_and_port(self):
        result = validate_release_manifest(
            manifest("https://releases.example.org:8443/h700")
        )
        self.assertEqual(
            result["source"], "https://releases.example.org:8443/h700"
        )

    def test_release_loader_rejects_symlinked_json_file(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            catalog = tmp_path / "catalog"
            catalog.mkdir()
            external = tmp_path / "outside.json"
            external.write_text(json.dumps(manifest()), encoding="utf-8")
            (catalog / "release.json").symlink_to(external)

            with self.assertRaisesRegex(ReleaseCatalogError, "regular files"):
                load_release_manifests(catalog)

    def test_release_loader_rejects_symlinked_subdirectory(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            catalog = tmp_path / "catalog"
            catalog.mkdir()
            external = tmp_path / "external"
            external.mkdir()
            (external / "release.json").write_text(
                json.dumps(manifest()), encoding="utf-8"
            )
            (catalog / "linked").symlink_to(external, target_is_directory=True)

            with self.assertRaisesRegex(
                ReleaseCatalogError, "symlinked catalog directories"
            ):
                load_release_manifests(catalog)

    def test_history_loader_rejects_a_symlinked_catalog_root(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            external = tmp_path / "history"
            external.mkdir()
            linked = tmp_path / "linked-history"
            linked.symlink_to(external, target_is_directory=True)

            with self.assertRaisesRegex(
                ReleaseCatalogError, "catalog directory must not be a symlink"
            ):
                load_release_history(linked)



    def test_history_loader_rejects_symlinked_parent_component(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            real_parent = tmp_path / "real-parent"
            history = real_parent / "history"
            history.mkdir(parents=True)
            alias = tmp_path / "alias-parent"
            alias.symlink_to(real_parent, target_is_directory=True)

            with self.assertRaisesRegex(
                ReleaseCatalogError, "catalog path contains a symlink component"
            ):
                load_release_history(alias / "history")

if __name__ == "__main__":
    unittest.main()



    def test_release_loader_rejects_symlinked_parent_component(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            real_parent = tmp_path / "real-parent"
            catalog = real_parent / "catalog"
            catalog.mkdir(parents=True)
            external = tmp_path / "outside.json"
            external.write_text(json.dumps(manifest()), encoding="utf-8")
            (catalog / "release.json").write_text(
                external.read_text(encoding="utf-8"), encoding="utf-8"
            )
            alias = tmp_path / "alias-parent"
            alias.symlink_to(real_parent, target_is_directory=True)

            with self.assertRaisesRegex(
                ReleaseCatalogError, "catalog path contains a symlink component"
            ):
                load_release_manifests(alias / "catalog")
