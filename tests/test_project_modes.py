"""Checks for each supported generated project structure."""

from __future__ import annotations

import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import] - test commands use fixed tools.
from typing import TYPE_CHECKING

import pytest

from tests.test_template_rendering import render_project

if TYPE_CHECKING:
    from pathlib import Path

MODES = ["package", "application", "workspace"]


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a command against a generated project.

    Returns:
        The completed process.
    """
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command,
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("mode", MODES)
def test_rendered_project_contains_only_the_selected_source_layout(tmp_path: Path, mode: str) -> None:
    """Copier emits source and test paths only for the chosen mode."""
    project = tmp_path / "project"
    render_project(project, mode)

    expected_layouts = {
        "package": (
            "src/example_project/__init__.py",
            "src/example_project/greeting.py",
            "src/example_project/cli.py",
            "tests/example_project/__init__.py",
            "tests/example_project/test_smoke.py",
        ),
        "application": ("app/__init__.py", "app/greeting.py", "tests/test_smoke.py"),
        "workspace": (
            "packages/example_project/pyproject.toml",
            "packages/example_project/src/example_project/__init__.py",
            "packages/example_project/src/example_project/greeting.py",
            "packages/example_project/tests/__init__.py",
            "packages/example_project/tests/test_smoke.py",
        ),
    }
    assert (project / "tests/__init__.py").is_file()
    assert (project / "tests/example_project/test_smoke.py").is_file() is (mode == "package")
    for selected_mode, paths in expected_layouts.items():
        for path in paths:
            assert (project / path).is_file() is (selected_mode == mode)


def test_application_tests_run_from_the_generated_project_root(tmp_path: Path) -> None:
    """The documented pytest command can import the uninstalled app package."""
    project = tmp_path / "application-project"
    render_project(project, "application")
    pytest = shutil.which("pytest")
    assert pytest is not None

    result = run([pytest, "-q"], cwd=project)

    assert result.returncode == 0, result.stdout + result.stderr


def test_workspace_default_names_resolve_to_distinct_distributions(tmp_path: Path) -> None:
    """The workspace root and starter package can produce a lockfile."""
    project = tmp_path / "workspace-project"
    render_project(project, "workspace")
    uv = shutil.which("uv")
    assert uv is not None

    result = run([uv, "lock"], cwd=project)

    assert result.returncode == 0, result.stdout + result.stderr

    sync = run([uv, "sync", "--locked", "--group", "dev"], cwd=project)
    assert sync.returncode == 0, sync.stdout + sync.stderr
    tests = run([uv, "run", "--locked", "pytest", "--cov"], cwd=project)
    assert tests.returncode == 0, tests.stdout + tests.stderr
    typing = run([uv, "run", "--locked", "ty", "check"], cwd=project)
    assert typing.returncode == 0, typing.stdout + typing.stderr


def test_package_mode_builds_a_distribution(tmp_path: Path) -> None:
    """The package/CLI starter builds with its selected backend."""
    project = tmp_path / "package-project"
    render_project(project, "package")
    uv = shutil.which("uv")
    assert uv is not None

    subprocess.run([uv, "build"], cwd=project, check=True, capture_output=True, text=True)  # ruff: ignore[subprocess-without-shell-equals-true]
    assert list((project / "dist").glob("*.whl"))
