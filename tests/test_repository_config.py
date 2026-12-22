"""Checks for the template repository's own maintenance baseline."""

from __future__ import annotations

import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPENDABOT_COOLDOWN_DAYS = 7


def test_maintainer_guidance_includes_shared_python_preferences() -> None:
    """The Copier repository follows the common testing and comment style."""
    agents = (ROOT / "AGENTS.md").read_text()

    assert "type hints and Google-style docstrings" in agents
    assert "# GIVEN`, `# WHEN`, and `# THEN`" in agents
    assert "Keep comments concise" in agents


def test_maintainer_tools_are_in_the_development_group() -> None:
    """The locked maintainer environment includes generator and quality tools."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    dependencies = set(project["dependency-groups"]["dev"])

    for package in ("copier", "pytest", "pytest-cov", "ruff", "ty", "prek", "uv-build"):
        assert any(dependency.lower().startswith(package) for dependency in dependencies)


def test_ci_runs_locked_quality_and_security_checks() -> None:
    """The workflow installs the lockfile and runs repository-wide checks."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    job = workflow["jobs"]["quality"]
    commands = "\n".join(step.get("run", "") for step in job["steps"])

    assert job["env"]["UV_LOCKED"] == "1"
    for command in (
        "uv sync --locked --group dev",
        "uv run prek run --all-files",
        "uv run pytest --cov",
    ):
        assert command in commands
    hooks = tomllib.loads((ROOT / "prek.toml").read_text())
    audit_hook = next(hook for repo in hooks["repos"] for hook in repo.get("hooks", []) if hook["id"] == "uv-audit")
    assert audit_hook["entry"] == "uv audit --no-group dev"
    assert "[tool.uv.audit]" in (ROOT / "pyproject.toml").read_text()
    assert any("zizmor" in step.get("uses", "") for step in job["steps"])


def test_dependabot_updates_uv_and_github_actions_weekly() -> None:
    """The repository receives scheduled dependency update pull requests."""
    dependabot = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    updates = [(entry["package-ecosystem"], entry["schedule"]["interval"]) for entry in dependabot["updates"]]

    assert updates == [("uv", "weekly"), ("github-actions", "weekly")]
    assert all(entry["cooldown"]["default-days"] == DEPENDABOT_COOLDOWN_DAYS for entry in dependabot["updates"])


def test_maintainer_hooks_reject_unresolved_merge_conflicts() -> None:
    """Copier conflict markers cannot be committed unnoticed."""
    hooks = tomllib.loads((ROOT / "prek.toml").read_text())
    hook_ids = {hook["id"] for repo in hooks["repos"] for hook in repo.get("hooks", [])}

    assert "check-merge-conflict" in hook_ids
