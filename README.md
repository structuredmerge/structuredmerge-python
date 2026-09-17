# StructuredMerge Python native layer

This repository supplies Python-native parser providers and tooling on top of
the generated `structuredmerge-core` binding. Rust owns shared merge decisions.

The first package is [structuredmerge-libcst](packages/libcst/README.md).
The `structuredmerge` facade and `smorg-py` CLI remain planned, not implemented.
Nothing in this repository is published yet. The core binding is also tested
as a local pre-publication artifact; no prototype package is required.

Run the isolated artifact gate with an existing core wheel:

```sh
python scripts/check_artifacts.py --core-wheel /absolute/path/to/structuredmerge_core.whl
```

The gate builds an sdist and then a wheel from that sdist, installs both provider
and core wheels in a fresh environment, and runs tests outside the checkout.
It retains small reports and distribution artifacts under `tmp/`, removes build
and consumer environments even on failure, and requires a 20 GiB free-space
reserve plus a 2 GiB working budget. It never builds the Rust kernel or publishes.

Both license texts are included verbatim at the repository and package roots:
`AGPL-3.0-only OR PolyForm-Small-Business-1.0.0`.
