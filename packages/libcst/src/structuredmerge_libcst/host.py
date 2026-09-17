"""Stateless typed ParserHost; Rust owns validation, selection and merge semantics."""
from importlib.metadata import version

import libcst
import structuredmerge_core as core

from .projection import project


class LibCSTHost:
    """Explicitly registered, bounded declaration projection for original UTF-8 sources."""

    def descriptor(self) -> core.ParserProviderDescriptor:
        return core.ParserProviderDescriptor(
            id="python.libcst", family="native", runtime="python",
            package="structuredmerge-libcst", package_version=version("structuredmerge-libcst"),
            parser="libcst", parser_version=version("libcst"), grammar=None, grammar_version=None,
            languages=["python"], dialects=[], contracts=["structuredmerge.parse-result/v1"],
            capabilities=["diagnostics", "native_extensions", "source_spans"],
            probe_id="libcst.import", priority=0, metadata={}, extensions=[],
        )

    def probe_batch(self, request: core.ProbeBatchRequest) -> core.ProbeBatchResult:
        if not isinstance(request, core.ProbeBatchRequest):
            raise TypeError("expected a typed ProbeBatchRequest")
        return core.ProbeBatchResult(items=[core.ParserProbeResult(
            available=item.language == "python" and item.dialect is None, loadable=True,
        ) for item in request.items])

    def parse_batch(self, request: core.ParseBatchRequest) -> core.ParseBatchResult:
        if not isinstance(request, core.ParseBatchRequest):
            raise TypeError("expected a typed ParseBatchRequest")
        return core.ParseBatchResult(items=[self._parse(item) for item in request.items])

    def _parse(self, item: core.ParseRequest) -> core.ParseOutput:
        data = bytes(item.source.bytes)
        nodes, diagnostics = [], []
        code = None
        if item.language != "python" or item.dialect is not None:
            code = "libcst.unsupported_language"
        elif item.options.comments or item.options.tokens:
            code = "libcst.unsupported_options"
        elif b"\r" in data.replace(b"\r\n", b""):
            code = "libcst.unsupported_source"
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError:
            code = "libcst.unsupported_source"
        if code is None:
            try:
                module = libcst.parse_module(data)
                if module.bytes != data:
                    raise ValueError("LibCST did not retain exact source bytes")
                if module.encoding not in ("utf-8", "utf-8-sig"):
                    code = "libcst.unsupported_source"
                else:
                    nodes = project(module, data, native_extensions=item.options.native_extensions)
            except libcst.ParserSyntaxError:
                code = "libcst.syntax"
        if code:
            # Do not copy parser exceptions: they can contain private source text.
            diagnostics.append(core.ParseDiagnostic(
                id=code, severity=core.ParseSeverity.ERROR, category="parse_error", code=code,
                message="LibCST syntax error" if code == "libcst.syntax" else "Unsupported LibCST provider input",
                source_role=item.source.descriptor.role, blocking=True,
                metadata={}, extra={}, span=None, node_id=None,
            ))
        return core.ParseOutput(
            request_id=item.request_id, source=item.source.descriptor, ok=not diagnostics,
            root_id="0" if nodes else None, nodes=nodes, comments=[], diagnostics=diagnostics,
            extensions=[], metadata={}, extra={},
        )
