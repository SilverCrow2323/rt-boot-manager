# Roadmap

This roadmap distinguishes implemented host-side foundations from unvalidated device boot work.

## M0 — Repository and safety foundation

- [x] Define Rt:BOOT MANAGER and SGRUB naming.
- [x] Establish profile schema and OS catalogue.
- [x] Document H700 boot-chain boundaries.
- [x] Document muOS user-init asynchronous behavior.
- [x] Make phase-0 CLI read-only.
- [x] Enforce that no profile can enable bootloader writes.
- [x] Add CI for catalogue validation, tests and shell syntax.

## M1 — Device inventory and release catalogue

- [x] Read device-tree model / compatible, CPU description and memory total.
- [x] Keep RAM technology and panel revision unknown unless positively identified.
- [x] Add initial muOS, ROCKNIX and KNULLI profiles.
- [x] Add Stock OS, Stock OS MOD, GarlicOS 2, MinUI and disabled MinOS research entry.
- [x] Add ROCKNIX 20261101 DDR3/DDR4 manifests, SHA-256 and DTB mapping.
- [x] Add KNULLI Scarab 20260511 H700 image manifest.
- [x] Add release-manifest validation.
- [x] Validate current and archived release-history tags, channels, HTTPS release pages and optional SHA-256 metadata.
- [x] Retain five earlier ROCKNIX H700 releases with release-specific asset checksums.
- [x] Retain four legacy KNULLI RG35XX H release records with explicit checksum-verification requirements.
- [x] Index the 15 archived muOS releases without inventing provider URLs, image filenames or checksums.
- [x] Generate one native release table from stable manifests and separate history indexes.
- [ ] Resolve and verify exact muOS archive downloads for RG35XX H.
- [ ] Verify KNULLI legacy checksum sidecars against downloaded images.
- [ ] Build upstream release resolver with signed-source / asset / checksum verification.
- [ ] Probe RG35XX H RAM variant and panel/PCB revision on physical hardware.

## M2 — SGRUB interface

- [x] Implement renderer-independent controller/menu state.
- [x] Put muOS, ROCKNIX and KNULLI first.
- [x] Implement selection, confirm, cancel, default profile and timeout state.
- [x] Build the first 640x480 SDL2 graphical profile-browser renderer.
- [x] Generate native SGRUB profile data from the canonical OS catalogue.
- [x] Add a muOS application archive builder for the profile-browser preview.
- [x] Add optional SDL controller database loading and input diagnostics.
- [x] Add a native read-only release-history/version screen for muOS, ROCKNIX and KNULLI.
- [x] Add session-only release pin selection and reset controls.
- [x] Add a read-only diagnostics screen for device tree, reported memory, SDL output and controller presence.
- [ ] Persist per-OS release pins and connect them to validated installation plans.
- [ ] Refine the SPDW visual system and release detail presentation.
- [ ] Add compatibility-aware update selection after physical hardware detection.
- [x] Add read-only hardware and input diagnostics screen.
- [ ] Add status and recovery screens.
- [ ] Test framebuffer, controller mapping and clean return to muOS on RG35XX H.
- [ ] Implement and validate a real boot adapter before enabling any boot action.

## M3 — muOS integration

- [x] Add an inert, opt-in muOS user-init hook scaffold.
- [x] Require the user to enable muOS User Init Scripts and a separate SGRUB marker.
- [x] Provide a separate manually launched muOS SDL2 application preview.
- [ ] Implement tested display/input hand-off for a post-kernel selector.
- [ ] Implement controlled reboot request after a native boot entry has been separately validated.
- [ ] Package a reversible muOS integration installer and removal path.

## M4 — Shared-kernel and legacy adapters

- [ ] Inspect GarlicOS image, rootfs and matching init-template versions end-to-end.
- [ ] Inspect MinUI exact RG35XX H legacy payload and launcher chain.
- [ ] Implement read-only inventory and dry-run adapters.
- [ ] Verify Stock dmenu hand-off and Stock OS fallback without overwriting recovery files.

## M5 — Native pre-kernel multi-boot research

- [ ] Extract and compare exact Stock, muOS, ROCKNIX and KNULLI H700 images.
- [ ] Map Boot0, boot-package, U-Boot, env.img, kernel, initramfs and DTB per release.
- [ ] Determine whether a chain-loadable U-Boot menu is feasible on the exact RG35XX H board.
- [ ] Prototype only against a disposable test card.
- [ ] Design a verified byte-accurate backup and independent restore procedure.
- [ ] Test switching between ROCKNIX mainline and KNULLI BSP kernels.
- [ ] Test cold boot, warm reboot, sleep/wake, power-loss recovery and firmware update interactions.

## M6 — Installer and release

- [ ] Implement write operations only after M5 recovery validation.
- [ ] Keep Stock OS or a separately validated recovery entry available at all times.
- [ ] Add a signed installation plan, explicit target-card confirmation and post-write read-back verification.
- [ ] Publish installable packages, checksums, documentation and supported-device matrix.
- [ ] Certify each supported board/RAM/panel combination independently.

## Release gates

A profile is not “bootable” merely because an upstream image exists or a dry-run plan can be generated.

A profile may be marked **validated** only after:

1. correct hardware variant is positively established;
2. exact image and all boot artefacts are verified;
3. backup and recovery are tested;
4. cold boot and reboot are tested on a physical device;
5. return to the known-good system is verified.

