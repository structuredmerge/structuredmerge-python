# structuredmerge-libcst

An explicitly registered LibCST `ParserHost` for `structuredmerge-core`.
No import-time registration, fallback selection, merge implementation, or CLI.

```python
import structuredmerge_core as core
from structuredmerge_libcst import LibCSTHost

generation = core.register_parser_host(LibCSTHost())
# Select backend "python.libcst" and profile
# "kernel.python.native_declarations.v1" in typed core operation requests.
# Rust performs analyze/diff2/merge2/merge3 for that profile's supported scope.
# Unregister only when the application no longer needs the registration:
core.unregister_parser_host("python.libcst")
```

Version 0.1.0 is unpublished. Its dependency pins express the tested integration,
not compatibility with other core or LibCST versions. Current installed evidence
is Linux CPython 3.14; the minimum Python 3.10 CI job is an intended gate until run.

Scope: original UTF-8 bytes, optional UTF-8 BOM, LF or CRLF, including mixed LF/CRLF
and missing final newline. Bare CR and other encodings fail closed. LibCST's
byte-preserving output is checked against the input, never used to rewrite it.
The projection exposes top-level declaration/assignment facts consumed by the
Rust native-declarations profile, not a complete normalized Python CST. Unknown
statement kinds remain visible for Rust's fail-closed profile checks. Native
extensions are opt-in; comments and token streams are not advertised. Syntax
errors produce blocking diagnostics without copying source text into messages.

Provider identity is `python.libcst`; descriptor package identity is this adapter,
and parser identity/version separately identify LibCST. No default authority is
claimed. The kernel validates source descriptors, returned trees and operation
results and applies request/response limits. A parser callback is cooperative,
not a preemptible sandbox or a bound on LibCST's internal allocations.
