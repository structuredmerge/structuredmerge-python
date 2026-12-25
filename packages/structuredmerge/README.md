# structuredmerge

The Python entry point for the generated Rust kernel, with optional native parser
packages. Version 0.1.0 is a local, unpublished development artifact.

The base package requires only `structuredmerge-core==0.6.0`. The `libcst` extra
adds `structuredmerge-libcst==0.1.0`; it does not register or select the provider.
Importing the facade never imports optional parsers or changes the registry.

```python
import structuredmerge as sm

# DTOs, errors and the full generated API retain their original identities:
core = sm.core

# Only after explicitly installing the libcst extra:
sm.register_libcst()
# Pass a typed core.OperationRequest and core.ParseLimits to
# sm.execute_operation(request, limits). Select python.libcst explicitly and
# kernel.python.native_declarations.v1 for that profile's supported operations.
# Rust owns validation, selection, matching, conflicts and rendering.

# The application owns the process-wide registration lifetime:
sm.unregister_parser_host("python.libcst")
```

Top-level operation, capability, control and registry functions are direct aliases
of the generated API, not handwritten DTOs, serializers or merge implementations.
Use `sm.core` for request construction and other generated APIs. Request policies,
limits and backend selection remain explicit. No provider fallback, automatic
discovery, default-authority grant or CLI is introduced. Duplicate registrations
fail through the core; this helper never replaces an application's existing host.
Missing optional providers raise an actionable `ModuleNotFoundError`; failures
inside installed providers propagate without being mislabeled as missing extras.

`workflow_selection_reports` (and its controlled variant) observes selection
without parsing sources. Reports may probe providers; they are not authenticated
availability or full preflight. Construct a `core.WorkflowRegistryExpectation`
from a report's provider/parser generations and digests, then pass it to
`execute_workflow_batch_at_registry` (or its controlled variant). Stale registry
state fails before probes/parses, including removal and re-registration of the
same parser descriptor. After a rejection, explicitly observe and decide again;
the facade never retries or silently selects another provider. This is an
instance-local registry guard, not a cross-process replay token or asset lease.

Both license texts ship in the sdist and wheel. Local installed tests cover Linux
CPython 3.10.19 and 3.14.2; hosted CI and broader platform/registry gates remain open.
