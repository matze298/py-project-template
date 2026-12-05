"""Checks for each supported generated project structure."""

from __future__ import annotations

import os
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import] - test commands use fixed tools.
from typing import TYPE_CHECKING

import pytest

from tests.test_template_rendering import render_project

if TYPE_CHECKING:
    from pathlib import Path

MODES = ["package", "application", "workspace"]


def run(command: list[str], cwd: Path, *, unlock: bool = False) -> subprocess.CompletedProcess[str]:
    """Run a command against a generated project.

    Returns:
        The completed process.
    """
    environment = os.environ.copy()
    if unlock:
        environment.pop("UV_LOCKED", None)
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command,
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
        env=environment,
    )


@pytest.mark.parametrize("mode", MODES)
def test_rendered_project_contains_only_the_selected_source_layout(tmp_path: Path, mode: str) -> None:
    """Copier emits source and test paths only for the chosen mode."""
    project = tmp_path / "project"
    render_project(project, mode)

    single_project_files = (
        "src/example_project/__init__.py",
        "src/example_project/greeting.py",
        "src/example_project/cli.py",
        "src/example_project/__main__.py",
        "tests/example_project/__init__.py",
        "tests/example_project/test_smoke.py",
    )
    workspace_files = (
        "example-project/pyproject.toml",
        "example-project/README.md",
        "example-project/src/example_project/__init__.py",
        "example-project/src/example_project/greeting.py",
        "example-project/src/example_project/cli.py",
        "example-project/src/example_project/__main__.py",
        "example-project/tests/__init__.py",
        "example-project/tests/example_project/__init__.py",
        "example-project/tests/example_project/test_smoke.py",
    )
    assert (project / "tests/__init__.py").is_file()
    assert (project / "packages").exists() is False
    assert (project / "example-project/pyproject.toml").exists() is (mode == "workspace")
    assert (project / "app").exists() is False
    assert (project / "tests/example_project/test_smoke.py").is_file() is (mode in {"package", "application"})
    for path in single_project_files:
        assert (project / path).is_file() is (mode in {"package", "application"})
    for path in workspace_files:
        assert (project / path).is_file() is (mode == "workspace")
    for package_init in (
        project / "src/example_project/__init__.py",
        project / "example-project/src/example_project/__init__.py",
    ):
        if package_init.is_file():
            assert "__all__" not in package_init.read_text()


def test_application_tests_run_from_the_generated_project_root(tmp_path: Path) -> None:
    """The documented pytest command can import the uninstalled application source."""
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

    result = run([uv, "lock"], cwd=project, unlock=True)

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
