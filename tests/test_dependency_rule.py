"""Checks the optional dependency declaration rule in rendered projects."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

import yaml

from tests.test_template_rendering import render_project

if TYPE_CHECKING:
    from pathlib import Path


def test_dependency_check_uses_ty_uv_integration(tmp_path: Path) -> None:
    """The opt-in dependency check uses ty's uv-aware import rule."""
    project = tmp_path / "package-project"
    render_project(project, "package", include_dependency_check=True)
    config = tomllib.loads((project / "pyproject.toml").read_text())
    hooks = tomllib.loads((project / "prek.toml").read_text())
    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])

    assert config["tool"]["ty"]["project-manager"]["project"] == "uv"
    assert config["tool"]["ty"]["rules"]["missing-direct-dependency"] == "error"
    assert not (project / "scripts").exists()
    assert all(not dependency.lower().startswith("packaging") for dependency in config["dependency-groups"]["dev"])
    assert any(hook["id"] == "ty" for repo in hooks["repos"] for hook in repo.get("hooks", []))
    assert "scripts/check_dependencies.py" not in commands


def test_dependency_check_can_be_disabled(tmp_path: Path) -> None:
    """The opt-out disables only ty's undeclared dependency diagnostic."""
    project = tmp_path / "application-project"
    render_project(project, "application", include_dependency_check=False)
    config = tomllib.loads((project / "pyproject.toml").read_text())

    assert config["tool"]["ty"]["project-manager"]["project"] == "uv"
    assert config["tool"]["ty"]["rules"]["missing-direct-dependency"] == "ignore"
    assert config["tool"]["ty"]["rules"]["dynamic-function-decorator-return"] == "error"


def test_checker_default_depends_on_project_mode(tmp_path: Path) -> None:
    """Package and workspace modes enable direct dependency diagnostics by default."""
    for mode, expected in [("package", True), ("application", False), ("workspace", True)]:
        project = tmp_path / mode
        render_project(project, mode, include_dependency_check=None)
        answers = (project / ".copier-answers.yml").read_text()
        assert f"include_dependency_check: {str(expected).lower()}" in answers
