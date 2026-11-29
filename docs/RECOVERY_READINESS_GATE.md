# Recovery readiness evidence gate

This document defines the minimum evidence required before Rt:BOOT MANAGER may
describe a recovery path as tested for a particular H700 board.

## Required device identity

A recovery record must identify all of the following from positive device
evidence: `device_id`, `board_revision`, `ram_variant` and `panel_revision`. Unknown or guessed
values keep the recovery gate blocked.

## Required backup and restore evidence

- A SHA-256 digest for the exact backup image or byte-range set.
- A successful read-back verification record.
- A restore test performed against the same target board identity.
- A stable restore-test evidence identifier.
- The independent recovery medium used by that test.

A checksum alone proves neither that the backup is complete nor that it can be
restored. A desktop simulation or host unit test is not a hardware restore test.

## Software gate

`rtbm.recovery.evaluate_recovery_readiness(device, backup)` checks the
record structure and fails closed when evidence is missing or inconsistent.
Its positive result is named `RECOVERY_EVIDENCE_READY` and still returns
`write_operations_enabled: false`. The function is an evidence gate, not a
backup or restore implementation.

## Release boundary

Bootloader, partition-table, U-Boot environment and image-writing operations
remain disabled until the exact board/RAM/panel combination has a verified
backup, a tested independent restore path, cold-boot/reboot evidence and a
known-good fallback. No hardware validation is claimed by the automated tests
for this module.
