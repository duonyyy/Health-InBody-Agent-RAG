"""Build wheels from fresh source copies; reject missing or stale Python modules."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {"shared": "bodywise_shared", "api-core": "bodywise_core",
            "agent-system": "bodywise_agent", "data-pipeline": "data_pipeline"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if not output.is_relative_to(ROOT) or output == ROOT:
        parser.error("Output must be a directory inside this workspace")
    output.mkdir(parents=True, exist_ok=True)
    # Only this invocation's fresh copy is cleaned, never existing build/data dirs.
    with tempfile.TemporaryDirectory(prefix="wheel-source-", dir=output) as temporary:
        for component, namespace in PACKAGES.items():
            source = ROOT / component
            target = Path(temporary) / component
            target.mkdir()
            for name in ("pyproject.toml", "requirements.txt", "README.md"):
                if (source / name).is_file():
                    shutil.copy2(source / name, target / name)
            shutil.copytree(source / "src", target / "src",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info"))
            subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-cache-dir",
                            "--wheel-dir", str(output), str(target)], check=True)
            expected = {p.relative_to(source / "src").as_posix()
                        for p in (source / "src" / namespace).rglob("*.py")}
            prefix = "bodywise_data_pipeline" if component == "data-pipeline" else namespace
            wheels = list(output.glob(prefix + "-*.whl"))
            if len(wheels) != 1:
                raise RuntimeError("Use one version per package in the output directory")
            with zipfile.ZipFile(wheels[0]) as archive:
                actual = {name for name in archive.namelist() if name.endswith(".py")}
            if actual != expected:
                raise RuntimeError(f"Wheel source inventory differs for {component}")
            print(f"Verified {component}: {len(actual)} Python modules")


if __name__ == "__main__":
    main()
