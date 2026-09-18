import builtins
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import structuredmerge as sm
import structuredmerge_core as core
from test_installed_provider import request


class InstalledFacadeTest(unittest.TestCase):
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
