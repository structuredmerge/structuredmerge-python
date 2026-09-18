# Python native-layer evidence

Local Linux CPython 3.14.2, LibCST 1.9.0, generated core 0.2.0. No package or
repository changes have been pushed or published by this bootstrap.

`scripts/check_artifacts.py` builds a source distribution, extracts it into a
fresh directory and builds the wheel there. The isolated consumer contains only
the native-layer tests, not kernel test helpers. Nine installed tests pass:
provider identity/probes, Rust-composed independent edits, conflicts, directional
merge, analyze/diff and exact Unicode/BOM/CRLF/no-final-newline preservation,
redacted syntax failure, unsupported layouts/encoding and extension opt-in.
Eleven archive/cleanup tests pass, including rejected licenses, extra payload,
binary-wheel metadata, changed dependencies and failed-environment cleanup.
Facade archive checks also reject forced provider dependencies and missing extra
declarations, while accepting equivalent single/double-quoted extra markers.
Failure injection also verifies that an ENOSPC error while writing the report
cannot skip environment cleanup, and that one failed removal does not skip the
remaining environments. Removal failures surface the exact paths for recovery;
forced process termination and filesystem permission failures cannot guarantee
complete teardown. These tests simulate failures without consuming disk space.

Retained artifacts and report:

- `tmp/libcst-artifact-hi4pxv7u/report.json`
- `tmp/libcst-artifact-hi4pxv7u/dist/structuredmerge_libcst-0.1.0-py3-none-any.whl`
- Provider wheel SHA-256: `bfdeb8a42edad44a02cedfa4348050fb40087eca3537feb89a0a51952396957c`
- Source distribution SHA-256: `2c0ca3eb96c9fef3227330ced15777bf4b75d0b0a0009ca9eabedb658ff8f8c5`
- Core wheel SHA-256: `0a7a441b5ba2ea6784fe69769af2b65f5d788323ecf505266511cd08eb29927c`

The `structuredmerge` 0.1.0 facade also builds from its self-contained sdist.
Three installed core-only tests pass before either LibCST package is installed:
installed module provenance, generated API/control identity and actionable
missing-extra failure without registry mutation. That install uses `--no-index`.
Installing the facade's `libcst` extra with the explicit local provider wheel
then passes thirteen tests (nine provider, four facade). The facade tests cover
side-effect-free import/reload, a Rust-owned merge, duplicate-registration
rejection without replacing the host, and propagation of transitive import
failures. Both install configurations pass `pip check`.

- Facade wheel: `tmp/libcst-artifact-hi4pxv7u/dist/structuredmerge-0.1.0-py3-none-any.whl`
- Facade wheel SHA-256: `8883aeed3a56a988e90def22daf0050e6840600b10eade5a59f8ee3a66f59263`
- Facade sdist SHA-256: `78bf7046e6cd4eafe8d557d1e091d18b7eca899ea6fcf11a5140a30fca6a6ff0`
- Logs: `tmp/facade-artifacts-final.log`, `tmp/facade-packaging-tests.log`.

Both license files match the repository originals byte-for-byte in the facade
source and installed-artifact archive checks. Provider/core digests are unchanged;
the earlier kernel boundary/generated-suite evidence below still applies to those
exact artifacts. It is not a new full-kernel test run through the facade.

The kernel's `check_core_python_artifact.py --provider-wheel` gate passes all
55 boundary tests, 113 generated e2e tests and 114 generated test-app tests with
this same installed provider wheel. Only test instrumentation comes from the
kernel's copied helper; its conformance projector is not the callback provider.
Evidence: kernel `tmp/libcst-installed-provider.log` and
`tmp/core-python-artifact-k0rz7qas/report.json`. All 41 kernel tooling tests pass.
The original conformance projector remains a separately selectable regression
oracle; this package does not import it or the kernel source tree.

CI is authored for Python 3.10/3.14 on Linux against kernel dependency head,
including source-artifact and full installed-kernel suites. It has not run on
GitHub. The local kernel integration commits must be available there first.
Cross-platform/minimum-runtime evidence, released-core compatibility testing,
registry installation, release provenance and publication remain open. The
`structuredmerge` facade is now implemented locally; the `smorg-py` executable
is not implemented. No default
provider or semantic-authority change is made. Projection remains limited to
the existing native-declarations profile; unsupported syntax fails in Rust's
profile checks rather than gaining unverified merge support.

Temporary build/consumer environments are removed after each run. Small reports
and the verified native wheel/sdist remain. No kernel compilation was needed.
