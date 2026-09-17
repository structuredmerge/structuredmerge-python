import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys
import unittest

import structuredmerge_core as core
import structuredmerge_libcst as provider


def request(operation, texts):
    roles = {"analyze": ["SOURCE"], "diff2": ["BEFORE", "AFTER"],
             "merge2": ["INCOMING", "CURRENT"], "merge3": ["BASE", "OURS", "THEIRS"]}[operation]
    sources = {}
    for role_name, text in zip(roles, texts):
        role = getattr(core.SourceRole, role_name)
        data = text.encode("utf-8")
        sources[role] = core.OperationSource(source_id=role_name.lower(), role=role,
            byte_length=len(data), sha256=hashlib.sha256(data).hexdigest(), encoding="utf-8", content=text, extra={})
    policies = {
        "analyze": lambda: core.OperationPolicy.from_analyze(core.AnalyzePolicy(extra={})),
        "diff2": lambda: core.OperationPolicy.from_diff2(core.DiffPolicy(extra={})),
        "merge2": lambda: core.OperationPolicy.from_merge2(core.DirectionalMergePolicy(
            directional_merge="template-into-current", render_policy="source-preserving", extra={})),
        "merge3": lambda: core.OperationPolicy.from_merge3(core.ThreeWayMergePolicy(
            render_policy="source-preserving", fallback_policy="none", extra={})),
    }
    return core.OperationRequest(schema="structuredmerge.operation-request/v1", request_id="installed-" + operation,
        operation=policies[operation](), sources=sources,
        provider_selection=core.MergeProviderSelection(provider_id="kernel.python", family="python",
            profile_id="kernel.python.native_declarations.v1", required_capabilities=[operation], extra={}),
        parser_selection=core.OperationParserSelection(backend="python.libcst", preference=[], required_capabilities=[], extra={}),
        extensions=[], metadata={}, extra={})


