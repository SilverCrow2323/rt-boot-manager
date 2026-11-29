"""Release manifest validation and loading."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ReleaseCatalogError(ValueError):
    """An OS release manifest is invalid."""


def default_release_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "catalog" / "releases"


def _validate_https_url(value: Any, source: str, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ReleaseCatalogError(f"{source}: {label} must be a clean HTTPS URL")
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        # Accessing .port also forces urllib to reject malformed port syntax.
        _ = parsed.port
    except ValueError as exc:
        raise ReleaseCatalogError(f"{source}: invalid {label}: {exc}") from exc
    if (
        parsed.scheme.lower() != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise ReleaseCatalogError(
            f"{source}: {label} must use HTTPS with a host and no user-info or fragment"
        )
    return value


def _iter_catalog_json(directory: Path):
    """Yield regular JSON files without following symlinked catalog paths."""
    requested = Path(os.path.abspath(os.fspath(directory)))
    current = Path(requested.anchor)
    for component in requested.parts[1:]:
        current = current / component
        if current.is_symlink():
            if current == requested:
                raise ReleaseCatalogError(
                    f"{current}: catalog directory must not be a symlink"
                )
            raise ReleaseCatalogError(
                f"{current}: catalog path contains a symlink component"
            )
    if not requested.is_dir():
        return
    base = requested.resolve()
    for current, dirnames, filenames in os.walk(base, followlinks=False):
        current_path = Path(current)
        for dirname in dirnames:
            candidate = current_path / dirname
            if candidate.is_symlink():
                raise ReleaseCatalogError(
                    f"{candidate}: symlinked catalog directories are not allowed"
                )
        for filename in filenames:
            path = current_path / filename
            if path.suffix.lower() != ".json":
                continue
            if path.is_symlink() or not path.is_file():
                raise ReleaseCatalogError(
                    f"{path}: catalog entries must be regular files"
                )
            try:
                path.resolve(strict=True).relative_to(base)
            except (OSError, ValueError) as exc:
                raise ReleaseCatalogError(
                    f"{path}: catalog path escapes its configured directory"
                ) from exc
            yield path


def validate_release_manifest(data: Any, source: str = "<memory>") -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ReleaseCatalogError(f"{source}: release manifest must be an object")
    required = {"schema_version", "os_id", "tag", "channel", "source", "device_family", "device", "installation_model", "validation"}
    missing = sorted(required - data.keys())
    if missing:
        raise ReleaseCatalogError(f"{source}: missing fields: {', '.join(missing)}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ReleaseCatalogError(f"{source}: unsupported schema_version")
    if not isinstance(data["os_id"], str) or not data["os_id"]:
        raise ReleaseCatalogError(f"{source}: invalid os_id")
    if not isinstance(data["tag"], str) or not data["tag"]:
        raise ReleaseCatalogError(f"{source}: invalid tag")
    channel = data["channel"]
    if not isinstance(channel, str) or channel not in {"stable", "legacy", "beta", "nightly"}:
        raise ReleaseCatalogError(f"{source}: invalid channel")
    _validate_https_url(data["source"], source, "source")
    installation_model = data["installation_model"]
    if not isinstance(installation_model, str) or installation_model not in {"full_image", "delta_update", "rootfs_bundle", "manual"}:
        raise ReleaseCatalogError(f"{source}: invalid installation_model")
    if not isinstance(data["validation"], dict):
        raise ReleaseCatalogError(f"{source}: validation block must be an object")

    assets = data.get("assets")
    asset = data.get("asset")
    if assets is None and asset is None:
        raise ReleaseCatalogError(f"{source}: asset or assets is required")
    asset_list = assets if assets is not None else [asset]
    if not isinstance(asset_list, list) or not asset_list:
        raise ReleaseCatalogError(f"{source}: assets must be a non-empty list")
    seen_filenames: set[str] = set()
    for entry in asset_list:
        if not isinstance(entry, dict) or not isinstance(entry.get("filename"), str) or not entry["filename"]:
            raise ReleaseCatalogError(f"{source}: every asset needs a filename")
        filename = entry["filename"]
        if (
            filename in {".", ".."}
            or "/" in filename
            or "\\" in filename
            or filename != filename.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in filename)
        ):
            raise ReleaseCatalogError(
                f"{source}: asset filename must be a plain filename: {filename!r}"
            )
        folded_filename = filename.casefold()
        if folded_filename in seen_filenames:
            raise ReleaseCatalogError(
                f"{source}: duplicate or case-colliding asset filename: {filename!r}"
            )
        seen_filenames.add(folded_filename)
        digest = entry.get("sha256")
        if digest is not None and (not isinstance(digest, str) or not SHA256.fullmatch(digest)):
            raise ReleaseCatalogError(f"{source}: invalid SHA-256 for {filename}")
        if digest is None and not entry.get("sha256_policy"):
            raise ReleaseCatalogError(f"{source}: missing checksum policy for {filename}")
    return data


def default_history_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "catalog" / "release-history"


def load_release_history(history_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load provider-indexed release history that is not yet an installable manifest."""
    directory = history_dir or default_history_dir()
    # Let _iter_catalog_json inspect every lexical path component before
    # deciding that a missing directory represents an empty catalogue.
    histories: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in sorted(_iter_catalog_json(directory)):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ReleaseCatalogError(f"{path}: cannot read history JSON: {exc}") from exc
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ReleaseCatalogError(f"{path}: invalid release history schema")
        os_id = data.get("os_id")
        if not isinstance(os_id, str) or not os_id or os_id in seen:
            raise ReleaseCatalogError(f"{path}: invalid or duplicate history os_id")
        _validate_https_url(data.get("source"), str(path), "history source")
        current = data.get("current")
        archived = data.get("archived")
        if not isinstance(current, dict) or not isinstance(current.get("tag"), str):
            raise ReleaseCatalogError(f"{path}: history needs a current release tag")
        if not isinstance(archived, list):
            raise ReleaseCatalogError(f"{path}: archived releases must be a list")
        tags = {current["tag"]}
        for entry in archived:
            if not isinstance(entry, dict):
                raise ReleaseCatalogError(f"{path}: archived release entry must be an object")
            tag = entry.get("tag")
            page = entry.get("release_page")
            if not isinstance(tag, str) or not tag or tag in tags:
                raise ReleaseCatalogError(f"{path}: invalid or duplicate archived release tag")
            _validate_https_url(page, str(path), "archived release page")
            if entry.get("sha256") is not None and (
                not isinstance(entry["sha256"], str) or not SHA256.fullmatch(entry["sha256"])
            ):
                raise ReleaseCatalogError(f"{path}: invalid archived release SHA-256")
            tags.add(tag)
        seen.add(os_id)
        histories.append(data)
    return histories


def load_release_manifests(release_dir: Path | None = None) -> list[dict[str, Any]]:
    directory = release_dir or default_release_dir()
    # _iter_catalog_json checks symlinked parents before treating a missing
    # leaf as an empty catalogue.
    manifests: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for path in sorted(_iter_catalog_json(directory)):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ReleaseCatalogError(f"{path}: cannot read JSON: {exc}") from exc
        manifest = validate_release_manifest(data, str(path.relative_to(directory)))
        key = (manifest["os_id"], manifest["tag"])
        if key in seen:
            raise ReleaseCatalogError(f"{path}: duplicate release {key}")
        seen.add(key)
        manifests.append(manifest)
    return manifests
