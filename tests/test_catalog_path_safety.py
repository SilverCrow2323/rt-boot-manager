import json
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    "source",
    [
        "http://example.org/releases",
        "https:///missing-host",
        "https://user:password@example.org/releases",
        "https://example.org/releases#fragment",
        "https://example.org/releases\nX-Injected: yes",
    ],
)
def test_release_source_requires_clean_https_authority(source):
    with pytest.raises(ReleaseCatalogError):
        validate_release_manifest(manifest(source))


def test_release_source_accepts_https_host_and_port():
    result = validate_release_manifest(manifest("https://releases.example.org:8443/h700"))
    assert result["source"] == "https://releases.example.org:8443/h700"


def test_release_loader_rejects_symlinked_json_file(tmp_path):
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    external = tmp_path / "outside.json"
    external.write_text(json.dumps(manifest()), encoding="utf-8")
    (catalog / "release.json").symlink_to(external)

    with pytest.raises(ReleaseCatalogError, match="regular files"):
        load_release_manifests(catalog)


def test_release_loader_rejects_symlinked_subdirectory(tmp_path):
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    (external / "release.json").write_text(json.dumps(manifest()), encoding="utf-8")
    (catalog / "linked").symlink_to(external, target_is_directory=True)

    with pytest.raises(ReleaseCatalogError, match="symlinked catalog directories"):
        load_release_manifests(catalog)


def test_history_loader_rejects_a_symlinked_catalog_root(tmp_path):
    external = tmp_path / "history"
    external.mkdir()
    linked = tmp_path / "linked-history"
    linked.symlink_to(external, target_is_directory=True)

    with pytest.raises(ReleaseCatalogError, match="catalog directory must not be a symlink"):
        load_release_history(linked)
