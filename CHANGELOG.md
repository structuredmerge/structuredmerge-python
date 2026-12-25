## [Unreleased]

### Fixed

- Require `structuredmerge-core` 0.6.0, the current core version. The 0.2.0 pin no longer matched the core wheel built in CI, so the installed-artifact check could not resolve.

- Require Python 3.11, as `structuredmerge-core` 0.6.0 does, and test 3.11 in place of 3.10.

- Always attempt artifact environment cleanup when report writing fails, including a full disk, and continue removing other environments after one removal error.

- Bound native-provider CI compilation to one Cargo job, disable core dumps, and always remove the dedicated compiler target after verification.

### Added

- Bootstrap the unpublished structuredmerge-libcst native parser package with typed core integration, exact-byte declaration projection, dual-license artifacts, sdist-to-wheel installed tests, and dep-heads CI.

- Add the unpublished structuredmerge Python facade with direct typed kernel API aliases and an explicitly registered optional LibCST extra; verify core-only and native-enabled sdist-built wheel installs.

- Expose generated registry-guarded workflow execution and source-free selection reports through the Python facade, with installed LibCST tests for Rust-owned operations, stale registrations, and cancellation.