class InstalledProviderTest(unittest.TestCase):
    def parse_request(self, data, extensions=True):
        descriptor = core.SourceDescriptor(source_id="source", role=core.SourceRole.SOURCE,
            byte_length=len(data), sha256=hashlib.sha256(data).hexdigest(), encoding=core.SourceEncoding.UTF8,
            bom=data.startswith(b"\xef\xbb\xbf"), final_newline=data.endswith(b"\n"),
            line_endings=core.LineEndings(lf=data.count(b"\n") - data.count(b"\r\n"),
                crlf=data.count(b"\r\n"), bare_cr=data.count(b"\r") - data.count(b"\r\n")))
        return core.ParseRequest(schema="structuredmerge.parse-request/v1", request_id="native-source",
            source=core.SourceInput(descriptor=descriptor, bytes=data), language="python", dialect=None,
            options=core.ParseOptions(native_extensions=extensions),
            selection=core.ParserSelection(backend_id="python.libcst", preference=[], required_capabilities=[]),
            metadata={}, extra={})

    def setUp(self):
        for module in (core, provider):
            self.assertTrue(Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()))
        self.assertEqual(core.parser_registry_inventory().providers, [], "imports must not register providers")
        self.host = provider.LibCSTHost()
        core.register_parser_host(self.host)
        self.limits = core.ParseLimits(max_batch_items=3, max_input_bytes=100000, max_nodes=10000, max_diagnostics=20)

    def tearDown(self):
        core.unregister_parser_host("python.libcst")

    def execute(self, operation, texts):
        result = core.execute_operation(request(operation, texts), self.limits)
        self.assertEqual(result.provider.provider_id, "kernel.python")
        self.assertEqual(result.profile.parser.selected_backend, "python.libcst")
        return result

    def test_identity_and_probe(self):
        descriptor = self.host.descriptor()
        self.assertEqual((descriptor.package, descriptor.package_version), ("structuredmerge-libcst", version("structuredmerge-libcst")))
        self.assertEqual((descriptor.parser, descriptor.parser_version), ("libcst", "1.9.0"))
        self.assertNotIn("comments", descriptor.capabilities)
        probes = self.host.probe_batch(core.ProbeBatchRequest(items=[core.ParserProbeRequest(language="python"),
            core.ParserProbeRequest(language="ruby"), core.ParserProbeRequest(language="python", dialect="unknown")]))
        self.assertEqual([item.available for item in probes.items], [True, False, False])

    def test_independent_changes_are_composed_by_rust(self):
        result = self.execute("merge3", ["a = 1\nb = 2\n", "a = 3\nb = 2\n", "a = 1\nb = 4\n"])
        self.assertTrue(result.ok)
        self.assertEqual(result.output, "a = 3\nb = 4\n")
        self.assertTrue(result.verification.output_reparsed)
        self.assertTrue(result.verification.structural_equivalence)

    def test_conflicts_are_not_reported_as_clean_output(self):
        result = self.execute("merge3", ["a = 1\n", "a = 2\n", "a = 3\n"])
        self.assertFalse(result.ok)
        self.assertIsNone(result.output)
        self.assertGreater(len(result.conflicts), 0)
        self.assertEqual(result.fallbacks, [])

    def test_directional_merge_preserves_current_and_inserts_incoming(self):
        result = self.execute("merge2", ["a = 1\nb = 2 # incoming\n", "a = 9 # current\n# footer"])
        self.assertTrue(result.ok)
        self.assertIn("a = 9 # current", result.output)
        self.assertIn("b = 2 # incoming", result.output)
        self.assertTrue(result.output.endswith("# footer"))

    def test_analyze_and_diff_preserve_unicode_bom_crlf_and_no_final_newline(self):
        before = "\ufeff# λ\r\na = 'é'\r\nb = 2"
        after = "\ufeff# λ\r\na = 'é'\r\nb = 3"
        self.assertTrue(self.execute("analyze", [before]).ok)
        diff = self.execute("diff2", [before, after])
        self.assertTrue(diff.ok)
        self.assertGreater(len(diff.changes), 0)
        merged = self.execute("merge3", [before, after, before])
        self.assertTrue(merged.ok)
        self.assertEqual(merged.output.encode(), after.encode())

    def test_syntax_errors_are_blocking_and_redacted(self):
        result = self.execute("analyze", ["private_secret = (\n"])
        self.assertFalse(result.ok)
        self.assertIsNone(result.output)
        self.assertTrue(result.diagnostics)
        for diagnostic in result.diagnostics:
            self.assertIsNotNone(diagnostic.canonical)
            self.assertNotIn("private_secret", diagnostic.canonical.message)

    def test_unsupported_layout_fails_closed_without_fallback(self):
        result = self.execute("analyze", ["a = 1\rb = 2\r"])
        self.assertFalse(result.ok)
        self.assertEqual(result.fallbacks, [])

    def test_callback_redacts_syntax_and_rejects_unsupported_encoding(self):
        for data, expected in [(b"private_secret = (\n", "libcst.syntax"),
                               (b"# coding: latin-1\na = '\xe9'\n", "libcst.unsupported_source")]:
            result = self.host.parse_batch(core.ParseBatchRequest(items=[self.parse_request(data)])).items[0]
            self.assertFalse(result.ok)
            self.assertEqual(result.nodes, [])
            self.assertEqual(result.diagnostics[0].code, expected)
            self.assertNotIn("private_secret", result.diagnostics[0].message)

    def test_native_extensions_are_opt_in_and_source_bytes_are_not_rewritten(self):
        data = "\ufeff# λ\r\na = 1".encode()
        for extensions in (False, True):
            parsed = core.parse_sources([self.parse_request(data, extensions)], self.limits)[0].parsed
            self.assertTrue(parsed.ok)
            self.assertEqual(parsed.source.byte_length, len(data))
            self.assertEqual(parsed.source.sha256, hashlib.sha256(data).hexdigest())
            self.assertEqual(any(node.extensions for node in parsed.nodes), extensions)
            root = parsed.nodes[0].span.range
            self.assertEqual((root.start_byte, root.end_byte), (0, len(data)))


if __name__ == "__main__":
    unittest.main()
