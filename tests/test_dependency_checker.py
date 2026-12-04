"""Behavioral tests for generated runtime dependency checking."""

from __future__ import annotations

import subprocess  # ruff: ignore[suspicious-subprocess-import] - test commands use fixed Python paths.
import sys
import tomllib
from typing import TYPE_CHECKING

import yaml

from tests.test_template_rendering import render_project

if TYPE_CHECKING:
    from pathlib import Path


def run_checker(project: Path) -> subprocess.CompletedProcess[str]:
    """Run the generated checker with the current test environment.

    Returns:
        The completed checker process.
    """
    checker = project / "scripts/check_dependencies.py"
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [sys.executable, str(checker)],
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
    )


def test_standalone_checker_ignores_stdlib_and_first_party_and_reports_undeclared_import(
    tmp_path: Path,
) -> None:
    """Standalone scans ignore stdlib/own imports and report missing runtime deps."""
    project = tmp_path / "package-project"
    render_project(project, "package")
    source = project / "src/example_project/module.py"
    source.write_text(
        "import json\nimport example_project\nimport packaging.version\nimport undeclared_widget\n",
        encoding="utf-8",
    )
    config = (project / "pyproject.toml").read_text()
    (project / "pyproject.toml").write_text(
        config.replace("dependencies = []", 'dependencies = ["packaging>=24"]'), encoding="utf-8"
    )

    result = run_checker(project)

    assert result.returncode == 1
    assert "src/example_project/module.py:4: undeclared import 'undeclared_widget'" in result.stdout
    assert "json" not in result.stdout
    assert "packaging" not in result.stdout


def test_workspace_checker_reads_dependencies_from_each_member(tmp_path: Path) -> None:
    """Workspace checks use the owning member's runtime dependency declarations."""
    project = tmp_path / "workspace-project"
    render_project(project, "workspace")
    member = project / "packages/example_project"
    source = member / "src/example_project/module.py"
    source.write_text(
        "import example_project\nimport packaging.version\nimport undeclared_workspace_widget\n",
        encoding="utf-8",
    )
    config = (member / "pyproject.toml").read_text()
    (member / "pyproject.toml").write_text(
        config.replace("dependencies = []", 'dependencies = ["packaging>=24"]'), encoding="utf-8"
    )

    result = run_checker(project)

    assert result.returncode == 1
    assert (
        "packages/example_project/src/example_project/module.py:3: undeclared import 'undeclared_workspace_widget'"
    ) in result.stdout
    assert "packaging" not in result.stdout


def test_dependency_checker_can_be_disabled(tmp_path: Path) -> None:
    """The opt-out removes the checker, its dependency, its hook, and CI call."""
    project = tmp_path / "application-project"
    render_project(project, "application", include_dependency_check=False)
    pyproject = tomllib.loads((project / "pyproject.toml").read_text())
    hooks = tomllib.loads((project / "prek.toml").read_text())
    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])

    assert not (project / "scripts/check_dependencies.py").exists()
    assert not (project / "scripts/__init__.py").exists()
    assert all(not dependency.startswith("packaging") for dependency in pyproject["dependency-groups"]["dev"])
    assert all(hook["id"] != "declared-dependencies" for repo in hooks["repos"] for hook in repo.get("hooks", []))
    assert "scripts/check_dependencies.py" not in commands


def test_checker_default_depends_on_project_mode(tmp_path: Path) -> None:
    """Package and workspace modes opt in by default while applications do not."""
    for mode, expected in [("package", True), ("application", False), ("workspace", True)]:
        project = tmp_path / mode
        render_project(project, mode, include_dependency_check=None)
        answers = (project / ".copier-answers.yml").read_text()
        assert f"include_dependency_check: {str(expected).lower()}" in answers


def test_checker_test_exclusion_is_relative_to_the_generated_project(tmp_path: Path) -> None:
    """An ancestor directory named tests must not suppress runtime checking."""
    project = tmp_path / "tests" / "nested-project"
    render_project(project, "package")
    source = project / "src/example_project/module.py"
    source.write_text("import undeclared_nested_widget\n", encoding="utf-8")

    result = run_checker(project)

    assert result.returncode == 1
    assert "src/example_project/module.py:1: undeclared import 'undeclared_nested_widget'" in result.stdout
