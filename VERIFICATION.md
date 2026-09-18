# Python native-layer evidence

Local Linux CPython 3.10.19 and 3.14.2, LibCST 1.9.0, generated core 0.2.0. No package or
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

## Minimum-runtime verification

CPython 3.10.19 passes all eleven packaging tests and the sdist-to-wheel gate:
three core-only tests, thirteen facade/provider tests, and both `pip check`
runs. The interpreter was downloaded with `uv python install 3.10 --no-bin
--no-registry` to a job-owned repository scratch directory; the reported exact
version was 3.10.19. No default interpreter or shared runtime was changed.

The kernel gate separately passes all 55 boundary / 113 generated e2e / 114
test-app tests on that interpreter with the original core/provider wheel hashes
listed above. Evidence: kernel `tmp/python310-installed-provider.log` and
`tmp/core-python-artifact-xptfulby/report.json`. This directly exercises the ABI3
binding on its minimum supported CPython runtime, rather than inferring support
from the wheel filename.

The first 3.10 native rebuild had identical wheel members and extracted file
bytes to the 3.14 build, but differing compressed sizes and archive hashes.
Cross-interpreter bit-reproducible archives are not established. After updating
the package README runtime claims, the final 3.10 build/test run passed again:

- Report: `tmp/libcst-artifact-d2035oej/report.json`
- Logs: `tmp/python310-artifacts-final.log`, `tmp/python310-packaging-tests.log`
- Provider wheel SHA-256: `097d9ed0679fbd2990a59ac0b75a4343cc6fc3436c10a0966d02af4898ea9d21`
- Provider sdist SHA-256: `fe2f1b3c7940ae5f2060702688386ca32e3cdf26617c920d291ba8972f7a1156`
- Facade wheel SHA-256: `274d18a279e038cd4c52184d13e30d74de670f21d66b710c577bbcf54389c50e`
- Facade sdist SHA-256: `8df17d892cddb4e5f9577233f59633666dbf34bb079bc8774afae0dd2ec00f41`

Retain that final artifact set plus the earlier 3.14 set used in the cross-runtime
kernel gates. Remove intermediate duplicate archives and the temporary 88 MiB
interpreter. The tests do not prove every intermediate CPython minor, free-threaded
Python, alternative interpreters, Windows, macOS or other Linux/libc targets.

## Remaining gates

CI is authored for Python 3.10/3.14 on Linux against kernel dependency head,
including source-artifact and full installed-kernel suites. It has not run on
GitHub. The local kernel integration commits must be available there first.
Broader platform/runtime evidence, released-core compatibility testing,
registry installation, release provenance and publication remain open. The
`structuredmerge` facade is now implemented locally; the `smorg-py` executable
is not implemented. No default
provider or semantic-authority change is made. Projection remains limited to
the existing native-declarations profile; unsupported syntax fails in Rust's
profile checks rather than gaining unverified merge support.

Temporary build/consumer environments are removed after each run. Small reports
and the verified native wheel/sdist remain. No kernel compilation was needed.
