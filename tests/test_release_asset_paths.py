import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.releases import ReleaseCatalogError, validate_release_manifest


def manifest(assets):
    return {
        "schema_version": 1,
        "os_id": "example",
        "tag": "1.0",
        "channel": "stable",
        "source": "https://example.org/releases",
        "device_family": "h700",
        "device": "example-h700",
        "installation_model": "full_image",
        "validation": {},
        "assets": assets,
    }


class ReleaseAssetPathTests(unittest.TestCase):
    def test_asset_filename_must_be_a_single_safe_component(self):
        for filename in (
            "../escape.img",
            "/tmp/image.img",
            "nested/image.img",
            r"nested\image.img",
            ".",
            "..",
            "image\n.img",
        ):
            with self.subTest(filename=filename):
                with self.assertRaises(ReleaseCatalogError):
                    validate_release_manifest(
                        manifest([{"filename": filename, "sha256": "0" * 64}])
                    )

    def test_case_colliding_asset_names_are_rejected(self):
        assets = [
            {"filename": "Image.img", "sha256": "0" * 64},
            {"filename": "image.IMG", "sha256": "1" * 64},
        ]
        with self.assertRaises(ReleaseCatalogError):
            validate_release_manifest(manifest(assets))

    def test_distinct_plain_asset_names_remain_valid(self):
        assets = [
            {"filename": "rocknix-ddr3.img.gz", "sha256": "0" * 64},
            {"filename": "rocknix-ddr4.img.gz", "sha256": "1" * 64},
        ]
        self.assertEqual(validate_release_manifest(manifest(assets))["assets"], assets)


if __name__ == "__main__":
    unittest.main()