Native multiboot remains experimental until the relevant release gates are complete.


## 2026-11-30 — release-source validation

- [x] Reject malformed HTTPS source URLs, missing hosts, embedded credentials, control/whitespace characters and invalid ports at manifest-load time.
- [x] Cover accepted and rejected source forms with a focused unit-test matrix.
- [ ] Resolve the exact muOS provider assets and verify downloaded bytes before promoting history entries to installable manifests.
- [ ] Keep hardware boot/recovery validation as a separate RG35XX H gate; URL validation does not make an image bootable.


## 2026-11-30 — release-history URL validation

- [x] Apply the same strict HTTPS parser to provider-index source URLs and archived release-page URLs.
- [x] Reject missing hosts, embedded credentials, control/whitespace characters and invalid ports in history metadata.
- [x] Add regression tests for malformed history sources and credential-bearing release pages.
- [ ] Resolve actual provider assets and verify downloaded bytes; metadata validation does not authenticate a publisher or prove bootability.


## 2026-12-01 — release catalogue filesystem safety

- [x] Require release asset filenames to be single portable path components; reject traversal, drive separators, control/format characters and non-NFC spellings.
- [x] Reject symlinked release/history directories and JSON manifest files before loading metadata.
- [x] Add regression coverage for unsafe asset filenames and symlinked manifests.
- [ ] Resolve actual muOS provider assets and validate checksum sidecars; catalogue path safety does not authenticate publishers or prove image bootability.

## 2026-12-01 — catalog path and file-type hardening

- [x] Reject symlinked ancestor components for both release and history catalog roots, not only a symlink at the final directory path.
- [x] Reject non-regular `*.json` entries before opening them, preventing a FIFO or other special file from blocking catalog loading.
- [x] Add host regressions for a symlinked parent and a FIFO manifest entry.
- [ ] Keep catalog validation separate from publisher authentication, checksum verification and physical boot validation.


## 2026-12-01 — release asset-list integrity

- [x] Reject manifests that ambiguously provide both `asset` and `assets`.
- [x] Bound each release to 64 declared assets before catalogue use.
- [x] Reject duplicate and case-colliding asset filenames before any download plan is built.
- [x] Add host regressions for ambiguous fields, filename collisions and asset-count overflow.
- [ ] Resolve exact upstream assets and verify downloaded bytes/checksums; metadata validation does not establish provider authenticity or bootability.


## 2026-12-01 — Unicode asset-name regression gate

- [x] Add explicit rejection coverage for bidirectional format controls and non-NFC asset filenames in release manifests.
- [x] Keep portable filename validation separate from checksum authenticity and publisher verification.
- [ ] Resolve the actual muOS provider assets and checksum sidecars before any history entry is promoted to an installable manifest.
- [ ] Complete RG35XX H/H700 boot and recovery validation; catalog tests do not establish bootability.

## 2026-12-01 — Unicode-safe release source URLs

- [x] Reject Unicode format and surrogate control categories in release and history source URLs, in addition to ASCII controls and whitespace.
- [x] Add a regression for a right-to-left override embedded in an HTTPS URL.
- [ ] Keep provider identity, asset digest verification and physical RG35XX H boot/recovery validation as separate release gates.


## 2026-12-02 — release manifest identity validation

- [x] Require exact integer schema versions; reject booleans and malformed enum types without leaking Python type errors.
- [x] Validate OS, device-family and device identifiers as bounded lowercase slugs, and release tags as bounded portable identifiers.
- [x] Add malformed-type, traversal-like identifier and control-character regression cases.
- [ ] Resolve muOS provider assets and verify downloaded bytes; keep physical H700 board, RAM, panel and recovery validation as independent release gates.


## 2026-12-02 — explicit checksum-less asset policies

- [x] Restrict checksum-less assets to two documented policies: upstream sidecar verification or local SHA-256 calculation on download.
- [x] Require a safe, distinct sidecar filename for the sidecar policy and reject unknown policy strings or contradictory metadata.
- [x] Add regression coverage for valid legacy metadata, unknown/type-invalid policies, missing sidecars and unsafe sidecar names.
- [ ] Resolve and verify actual upstream sidecar bytes for legacy images; local SHA-256 calculation must be stored and rechecked before installation. Metadata validation does not establish image integrity.


## 2026-12-02 — bounded release catalogue enumeration

- [x] Limit each release/history catalogue directory to 256 JSON manifests before parsing individual files.
- [x] Fail with a contextual catalogue error when the limit is exceeded instead of collecting an unbounded path list.
- [x] Add a host regression that exceeds the manifest-count budget and verifies early rejection.
- [ ] Keep provider URL resolution, downloaded asset checksum verification and RG35XX H boot/recovery testing as separate gates.


## 2026-12-02 — bounded asset names and unambiguous JSON

- [x] Reject release asset filenames longer than 255 UTF-8 bytes before any download plan is built.
- [x] Reject duplicate JSON object keys at every nesting level for both install manifests and release-history documents; last-key-wins parsing is no longer accepted.
- [x] Add boundary and root/nested duplicate-key regression fixtures for both catalogue loaders.
- [ ] Resolve and verify upstream asset bytes and checksum sidecars; complete physical RG35XX H/H700 boot and recovery qualification separately.
