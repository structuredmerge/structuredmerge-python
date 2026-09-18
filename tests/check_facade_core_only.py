"""Run before optional providers are installed, outside the source checkout."""
import importlib.util
from pathlib import Path
import sys
import unittest

import structuredmerge as sm
import structuredmerge_core as core


class CoreOnlyFacadeTest(unittest.TestCase):
    def test_installed_facade_and_core_only_dependencies(self):
        for module in (sm, core):
            self.assertTrue(Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()))
        self.assertIsNone(importlib.util.find_spec("libcst"))
        self.assertIsNone(importlib.util.find_spec("structuredmerge_libcst"))
        self.assertEqual(core.parser_registry_inventory().providers, [])

    def test_generated_api_identity_and_control_without_optional_provider(self):
        self.assertIs(sm.core, core)
        for name in sm.__all__:
            if name not in ("core", "register_libcst"):
                self.assertIs(getattr(sm, name), getattr(core, name))
        self.assertIsInstance(sm.create_operation_control(), core.OperationControl)

    def test_missing_provider_is_actionable_and_does_not_mutate_registry(self):
        with self.assertRaisesRegex(ModuleNotFoundError, r"structuredmerge\[libcst\]") as error:
            sm.register_libcst()
        self.assertEqual(error.exception.name, "structuredmerge_libcst")
        self.assertEqual(core.parser_registry_inventory().providers, [])


if __name__ == "__main__":
    unittest.main()
