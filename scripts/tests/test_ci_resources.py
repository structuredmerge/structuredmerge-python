"""Small literal resource-policy checks; actionlint validates YAML structure."""
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class CIResourceTest(unittest.TestCase):
    def test_native_build_limits_and_cleanup_are_explicit(self):
        workflow = (Path(__file__).resolve().parents[2] / ".github/workflows/current.yml").read_text()
        self.assertIn("CARGO_BUILD_JOBS: '1'", workflow)
        self.assertIn("CARGO_INCREMENTAL: '0'", workflow)
        self.assertIn("CARGO_TARGET_DIR: ${{ github.workspace }}/kernel/tmp/native-provider-target", workflow)
        self.assertIn("maturin build --locked --out ../../tmp/core-wheels --profile dev -j 1", workflow)
        self.assertEqual(workflow.count("ulimit -c 0"), 3)
        cleanup = workflow.split("      - name: Remove disposable compiler output\n", 1)[1]
        self.assertIn("        if: always()\n", cleanup)
        self.assertIn("if [ -d kernel/tmp/native-provider-target ]; then", cleanup)
        self.assertEqual(cleanup.count("rm -r --"), 1)
        self.assertIn("rm -r -- kernel/tmp/native-provider-target\n", cleanup)
        self.assertNotIn("rm -rf", workflow)

    def test_cleanup_removes_only_target_and_can_run_twice(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/current.yml").read_text()
        cleanup = workflow.split("      - name: Remove disposable compiler output\n", 1)[1]
        command = textwrap.dedent(cleanup.split("        run: |\n", 1)[1])
        (root / "tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="ci-cleanup-test-", dir=root / "tmp") as directory:
            workspace = Path(directory)
            target = workspace / "kernel/tmp/native-provider-target"
            target.mkdir(parents=True)
            (target / "compiler-output").touch()
            evidence = workspace / "kernel/tmp/report.json"
            evidence.write_text('{"retain":true}\n')
            for _ in range(2):
                subprocess.run(["bash", "-euo", "pipefail", "-c", command], cwd=workspace,
                    check=True, timeout=10, capture_output=True)
                self.assertFalse(target.exists())
                self.assertEqual(evidence.read_text(), '{"retain":true}\n')
