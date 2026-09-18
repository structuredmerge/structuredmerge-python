import importlib.util
import errno
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("gate", ROOT / "scripts/check_artifacts.py")
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class ArtifactGateTest(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(prefix="packaging-tests-", dir=ROOT / "tmp")
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)

    def wheel(self, mutation=None, facade=False):
        module = "structuredmerge" if facade else "structuredmerge_libcst"
        info = module + "-0.1.0.dist-info/"
        package_files = ("__init__.py", "py.typed") if facade else ("__init__.py", "host.py", "projection.py", "py.typed")
        files = {module + "/" + name: b"" for name in package_files}
        files.update({info + "licenses/" + name: (ROOT / name).read_bytes() for name in GATE.LICENSES})
        files[info + "METADATA"] = (
            "Name: structuredmerge-libcst\nVersion: 0.1.0\n"
            "License-Expression: AGPL-3.0-only OR PolyForm-Small-Business-1.0.0\n"
            "Requires-Dist: libcst==1.9.0\nRequires-Dist: structuredmerge-core==0.2.0\n").encode()
        if facade:
            files[info + "METADATA"] = files[info + "METADATA"].replace(
                b"Name: structuredmerge-libcst", b"Name: structuredmerge").replace(
                b"Requires-Dist: libcst==1.9.0", b'Provides-Extra: libcst\nRequires-Dist: structuredmerge-libcst==0.1.0; extra == "libcst"')
        files[info + "WHEEL"] = b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        files[info + "RECORD"] = b""
        if mutation:
            mutation(files, info)
        wheel = self.path / "provider.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return wheel

    def test_accepts_reviewed_payload(self):
        self.assertEqual(GATE.inspect_wheel(self.wheel())["Name"], "structuredmerge-libcst")

    def test_accepts_facade_with_optional_provider(self):
        self.assertEqual(GATE.inspect_wheel(self.wheel(facade=True), "structuredmerge")["Name"], "structuredmerge")
        def single_quotes(files, info):
            files[info + "METADATA"] = files[info + "METADATA"].replace(b'"libcst"', b"'libcst'")
        self.assertEqual(GATE.inspect_wheel(self.wheel(single_quotes, facade=True), "structuredmerge")["Name"], "structuredmerge")

    def test_rejects_facade_forcing_optional_provider(self):
        def mutate(files, info):
            files[info + "METADATA"] = files[info + "METADATA"].replace(b'; extra == "libcst"', b'')
        with self.assertRaisesRegex(ValueError, "compatibility"):
            GATE.inspect_wheel(self.wheel(mutate, facade=True), "structuredmerge")

    def test_rejects_facade_missing_extra_declaration(self):
        def mutate(files, info):
            files[info + "METADATA"] = files[info + "METADATA"].replace(b'Provides-Extra: libcst\n', b'')
        with self.assertRaisesRegex(ValueError, "optional"):
            GATE.inspect_wheel(self.wheel(mutate, facade=True), "structuredmerge")

    def test_rejects_missing_or_changed_license(self):
        for content in (None, b"altered"):
            def mutate(files, info):
                name = info + "licenses/" + GATE.LICENSES[0]
                if content is None:
                    del files[name]
                else:
                    files[name] = content
            with self.assertRaisesRegex(ValueError, "license"):
                GATE.inspect_wheel(self.wheel(mutate))

    def test_rejects_extra_payload_and_executable(self):
        for name in ("unrelated.py", "structuredmerge_libcst/native.so", "other.dist-info/entry_points.txt"):
            with self.assertRaises(ValueError):
                GATE.inspect_wheel(self.wheel(lambda files, info: files.update({name: b"payload"})))

    def test_rejects_unreviewed_dependency(self):
        def mutate(files, info):
            files[info + "METADATA"] = files[info + "METADATA"].replace(b"libcst==1.9.0", b"libcst>=1")
        with self.assertRaisesRegex(ValueError, "compatibility"):
            GATE.inspect_wheel(self.wheel(mutate))

    def test_rejects_binary_wheel_metadata(self):
        def mutate(files, info):
            files[info + "WHEEL"] = b"Root-Is-Purelib: false\nTag: cp314-cp314-linux_x86_64\n"
        with self.assertRaisesRegex(ValueError, "pure Python"):
            GATE.inspect_wheel(self.wheel(mutate))

    def test_failed_environment_creation_keeps_report_not_partial_environment(self):
        core = self.path / "core.whl"
        core.touch()
        def fail_create(builder, directory):
            directory.mkdir()
            (directory / "partial").write_text("partial install")
            raise RuntimeError("injected environment failure")
        with patch.object(GATE, "ROOT", self.path), \
                patch.object(GATE.sys, "argv", ["check", "--core-wheel", str(core)]), \
                patch.object(GATE.venv.EnvBuilder, "create", fail_create):
            with self.assertRaisesRegex(RuntimeError, "injected"):
                GATE.main()
        reports = list((self.path / "tmp").glob("*/report.json"))
        self.assertEqual(len(reports), 1)
        self.assertEqual(json.loads(reports[0].read_text())["status"], "failed")
        self.assertFalse((reports[0].parent / "tools").exists())

    def test_full_disk_report_failure_still_removes_all_environments(self):
        core = self.path / "core.whl"
        core.touch()
        stages = []
        def fail_create(builder, directory):
            stages.append(directory.parent)
            for name in ("tools", "source", "consumer", "venv"):
                (directory.parent / name).mkdir()
            raise RuntimeError("injected install failure")
        with patch.object(GATE, "ROOT", self.path), \
                patch.object(GATE.sys, "argv", ["check", "--core-wheel", str(core)]), \
                patch.object(GATE.venv.EnvBuilder, "create", fail_create), \
                patch.object(Path, "write_text", side_effect=OSError(errno.ENOSPC, "injected full disk")):
            with self.assertRaises(OSError) as raised:
                GATE.main()
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        self.assertEqual(len(stages), 1)
        self.assertEqual(list(stages[0].iterdir()), [])

    def test_one_cleanup_failure_does_not_skip_remaining_environments(self):
        for name in ("tools", "source", "consumer", "venv", "dist"):
            (self.path / name).mkdir()
        report = self.path / "report.json"
        report.write_text("{}")
        original = GATE.shutil.rmtree
        def remove(path):
            if path.name == "tools":
                raise PermissionError("injected removal failure")
            original(path)
        with patch.object(GATE.shutil, "rmtree", side_effect=remove):
            with self.assertRaisesRegex(OSError, "tools"):
                GATE.cleanup_environments(self.path)
        self.assertEqual({path.name for path in self.path.iterdir()}, {"tools", "dist", "report.json"})


if __name__ == "__main__":
    unittest.main()
