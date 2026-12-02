"""Release manifest validation and loading."""

from __future__ import annotations

import json
import re
import stat
import unicodedata
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from typing import Any

SHA256 = re.compile(r"^[0-9a-f]{64}$")
MAX_RELEASE_ASSETS = 64
MAX_ASSET_FILENAME_BYTES = 255
MAX_CATALOG_JSON_BYTES = 1024 * 1024
MAX_CATALOG_FILES = 256
CHECKSUM_POLICIES = frozenset({
    "download_upstream_sidecar_and_verify_or_calculate_local_sha256",
    "calculate_on_download_and_store_local_verification",
})
OS_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
DEVICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")


class ReleaseCatalogError(ValueError):
    """An OS release manifest is invalid."""


def _unique_json_object(pairs):
    """Build a JSON object while rejecting duplicate keys at every depth."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _validate_https_url(value: Any, context: str) -> None:
    """Reject malformed or credential-bearing HTTPS metadata URLs."""
    if (
        not isinstance(value, str)
        or not value.startswith("https://")
        or any(character.isspace() or unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in value)
    ):
        raise ReleaseCatalogError(f"{context}: URL must be an absolute HTTPS URL")
    try:
        parsed = urlsplit(value)
        parsed.port  # Force validation of malformed or out-of-range ports.
    except ValueError as exc:
        raise ReleaseCatalogError(f"{context}: invalid HTTPS URL") from exc
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
        raise ReleaseCatalogError(f"{context}: URL must have a host and must not contain credentials")


def _validate_asset_filename(value: Any, context: str) -> str:
    """Accept a single portable filename, never a path or a control-bearing label."""
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or value in {".", ".."}
        or any(character in value for character in ("/", "\\", ":"))
        or any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in value)
        or value != unicodedata.normalize("NFC", value)
        or len(value.encode("utf-8")) > MAX_ASSET_FILENAME_BYTES
        or PurePosixPath(value).name != value
    ):
        raise ReleaseCatalogError(f"{context}: asset filename must be a safe single path component")
    return value


def default_release_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "catalog" / "releases"


def _validate_identifier(value: Any, pattern: re.Pattern[str], context: str) -> None:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ReleaseCatalogError(f"{context}: invalid identifier")


def validate_release_manifest(data: Any, source: str = "<memory>") -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ReleaseCatalogError(f"{source}: release manifest must be an object")
    required = {"schema_version", "os_id", "tag", "channel", "source", "device_family", "device", "installation_model", "validation"}
    missing = sorted(required - data.keys())
    if missing:
        raise ReleaseCatalogError(f"{source}: missing fields: {', '.join(missing)}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ReleaseCatalogError(f"{source}: unsupported schema_version")
    _validate_identifier(data["os_id"], OS_ID_RE, f"{source}: os_id")
    _validate_identifier(data["tag"], TAG_RE, f"{source}: tag")
    _validate_identifier(data["device_family"], DEVICE_ID_RE, f"{source}: device_family")
    _validate_identifier(data["device"], DEVICE_ID_RE, f"{source}: device")
    if not isinstance(data["channel"], str) or data["channel"] not in {"stable", "legacy", "beta", "nightly"}:
        raise ReleaseCatalogError(f"{source}: invalid channel")
    release_source = data["source"]
    _validate_https_url(release_source, f"{source}: source")
    if not isinstance(data["installation_model"], str) or data["installation_model"] not in {"full_image", "delta_update", "rootfs_bundle", "manual"}:
        raise ReleaseCatalogError(f"{source}: invalid installation_model")
    if not isinstance(data["validation"], dict):
        raise ReleaseCatalogError(f"{source}: validation block must be an object")

    assets = data.get("assets")
    asset = data.get("asset")
    if assets is not None and asset is not None:
        raise ReleaseCatalogError(f"{source}: use either asset or assets, not both")
    if assets is None and asset is None:
        raise ReleaseCatalogError(f"{source}: asset or assets is required")
    asset_list = assets if assets is not None else [asset]
    if not isinstance(asset_list, list) or not asset_list:
        raise ReleaseCatalogError(f"{source}: assets must be a non-empty list")
    if len(asset_list) > MAX_RELEASE_ASSETS:
        raise ReleaseCatalogError(f"{source}: release exceeds {MAX_RELEASE_ASSETS} assets")
    seen_filenames: set[str] = set()
    for entry in asset_list:
        if not isinstance(entry, dict):
            raise ReleaseCatalogError(f"{source}: every asset must be an object")
        filename = _validate_asset_filename(entry.get("filename"), source)
        folded_filename = filename.casefold()
        if folded_filename in seen_filenames:
            raise ReleaseCatalogError(f"{source}: duplicate or case-colliding asset filename: {filename}")
        seen_filenames.add(folded_filename)
        digest = entry.get("sha256")
        if digest is not None:
            if not isinstance(digest, str) or not SHA256.fullmatch(digest):
                raise ReleaseCatalogError(f"{source}: invalid SHA-256 for {filename}")
        else:
            policy = entry.get("sha256_policy")
            if not isinstance(policy, str) or policy not in CHECKSUM_POLICIES:
                raise ReleaseCatalogError(f"{source}: unsupported or missing checksum policy for {filename}")
            if policy == "download_upstream_sidecar_and_verify_or_calculate_local_sha256":
                sidecar = _validate_asset_filename(entry.get("checksum_sidecar"), f"{source}: checksum sidecar")
                if sidecar.casefold() == filename.casefold():
                    raise ReleaseCatalogError(f"{source}: checksum sidecar must differ from the image filename")
            elif entry.get("checksum_sidecar") is not None:
                raise ReleaseCatalogError(f"{source}: local-verification policy must not declare an upstream sidecar")
    return data


def _read_catalog_json(path: Path, label: str) -> Any:
    """Read one bounded UTF-8 catalogue document before parsing it."""
    try:
        with path.open("rb") as stream:
            payload = stream.read(MAX_CATALOG_JSON_BYTES + 1)
    except OSError as exc:
        raise ReleaseCatalogError(f"{path}: cannot read {label} JSON: {exc}") from exc
    if len(payload) > MAX_CATALOG_JSON_BYTES:
        raise ReleaseCatalogError(
            f"{path}: {label} JSON exceeds {MAX_CATALOG_JSON_BYTES}-byte limit"
        )
    try:
        return json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ReleaseCatalogError(f"{path}: cannot decode {label} JSON: {exc}") from exc


def default_history_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "catalog" / "release-history"


def _catalog_files(directory: Path, label: str):
    absolute = directory.absolute()
    for component in reversed((absolute, *absolute.parents)):
        if component.is_symlink():
            raise ReleaseCatalogError(
                f"{directory}: {label} catalog path contains a symlink component"
            )
    if not directory.is_dir():
        return []
    paths = []
    for path in sorted(directory.rglob("*.json")):
        if len(paths) >= MAX_CATALOG_FILES:
            raise ReleaseCatalogError(
                f"{directory}: {label} catalog exceeds {MAX_CATALOG_FILES} JSON files"
            )
        if path.is_symlink():
            raise ReleaseCatalogError(f"{path}: {label} manifest must not be a symlink")
        try:
            mode = path.lstat().st_mode
        except OSError as exc:
            raise ReleaseCatalogError(f"{path}: cannot inspect {label} manifest: {exc}") from exc
        if not stat.S_ISREG(mode):
            raise ReleaseCatalogError(f"{path}: {label} manifest must be a regular file")
        paths.append(path)
    return paths


def load_release_history(history_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load provider-indexed release history that is not yet an installable manifest."""
    directory = history_dir or default_history_dir()
    histories: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in _catalog_files(directory, "release history"):
        data = _read_catalog_json(path, "release history")
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise ReleaseCatalogError(f"{path}: invalid release history schema")
        os_id = data.get("os_id")
        if not isinstance(os_id, str) or not OS_ID_RE.fullmatch(os_id) or os_id in seen:
            raise ReleaseCatalogError(f"{path}: invalid or duplicate history os_id")
        _validate_https_url(data.get("source"), f"{path}: history source")
        current = data.get("current")
        archived = data.get("archived")
        if not isinstance(current, dict):
            raise ReleaseCatalogError(f"{path}: history needs a current release object")
        current_tag = current.get("tag")
        _validate_identifier(current_tag, TAG_RE, f"{path}: current release tag")
        current_channel = current.get("channel")
        if not isinstance(current_channel, str) or current_channel not in {"stable", "legacy", "beta", "nightly"}:
            raise ReleaseCatalogError(f"{path}: invalid current release channel")
        _validate_https_url(current.get("release_page"), f"{path}: current release page")
        current_digest = current.get("sha256")
        if current_digest is not None and (not isinstance(current_digest, str) or not SHA256.fullmatch(current_digest)):
            raise ReleaseCatalogError(f"{path}: invalid current release SHA-256")
        if not isinstance(archived, list):
            raise ReleaseCatalogError(f"{path}: archived releases must be a list")
        tags = {current_tag}
        for entry in archived:
            if not isinstance(entry, dict):
                raise ReleaseCatalogError(f"{path}: archived release entry must be an object")
            tag = entry.get("tag")
            _validate_identifier(tag, TAG_RE, f"{path}: archived release tag")
            if tag in tags:
                raise ReleaseCatalogError(f"{path}: invalid or duplicate archived release tag")
            channel = entry.get("channel")
            if channel is not None and (not isinstance(channel, str) or channel not in {"stable", "legacy", "beta", "nightly"}):
                raise ReleaseCatalogError(f"{path}: invalid archived release channel for {tag}")
            _validate_https_url(entry.get("release_page"), f"{path}: archived release page for {tag}")
            if entry.get("sha256") is not None and (
                not isinstance(entry["sha256"], str) or not SHA256.fullmatch(entry["sha256"])
            ):
                raise ReleaseCatalogError(f"{path}: invalid archived release SHA-256")
            if entry.get("asset_state") is not None and not isinstance(entry["asset_state"], str):
                raise ReleaseCatalogError(f"{path}: invalid archived asset state for {tag}")
            tags.add(tag)
        seen.add(os_id)
        histories.append(data)
    return histories


def load_release_manifests(release_dir: Path | None = None) -> list[dict[str, Any]]:
    directory = release_dir or default_release_dir()
    manifests: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for path in _catalog_files(directory, "release"):
        data = _read_catalog_json(path, "release")
        manifest = validate_release_manifest(data, str(path.relative_to(directory)))
        key = (manifest["os_id"], manifest["tag"])
        if key in seen:
            raise ReleaseCatalogError(f"{path}: duplicate release {key}")
        seen.add(key)
        manifests.append(manifest)
    return manifests
