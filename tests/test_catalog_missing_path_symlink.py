import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtbm.releases import ReleaseCatalogError, load_release_history, load_release_manifests


class MissingCatalogSymlinkParentTests(unittest.TestCase):
    def _linked_missing_leaf(self, root: Path, leaf: str) -> Path:
        real_parent = root / "real-parent"
        real_parent.mkdir()
        alias_parent = root / "alias-parent"
        try:
            alias_parent.symlink_to(real_parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks are unavailable on this platform")
        return alias_parent / leaf

    def test_release_manifest_loader_rejects_missing_leaf_beneath_symlink_parent(self):
        with TemporaryDirectory() as directory:
            path = self._linked_missing_leaf(Path(directory), "missing-releases")
            with self.assertRaisesRegex(ReleaseCatalogError, "symlink component"):
                load_release_manifests(path)

    def test_release_history_loader_rejects_missing_leaf_beneath_symlink_parent(self):
        with TemporaryDirectory() as directory:
            path = self._linked_missing_leaf(Path(directory), "missing-history")
            with self.assertRaisesRegex(ReleaseCatalogError, "symlink component"):
                load_release_history(path)


if __name__ == "__main__":
    unittest.main()
