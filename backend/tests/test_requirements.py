"""requirements.txt (what the Docker image installs) must list every package app code imports.

Regression: langfuse, ragas, OpenTelemetry and rapidfuzz were only in requirements.lock.txt,
so the worker containers crashed with ModuleNotFoundError while local tests passed.
"""
import ast
import re
import sys
from importlib.metadata import distributions
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def _canon(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _required_names() -> set[str]:
    # Saved as UTF-16 (see CLAUDE.md).
    text = (BACKEND / "requirements.txt").read_text(encoding="utf-16")
    names = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.add(_canon(re.split(r"[\[=<>!~;\s]", line, maxsplit=1)[0]))
    return names


def _imported_modules() -> set[str]:
    """Dotted names of absolute, non-stdlib, non-app imports under app/.

    `from X import Y` is recorded as X.Y, so `from opentelemetry import trace` resolves
    through the namespace package to opentelemetry-api (_owner falls back to X if Y
    is a class or function rather than a module).
    """
    modules = set()
    for path in (BACKEND / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.update(f"{node.module}.{alias.name}" for alias in node.names)
    return {m for m in modules if m.split(".")[0] not in sys.stdlib_module_names | {"app"}}


def _module_owners() -> dict[str, str]:
    """Map installed module names (with dotted sub-packages) to their distribution.

    Uses each distribution's file list, so namespace packages like opentelemetry.*
    resolve to the right distribution (opentelemetry-sdk, -instrumentation-redis, ...).
    """
    owners = {}
    for dist in distributions():
        name = _canon(dist.metadata["Name"])  # parsing metadata is slow: once per distribution
        for f in dist.files or []:
            parts = f.parts
            if not parts or parts[0].endswith((".dist-info", ".egg-info")) or parts[0] == "..":
                continue
            if f.suffix in (".py", ".pyd", ".so"):
                mod = list(parts[:-1])
                stem = f.name.split(".")[0]
                if stem != "__init__":
                    mod.append(stem)
                if mod:
                    owners.setdefault(".".join(mod), name)
    return owners


def _owner(module: str, owners: dict[str, str]) -> str | None:
    parts = module.split(".")
    for i in range(len(parts), 0, -1):
        dist = owners.get(".".join(parts[:i]))
        if dist:
            return dist
    return None


def test_every_imported_package_is_in_requirements_txt():
    required = _required_names()
    owners = _module_owners()

    missing, not_installed = set(), set()
    for module in _imported_modules():
        dist = _owner(module, owners)
        if dist is None:
            not_installed.add(module)
        elif dist not in required:
            missing.add(f"{dist} (imported as {module})")

    assert not not_installed, f"Imported by app/ but not installed: {sorted(not_installed)}"
    assert not missing, (
        "Imported by app/ but missing from requirements.txt, so the Docker image can't "
        f"import them. Add them (and to requirements.lock.txt): {sorted(missing)}"
    )
