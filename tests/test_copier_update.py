"""Exercise Copier's tagged update behavior with the shipped template."""

from __future__ import annotations

import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import] - test commands use fixed local paths.
from typing import TYPE_CHECKING

from tests.test_template_rendering import ROOT

if TYPE_CHECKING:
    from pathlib import Path


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a fixed Git or Copier command.

    Returns:
        The completed command.
    """
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command,
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )


def test_copier_update_preserves_saved_answers_and_downstream_edits(tmp_path: Path) -> None:
    """A tagged update merges a shipped template change with a committed local edit."""
    copier = shutil.which("copier")
    assert copier is not None
    template = tmp_path / "template-repository"
    destination = tmp_path / "generated-project"
    template.mkdir()
    shutil.copy2(ROOT / "copier.yml", template / "copier.yml")
    shutil.copytree(ROOT / "template", template / "template")
    run(["git", "init", "--initial-branch=main"], cwd=template)
    run(["git", "config", "user.name", "Template Test"], cwd=template)
    run(["git", "config", "user.email", "template@example.invalid"], cwd=template)
    run(["git", "add", "."], cwd=template)
    run(["git", "commit", "-m", "template version one"], cwd=template)
    run(["git", "tag", "v0.1.0"], cwd=template)

    run(
        [
            copier,
            "copy",
            "--defaults",
            "--data",
            "project_name=Lifecycle Project",
            "--vcs-ref",
            "v0.1.0",
            str(template),
            str(destination),
        ],
        cwd=tmp_path,
    )
    run(["git", "init", "--initial-branch=main"], cwd=destination)
    run(["git", "config", "user.name", "Downstream Test"], cwd=destination)
    run(["git", "config", "user.email", "downstream@example.invalid"], cwd=destination)
    run(["git", "add", "."], cwd=destination)
    run(["git", "commit", "-m", "initial generated project"], cwd=destination)
    project_readme = destination / "README.md"
    project_readme.write_text(
        f"{project_readme.read_text(encoding='utf-8')}\nDownstream note.\n",
        encoding="utf-8",
    )
    run(["git", "add", "README.md"], cwd=destination)
    run(["git", "commit", "-m", "add downstream note"], cwd=destination)

    template_readme = template / "template/README.md.jinja"
    template_content = template_readme.read_text(encoding="utf-8")
    template_readme.write_text(
        template_content.replace(
            "# {{ project_name }}\n",
            "# {{ project_name }}\n\nTemplate lifecycle update.\n",
            1,
        ),
        encoding="utf-8",
    )
    run(["git", "add", "."], cwd=template)
    run(["git", "commit", "-m", "template version two"], cwd=template)
    run(["git", "tag", "v0.2.0"], cwd=template)

    run([copier, "update", "--defaults", "--vcs-ref", "v0.2.0", str(destination)], cwd=tmp_path)

    updated = project_readme.read_text(encoding="utf-8")
    answers = (destination / ".copier-answers.yml").read_text(encoding="utf-8")
    unmerged = run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=destination).stdout
    assert "Template lifecycle update." in updated
    assert "Downstream note." in updated
    assert not any(marker in updated for marker in ("<<<<<<<", "=======", ">>>>>>>"))
    assert not unmerged
    assert "project_name: Lifecycle Project" in answers
