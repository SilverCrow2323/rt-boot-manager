# Release Qualification — Rt Boot Manager

This document separates automated catalog correctness from device qualification. Passing CI is necessary but does not authorize a boot or recovery release.

## Product boundary

Rt Boot Manager is the muOS-oriented boot/profile and release-catalogue manager. It validates OS release metadata and device/profile compatibility before presenting an installation or recovery operation. It is not a general-purpose disk imager and must not infer device identity from a filename alone.

## Automated acceptance

A candidate must pass the repository CI workflow, including:

- release manifest schema and identifier validation;
- absolute HTTPS source validation with credentials and malformed ports rejected;
- portable single-component asset filenames, case-fold collision rejection and checksum-policy validation;
- bounded catalogue JSON size and manifest count;
- symlink, FIFO and non-regular manifest rejection;
- SGRUB code-generation, profile and state regression tests;
- launcher syntax and packaging checks available to CI.

Run the host suite from the repository root:

```sh
python -m unittest discover -s tests -v
```

## H700 device acceptance

A release candidate for RG35XX H/H700 must additionally record:

1. Exact device model/revision and firmware build.
2. TF1 and optional TF2 identity, filesystem and mount state.
3. Read-only profile/catalogue inspection before any write.
4. Backup verification and recovery-path availability.
5. Correct input mapping for the declared muOS version.
6. Controlled boot of each supported profile and a recovery test from a known-good backup.
7. Evidence bundle with timestamps, command output and artifact checksums.

No physical boot, write, backup restoration or recovery result may be inferred from GitHub Actions.

## Release blockers

- Any missing or ambiguous asset checksum policy.
- Unknown device identity or mismatched hardware revision.
- Symlinked, non-regular or over-budget catalogue inputs.
- A boot/recovery test without a verified backup.
- An uncompleted H700 qualification record.

## Release target

The next version remains **unassigned** until the release owner approves a version and the H700 evidence is complete. Do not create a tag or publish an image from this branch. Existing release tags remain unchanged.


## Unicode filename qualification

- Asset filename limits are measured in UTF-8 bytes, not Unicode code points; 255 bytes is accepted and 256 bytes is rejected.
- Duplicate detection uses Unicode case-folding so names such as Straße.img and STRASSE.IMG cannot collide on a case-insensitive target filesystem.
- The host suite must include both boundary regressions before release-catalog qualification is complete.
