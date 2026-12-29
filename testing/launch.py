"""Start the test harness: ``python testing/launch.py check | mcp | serve``. Any Python 3.9+ can run this file.

The plugin needs Hermes's own modules, so this finds the Python environment of an installed Hermes (the newest one
that has FastAPI and MCP) and runs ``testing/main.py`` with it. ``UQAC_TEST_PYTHON`` names another one.
See docs/TESTING.md.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

NEEDED = ("fastapi", "mcp", "uvicorn")


def _homes() -> list[Path]:
    homes = [Path.home() / ".hermes"]
    if os.environ.get("LOCALAPPDATA"):
        homes.insert(0, Path(os.environ["LOCALAPPDATA"]) / "hermes")
    return homes


def _usable(env: Path) -> Path | None:
    """The Python of a virtual environment that has the packages (seen on disk: nothing is started)."""
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    packages = next(iter([env / "Lib/site-packages", *env.glob("lib/python*/site-packages")]
                         if os.name == "nt" else env.glob("lib/python*/site-packages")), None)
    if python.is_file() and packages and all((packages / name).is_dir() for name in NEEDED):
        return python
    return None


def find_python() -> str | None:
    if os.environ.get("UQAC_TEST_PYTHON"):
        return os.environ["UQAC_TEST_PYTHON"]
    envs: list[Path] = []
    for home in _homes():
        found = [w.parent / "venv" for w in home.glob("installs/*/environments/*/workspace")
                 if (w / "hermes_constants.py").is_file()]
        envs += sorted(found, key=lambda p: p.stat().st_mtime if p.is_dir() else 0, reverse=True)
        envs += [home / "hermes-agent" / "venv", home / "hermes-agent" / ".venv"]
    return next((str(p) for p in map(_usable, envs) if p), None)


def main() -> int:
    python = find_python()
    if python is None:
        print("No installed Hermes found with FastAPI and MCP. Install Hermes, or set UQAC_TEST_PYTHON to the "
              "Python of its environment.", file=sys.stderr)
        return 2
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    child = subprocess.Popen([python, str(Path(__file__).resolve().with_name("main.py")), *sys.argv[1:]], env=env)
    while True:
        try:
            return child.wait()
        except KeyboardInterrupt:  # the child received Ctrl+C too: let it clean its sandbox
            continue


if __name__ == "__main__":
    raise SystemExit(main())
