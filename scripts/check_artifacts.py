#!/usr/bin/env python3
"""Build from an sdist and verify isolated provider/core wheels; never publish."""
import argparse
from email.parser import Parser
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile


ROOT = Path(__file__).resolve().parents[1]
LICENSES = ("AGPL-3.0-only.md", "PolyForm-Small-Business-1.0.0.md")


def cleanup_environments(stage):
    """Attempt every owned environment even if one removal fails."""
    failures = []
    for name in ("tools", "source", "consumer", "venv"):
        path = stage / name
        try:
            if path.exists():
                shutil.rmtree(path)
        except OSError as error:
            failures.append((path, error))
    if failures:
        paths = ", ".join(str(path) for path, _ in failures)
        raise OSError("could not remove artifact environments: " + paths) from failures[0][1]


def inspect_wheel(wheel, distribution="structuredmerge-libcst"):
    facade = distribution == "structuredmerge"
    if distribution not in ("structuredmerge", "structuredmerge-libcst"):
        raise ValueError("unreviewed distribution")
    module = distribution.replace("-", "_")
    dependencies = ({'structuredmerge-libcst==0.1.0; extra == "libcst"', "structuredmerge-core==0.2.0"}
        if facade else {"libcst==1.9.0", "structuredmerge-core==0.2.0"})
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate wheel entries")
        metadata_names = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(metadata_names) != 1:
            raise ValueError("expected one distribution metadata file")
        metadata = Parser().parsestr(archive.read(metadata_names[0]).decode())
        if metadata["Name"] != distribution or metadata["Version"] != "0.1.0":
            raise ValueError("wrong provider identity")
        if metadata["License-Expression"] != "AGPL-3.0-only OR PolyForm-Small-Business-1.0.0":
            raise ValueError("wrong license expression")
        # Hatchling may spell the exact extra marker with either quote style.
        if {value.replace("'", '"') for value in metadata.get_all("Requires-Dist", [])} != dependencies:
            raise ValueError("unreviewed dependency compatibility")
        if metadata.get_all("Provides-Extra", []) != (["libcst"] if facade else []):
            raise ValueError("unreviewed optional dependencies")
        for license_name in LICENSES:
            matches = [name for name in names if name.endswith("/licenses/" + license_name)]
            if len(matches) != 1 or archive.read(matches[0]) != (ROOT / license_name).read_bytes():
                raise ValueError("missing or altered license: " + license_name)
        package = {name for name in names if name.startswith(module + "/")}
        files = ("__init__.py", "py.typed") if facade else ("__init__.py", "host.py", "projection.py", "py.typed")
        expected = {module + "/" + name for name in files}
        if package != expected or any(name.endswith((".so", ".pyd", "entry_points.txt")) for name in names):
            raise ValueError("unexpected provider payload or executable")
        dist_info = module + "-0.1.0.dist-info/"
        expected |= {dist_info + name for name in ("METADATA", "WHEEL", "RECORD")}
        expected |= {dist_info + "licenses/" + name for name in LICENSES}
        if set(names) != expected:
            raise ValueError("wheel contains an unreviewed file")
        wheel_metadata = Parser().parsestr(archive.read(dist_info + "WHEEL").decode())
        if wheel_metadata["Root-Is-Purelib"] != "true" or wheel_metadata.get_all("Tag") != ["py3-none-any"]:
            raise ValueError("provider must be a pure Python wheel")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-wheel", type=Path, required=True)
    args = parser.parse_args()
    core_wheel = args.core_wheel.resolve(strict=True)
    if not core_wheel.is_file() or core_wheel.suffix != ".whl":
        parser.error("--core-wheel must name an existing wheel")
    scratch = ROOT / "tmp"
    scratch.mkdir(exist_ok=True)
    if shutil.disk_usage(scratch).free < 22 * 1024**3:
        raise RuntimeError("requires 20 GiB reserve plus 2 GiB working budget")
    stage = Path(tempfile.mkdtemp(prefix="libcst-artifact-", dir=scratch))
    print(f"Artifact report directory: {stage}", flush=True)
    report = {"publication_gate": False, "registry_install": "not_run", "status": "failed"}
    env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONHOME")}
    env.update(TMPDIR=str(stage), PYTHONDONTWRITEBYTECODE="1", PIP_NO_CACHE_DIR="1")

    def run(command, cwd):
        if shutil.disk_usage(scratch).free < 20 * 1024**3:
            raise RuntimeError("emergency free-space reserve reached")
        subprocess.run([str(part) for part in command], cwd=cwd, env=env, check=True, timeout=300)

    def interpreter(directory):
        return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    try:
        tools = stage / "tools"
        venv.EnvBuilder(with_pip=True).create(tools)
        build_python = interpreter(tools)
        run([build_python, "-m", "pip", "install", "build>=1,<2", "hatchling>=1.27,<2"], stage)
        dist = stage / "dist"
        artifacts = {}
        for directory, distribution in (("libcst", "structuredmerge-libcst"), ("structuredmerge", "structuredmerge")):
            run([build_python, "-m", "build", "--sdist", "--no-isolation", "--outdir", dist, ROOT / "packages" / directory], stage)
            prefix = distribution.replace("-", "_") + "-0.1.0"
            sdists = list(dist.glob(prefix + ".tar.gz"))
            if len(sdists) != 1:
                raise ValueError("expected one source distribution for " + distribution)
            source = stage / "source" / directory
            source.mkdir(parents=True)
            with tarfile.open(sdists[0]) as archive:
                for member in archive.getmembers():
                    path = source / member.name
                    if not (member.isfile() or member.isdir()) or not path.resolve().is_relative_to(source) or "\\" in member.name:
                        raise ValueError("unsafe source archive member")
                archive.extractall(source)
            projects = list(source.glob("*/pyproject.toml"))
            if len(projects) != 1:
                raise ValueError("expected one self-contained sdist project")
            run([build_python, "-m", "build", "--wheel", "--no-isolation", "--outdir", dist, projects[0].parent], stage)
            wheels = list(dist.glob(prefix + "-*.whl"))
            if len(wheels) != 1:
                raise ValueError("expected one wheel for " + distribution)
            inspect_wheel(wheels[0], distribution)
            artifacts[distribution] = (wheels[0], sdists[0])
        wheel, sdist = artifacts["structuredmerge-libcst"]
        facade, facade_sdist = artifacts["structuredmerge"]
        consumer = stage / "consumer"
        consumer.mkdir()
        shutil.copytree(ROOT / "tests", consumer / "tests")
        environment = stage / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = interpreter(environment)
        run([python, "-m", "pip", "install", "--no-index", core_wheel, facade], consumer)
        run([python, "-m", "pip", "check"], consumer)
        run([python, "tests/check_facade_core_only.py"], consumer)
        report["facade_core_only"] = "passed"
        run([python, "-m", "pip", "install", wheel, str(facade) + "[libcst]"], consumer)
        run([python, "-m", "pip", "check"], consumer)
        run([python, "-m", "unittest", "discover", "-s", "tests", "-v"], consumer)
        report.update(status="passed", provider_artifact=str(wheel),
            provider_sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
            sdist_sha256=hashlib.sha256(sdist.read_bytes()).hexdigest(),
            facade_artifact=str(facade), facade_sha256=hashlib.sha256(facade.read_bytes()).hexdigest(),
            facade_sdist_sha256=hashlib.sha256(facade_sdist.read_bytes()).hexdigest(), facade_libcst_extra="passed",
            core_artifact=str(core_wheel), core_sha256=hashlib.sha256(core_wheel.read_bytes()).hexdigest(),
            python=sys.version, source_build="wheel built from sdist", installed_tests="passed")
    except BaseException as error:
        report.update(error=type(error).__name__, message=str(error))
        raise
    finally:
        try:
            (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        finally:
            # Report failures (including ENOSPC) must not bypass cleanup.
            # Exact directories allocated by this invocation, never the checkout.
            cleanup_environments(stage)
        print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
