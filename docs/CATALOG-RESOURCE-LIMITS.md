# Release Catalogue Resource Limits

The release catalogue and release-history index are trusted repository inputs, but they are still parsed at runtime and must have bounded cost.

- Each JSON document is read with a hard 1 MiB byte ceiling before UTF-8 decoding or JSON parsing.
- The reader consumes at most limit + 1 bytes, so a file that grows after a metadata check is still rejected.
- The existing catalogue loader separately rejects symlinked catalogue path components, symlink manifests and non-regular manifest files.
- Oversized documents fail with a `ReleaseCatalogError`; they are not truncated or partially interpreted.

This limit applies to both installable release manifests and provider-indexed history. It is not a download-size limit for OS images. Image transfer, checksum verification, device/profile matching and recovery remain separate gates.

## Verification

Host regression tests patch the byte ceiling to a small value and verify that both loader paths reject oversized JSON before parsing. These tests do not validate upstream availability or prove an H700 boot.
