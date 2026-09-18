import builtins
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import structuredmerge as sm
import structuredmerge_core as core
from structuredmerge_libcst import LibCSTHost
from test_installed_provider import request


class InstalledFacadeTest(unittest.TestCase):
    def guarded_fixture(self):
        host = LibCSTHost()
        host.probe_batch = Mock(wraps=host.probe_batch)
        host.parse_batch = Mock(wraps=host.parse_batch)
        sm.register_parser_host(host)
        options = core.ParseOptions(comments=False, tokens=False, diagnostics=False, native_extensions=True)
        query = core.MergeSelectionRequest(provider_id="kernel.python", family="python", operation="merge3",
            profile="kernel.python.native_declarations.v1", required_capabilities=["merge3"],
            required_preservation=[], parser=core.ParserSelectionRequest(language="python", options=options,
                selection=core.ParserSelection(backend_id="python.libcst", preference=[], required_capabilities=[])))
        limits = core.WorkflowLimits(max_operations=4, max_request_bytes=1000000, max_response_bytes=1000000,
            parse=core.ParseLimits(max_batch_items=12, max_input_bytes=100000, max_nodes=10000, max_diagnostics=20))
        return host, options, query, limits

    def expectation(self, selection):
        return core.WorkflowRegistryExpectation(provider_generation=selection.provider_generation,
            provider_digest=selection.provider_digest, parser_generation=selection.parser_generation,
            parser_digest=selection.parser_digest)

    def test_observed_registry_executes_all_four_native_operations_in_rust(self):
        host, options, query, limits = self.guarded_fixture()
        selection = sm.workflow_selection_reports([query], limits)[0]
        self.assertEqual(selection.selected_provider, "kernel.python")
        self.assertGreater(host.probe_batch.call_count, 0)
        self.assertEqual(host.parse_batch.call_count, 0)
        cases = [("analyze", ["a = 1\n"]), ("diff2", ["a = 1\n", "a = 2\n"]),
                 ("merge2", ["a = 1\nb = 2\n", "a = 9\n"]),
                 ("merge3", ["a = 1\nb = 2\n", "a = 3\nb = 2\n", "a = 1\nb = 4\n"])]
        batch = core.WorkflowBatchRequest(items=[core.WorkflowOperation(operation=request(operation, texts),
            parser_language="python", parse_options=options) for operation, texts in cases])
        result = sm.execute_workflow_batch_at_registry("kernel.python", batch, self.expectation(selection), limits)
        self.assertEqual(result.execution_owner, core.WorkflowExecutionOwner.KERNEL)
        self.assertFalse(result.approved_as_default)
        self.assertEqual(len(result.results), 4)
        self.assertTrue(all(item.ok for item in result.results))
        self.assertEqual(result.results[2].output, "a = 9\nb = 2\n")
        self.assertEqual(result.results[3].output, "a = 3\nb = 4\n")
        self.assertTrue(all(item.profile.parser.selected_backend == "python.libcst" for item in result.results))
        self.assertGreater(host.parse_batch.call_count, 0)

    def test_reregistration_invalidates_observation_before_native_callbacks(self):
        host, options, query, limits = self.guarded_fixture()
        expected = self.expectation(sm.workflow_selection_reports([query], limits)[0])
        batch = core.WorkflowBatchRequest(items=[core.WorkflowOperation(
            operation=request("analyze", ["a = 1\n"]), parser_language="python", parse_options=options)])
        sm.unregister_parser_host("python.libcst")
        sm.register_parser_host(host)
        host.probe_batch.reset_mock()
        host.parse_batch.reset_mock()
        self.assertEqual(sm.parser_registry_inventory().descriptor_digest, expected.parser_digest)
        with self.assertRaisesRegex(RuntimeError, "workflow.registry_stale"):
            sm.execute_workflow_batch_at_registry("kernel.python", batch, expected, limits)
        host.probe_batch.assert_not_called()
        host.parse_batch.assert_not_called()
        refreshed = self.expectation(sm.workflow_selection_reports([query], limits)[0])
        result = sm.execute_workflow_batch_at_registry("kernel.python", batch, refreshed, limits)
        self.assertTrue(result.results[0].ok)

    def test_cancelled_observation_and_guarded_execution_do_not_call_provider(self):
        host, options, query, limits = self.guarded_fixture()
        expected = self.expectation(sm.workflow_selection_reports([query], limits)[0])
        batch = core.WorkflowBatchRequest(items=[core.WorkflowOperation(
            operation=request("analyze", ["a = 1\n"]), parser_language="python", parse_options=options)])
        control = sm.create_operation_control()
        control.cancel()
        host.probe_batch.reset_mock()
        host.parse_batch.reset_mock()
        with self.assertRaisesRegex(RuntimeError, "execution.cancelled"):
            sm.workflow_selection_reports_controlled([query], limits, control)
        with self.assertRaisesRegex(RuntimeError, "execution.cancelled"):
            sm.execute_workflow_batch_at_registry_controlled("kernel.python", batch, expected, limits, control)
        host.probe_batch.assert_not_called()
        host.parse_batch.assert_not_called()

    def setUp(self):
        self.assertTrue(Path(sm.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()))
        self.assertEqual(sm.parser_registry_inventory().providers, [])

    def tearDown(self):
        if sm.parser_registry_inventory().providers:
            sm.unregister_parser_host("python.libcst")

    def test_import_and_reload_do_not_register_installed_extra(self):
        original = builtins.__import__
        def importing(name, *args, **kwargs):
            if name in ("structuredmerge_libcst", "libcst"):
                self.fail("facade import loaded an optional provider")
            return original(name, *args, **kwargs)
        with patch("builtins.__import__", side_effect=importing):
            importlib.reload(sm)
        self.assertEqual(sm.parser_registry_inventory().providers, [])

    def test_facade_executes_typed_merge_in_rust(self):
        sm.register_libcst()
        result = sm.execute_operation(request("merge3", ["a = 1\nb = 2\n", "a = 3\nb = 2\n", "a = 1\nb = 4\n"]),
            core.ParseLimits(max_batch_items=3, max_input_bytes=100000, max_nodes=10000, max_diagnostics=20))
        self.assertIsInstance(result, core.OperationResult)
        self.assertTrue(result.ok)
        self.assertEqual(result.output, "a = 3\nb = 4\n")
        self.assertEqual(result.provider.provider_id, "kernel.python")
        self.assertEqual(result.profile.parser.selected_backend, "python.libcst")

    def test_duplicate_registration_does_not_replace_host(self):
        sm.register_libcst()
        before = sm.parser_registry_inventory()
        with self.assertRaises(Exception):
            sm.register_libcst()
        after = sm.parser_registry_inventory()
        self.assertEqual(after.generation, before.generation)
        self.assertEqual(len(after.providers), 1)

    def test_transitive_import_failure_is_not_mislabeled_missing_extra(self):
        original = builtins.__import__
        error = ModuleNotFoundError("injected transitive dependency failure", name="libcst")
        def importing(name, *args, **kwargs):
            if name == "structuredmerge_libcst":
                raise error
            return original(name, *args, **kwargs)
        with patch("builtins.__import__", side_effect=importing):
            with self.assertRaises(ModuleNotFoundError) as raised:
                sm.register_libcst()
        self.assertIs(raised.exception, error)
        self.assertEqual(sm.parser_registry_inventory().providers, [])


if __name__ == "__main__":
    unittest.main()
