"""Black-box checks for projects rendered by Copier."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import] - Copier is invoked with fixed source and answers.
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
MODES = ("package", "application", "workspace")
DEPENDABOT_COOLDOWN_DAYS = 7


def render_project(
    destination: Path,
    mode: str,
    *,
    include_dependency_check: bool | None = True,
    enabled_options: tuple[str, ...] = (),
    answer_overrides: dict[str, str] | None = None,
) -> None:
    """Render one project mode with stable, non-interactive answers."""
    copier = shutil.which("copier")
    assert copier is not None
    answer_map = {
        "project_name": "Example Project",
        "project_slug": "example-project",
        "package_name": "example_project",
        "project_mode": mode,
        "python_version": "3.14",
        "include_docker": str("docker" in enabled_options).lower(),
        "include_docker_publish": str("docker-publish" in enabled_options).lower(),
        "include_devcontainer": str("devcontainer" in enabled_options).lower(),
        "include_ml_group": str("ml" in enabled_options).lower(),
    }
    if include_dependency_check is not None:
        answer_map["include_dependency_check"] = str(include_dependency_check).lower()
    answer_map.update(answer_overrides or {})
    command = [copier, "copy", "--defaults", "--vcs-ref", "HEAD"]
    for key, value in answer_map.items():
        command.extend(("--data", f"{key}={value}"))
    command.extend((str(ROOT), str(destination)))
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)  # ruff: ignore[subprocess-without-shell-equals-true] - fixed CLI call.
    for path in destination.rglob("*"):
        if path.is_file() and path.suffix not in {".png", ".jpg", ".jpeg", ".ico"}:
            contents = path.read_bytes()
            contents = re.sub(rb"\$\{\{[^}]+\}\}", b"", contents)
            assert all(marker not in contents for marker in (b"{{", b"{%", b"{#")), path
            assert not contents.endswith(b"\n\n"), path


def run_command(command: list[str], cwd: Path, *, unlock: bool = False) -> subprocess.CompletedProcess[str]:
    """Run a fixed local tool command in a generated project.

    Returns:
        The completed process.
    """
    environment = os.environ.copy()
    if unlock:
        environment.pop("UV_LOCKED", None)
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed local tools and arguments.
        command, cwd=cwd, check=False, capture_output=True, text=True, env=environment
    )


@pytest.mark.parametrize("mode", MODES)
def test_rendered_project_contains_shared_tooling_and_records_mode(tmp_path: Path, mode: str) -> None:  # ruff: ignore[too-many-statements] -- checks every rendered contract
    """Rendered projects share the toolchain and preserve their selected mode."""
    destination = tmp_path / "example-project"
    render_project(destination, mode)

    expected_files = {
        "pyproject.toml",
        ".python-version",
        "README.md",
        "AGENTS.md",
        "setup.py",
        "prek.toml",
        ".github/workflows/ci.yml",
        ".github/workflows/template-update.yml",
        ".github/dependabot.yml",
        ".copier-answers.yml",
    }
    assert expected_files <= {
        path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()
    }

    config = (destination / "pyproject.toml").read_text()
    project = tomllib.loads(config)
    hooks = tomllib.loads((destination / "prek.toml").read_text())
    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    dependabot = yaml.safe_load((destination / ".github/dependabot.yml").read_text())
    expected_project_name = "example-project-workspace" if mode == "workspace" else "example_project"
    assert project["project"]["name"] == expected_project_name
    assert project["project"]["requires-python"] == ">=3.14"
    assert project["dependency-groups"]["dev"]
    assert any(hook["id"] == "check-merge-conflict" for repo in hooks["repos"] for hook in repo.get("hooks", []))
    assert any(
        hook["id"] == "uv-audit" and hook["entry"] == "uv audit --no-group dev"
        for repo in hooks["repos"]
        for hook in repo.get("hooks", [])
    )
    assert workflow["jobs"]["quality"]["env"]["UV_LOCKED"] == "1"
    assert dependabot["updates"][0]["package-ecosystem"] == "uv"
    assert all(update["cooldown"]["default-days"] == DEPENDABOT_COOLDOWN_DAYS for update in dependabot["updates"])
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])
    for tool in ("ruff", "ty", "prek", "pytest-cov"):
        assert tool in config
    for command in (
        "uv sync --locked",
        "uv run prek",
        "uv run import-linter lint",
        "uv run pytest --cov",
    ):
        assert command in commands
    assert "uv audit" not in commands
    assert "[tool.uv.audit]" in config
    assert "ignore = []" in config
    assert "Template maintainer guidance" not in (destination / "AGENTS.md").read_text()
    assert not (destination / "copier.yml").exists()
    assert "git init" in (destination / "README.md").read_text()
    assert "Migrate an existing repository" in (ROOT / "README.md").read_text()
    assert "Migrate an existing project" not in (destination / "README.md").read_text()
    assert not (destination / "template").exists()
    if mode == "workspace":
        assert not (destination / "packages").exists()
        assert "example_project" in project["dependency-groups"]["packages"]
        assert "packages" in project["tool"]["uv"]["default-groups"]
        workspace_member = project["tool"]["uv"]["workspace"]["members"][0]
        assert workspace_member == "example_project"
        member_pyproject = tomllib.loads((destination / workspace_member / "pyproject.toml").read_text())
        assert member_pyproject["project"]["name"] == "example_project"
        assert (destination / "example_project/src/example_project").is_dir()
        assert not (destination / "example_project/src/example_project/cli.py").exists()
        assert not (destination / "example_project/src/example_project/__main__.py").exists()
        assert "example_project" in project["tool"]["uv"]["sources"]
        assert "grimp" in config
    answers = (destination / ".copier-answers.yml").read_text()
    assert f"project_mode: {mode}" in answers
    assert not (destination / "Dockerfile").exists()
    assert not (destination / ".dockerignore").exists()
    assert not list((destination / ".devcontainer").rglob("*"))
    assert "docker build" not in commands
    assert all(update["package-ecosystem"] != "docker" for update in dependabot["updates"])


@pytest.mark.parametrize("mode", MODES)
def test_generated_ci_runs_for_pull_requests_and_main_pushes(tmp_path: Path, mode: str) -> None:
    """Generated CI avoids duplicate push runs for pull request branches."""
    destination = tmp_path / mode
    render_project(destination, mode)

    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))

    assert triggers["push"]["branches"] == ["main"]
    assert "pull_request" in triggers


@pytest.mark.parametrize("mode", MODES)
def test_docker_outputs_are_absent_by_default(tmp_path: Path, mode: str) -> None:
    """The default output does not create Dockerfiles or publishing workflows."""
    destination = tmp_path / mode
    render_project(destination, mode)

    assert not (destination / "Dockerfile").exists()
    assert not (destination / "docker/Dockerfile").exists()
    assert not (destination / ".github/workflows/publish-image.yml").exists()


@pytest.mark.parametrize("mode", MODES)
def test_generated_agent_preferences_and_import_linter_config(tmp_path: Path, mode: str) -> None:
    """Generated guidance captures shared preferences and configures Import Linter."""
    destination = tmp_path / mode
    render_project(destination, mode)

    agents = (destination / "AGENTS.md").read_text()
    project = tomllib.loads((destination / "pyproject.toml").read_text())
    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])
    import_linter = project["tool"]["importlinter"]

    assert "# GIVEN`, `# WHEN`, and `# THEN`" in agents
    assert "Keep comments concise" in agents
    assert "Mirror source paths under `tests/`" in agents
    assert "Google-style docstrings" in agents
    assert import_linter["contracts"][0]["type"] == "acyclic_siblings"
    assert any(dependency.startswith("import-linter>=2.17") for dependency in project["dependency-groups"]["dev"])
    assert "uv run import-linter lint" in commands
    if mode == "workspace":
        assert import_linter["root_packages"] == ["example_project"]
        assert any(dependency.startswith("grimp>=") for dependency in project["dependency-groups"]["dev"])
    else:
        assert import_linter["root_package"] == "example_project"


def test_template_update_workflow_can_be_disabled(tmp_path: Path) -> None:
    """The workflow is omitted when a project opts out of automatic template PRs."""
    destination = tmp_path / "without-template-updates"
    render_project(
        destination,
        "package",
        answer_overrides={"include_template_update_workflow": "false"},
    )

    assert not (destination / ".github/workflows/template-update.yml").exists()
    assert "## Template updates" not in (destination / "README.md").read_text()


@pytest.mark.parametrize("mode", MODES)
def test_template_update_workflow_is_safe_and_documented(tmp_path: Path, mode: str) -> None:
    """The updater targets the default branch and leaves review/merge to maintainers."""
    destination = tmp_path / f"{mode}-template-updates"
    render_project(destination, mode)
    workflow = yaml.load((destination / ".github/workflows/template-update.yml").read_text(), Loader=yaml.BaseLoader)
    job = workflow["jobs"]["update-template"]
    steps = job["steps"]
    checkout = next(step for step in steps if step.get("uses", "").startswith("actions/checkout@"))
    update = next(step for step in steps if "copier update" in step.get("run", ""))
    pull_request = next(step for step in steps if "create-pull-request@" in step.get("uses", ""))
    readme = (destination / "README.md").read_text()
    agents = (destination / "AGENTS.md").read_text()

    assert workflow["on"]["schedule"] == [{"cron": "37 6 * * 1"}]
    assert "workflow_dispatch" in workflow["on"]
    assert workflow["permissions"] == {"contents": "write", "pull-requests": "write"}
    assert job["if"] == "${{ github.ref_name == github.event.repository.default_branch }}"
    assert all(re.search(r"@[0-9a-f]{40}(?:\s+#|$)", step.get("uses", "")) for step in steps if "uses" in step)
    assert checkout["with"]["ref"] == "${{ github.event.repository.default_branch }}"
    assert "copier update --defaults" in update["run"]
    assert "COPIER_UPDATE_TOKEN" in pull_request["with"]["token"]
    assert "github.token" in pull_request["with"]["token"]
    assert pull_request["with"]["branch"] == "automation/copier-template-update"
    assert pull_request["with"]["base"] == "${{ github.event.repository.default_branch }}"
    assert "merge" not in pull_request["with"]
    assert "Template updates" in readme
    assert "COPIER_UPDATE_TOKEN" in readme
    assert "Allow GitHub Actions to create and approve pull requests" in readme
    assert "Do not merge template update PRs automatically" in agents


@pytest.mark.parametrize(
    ("mode", "command"),
    [
        ("package", 'CMD ["example-project"]'),
        ("application", 'CMD ["python", "-m", "example_project"]'),
        ("workspace", 'CMD ["python", "-m", "example_project"]'),
    ],
)
def test_docker_output_is_optional_and_uses_locked_production_dependencies(
    tmp_path: Path, mode: str, command: str
) -> None:
    """The production image and matching automation appear only when requested."""
    destination = tmp_path / "docker-project"
    render_project(destination, mode, enabled_options=("docker",))

    dockerfile = (destination / "docker/Dockerfile").read_text()
    readme = (destination / "README.md").read_text()
    ignore = (destination / ".dockerignore").read_text()
    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    dependabot = yaml.safe_load((destination / ".github/dependabot.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])

    assert "uv sync --locked --no-dev" in dockerfile
    assert "COPY . ." in dockerfile
    if mode == "workspace":
        assert "--all-packages" in dockerfile
        assert command not in dockerfile
    else:
        assert command in dockerfile
    assert "docker build" in commands
    assert "docker build --file docker/Dockerfile" in commands
    assert not (destination / "Dockerfile").exists()
    assert not (destination / ".github/workflows/publish-image.yml").exists()
    assert ".env" in ignore
    assert "datasets" in ignore
    assert "checkpoints" in ignore
    assert ".cache/" in ignore
    assert "*.safetensors" in ignore
    assert "# Local data and model artifacts" in ignore
    assert "`docker/Dockerfile`" in readme
    assert all(update["cooldown"]["default-days"] == DEPENDABOT_COOLDOWN_DAYS for update in dependabot["updates"])
    if mode == "application":
        assert 'ENV PYTHONPATH="/app/src"' in dockerfile
        assert "COPY src ./src" in dockerfile
    assert any(
        update["package-ecosystem"] == "docker" and update["directory"] == "/docker" for update in dependabot["updates"]
    )


def test_docker_publishing_is_opt_in_and_targets_main(tmp_path: Path) -> None:
    """GHCR publishing is generated only when explicitly selected with Docker."""
    destination = tmp_path / "publishing-project"
    render_project(destination, "package", enabled_options=("docker", "docker-publish"))

    workflow = yaml.safe_load((destination / ".github/workflows/publish-image.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    publisher = workflow["jobs"]["publish"]
    build = next(step for step in publisher["steps"] if step.get("id") == "image")
    contents = (destination / ".github/workflows/publish-image.yml").read_text()

    assert triggers["push"]["branches"] == ["main"]
    assert "workflow_dispatch" in triggers
    assert publisher["if"] == "${{ github.ref == 'refs/heads/main' }}"
    assert workflow["permissions"] == {"contents": "read", "packages": "write"}
    assert build["with"]["file"] == "docker/Dockerfile"
    assert build["with"]["context"] == "."
    assert "ghcr.io/${{ github.repository }}:latest" in build["with"]["tags"]
    assert "IMAGE_DIGEST" in contents
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in contents


def test_docker_publishing_requires_production_docker(tmp_path: Path) -> None:
    """Image publishing cannot be enabled without the production image."""
    with pytest.raises(subprocess.CalledProcessError):
        render_project(tmp_path / "publishing-without-docker", "package", enabled_options=("docker-publish",))


def test_workspace_cycle_check_allows_one_way_imports_and_rejects_cycles(tmp_path: Path) -> None:
    """The workspace check permits ordered dependencies and rejects package cycles."""
    destination = tmp_path / "cycle-project"
    render_project(destination, "workspace")
    # GIVEN a workspace with a second member that imports the starter package
    root_pyproject = (destination / "pyproject.toml").read_text()
    root_pyproject = root_pyproject.replace(
        'packages = ["example_project"]',
        'packages = ["example_project", "foo"]',
    )
    root_pyproject = root_pyproject.replace(
        'members = ["example_project"]',
        'members = ["example_project", "foo"]',
    )
    root_pyproject = root_pyproject.replace(
        "example_project = { workspace = true }",
        "example_project = { workspace = true }\nfoo = { workspace = true }",
    )
    root_pyproject = root_pyproject.replace(
        'root_packages = ["example_project"]',
        'root_packages = ["example_project", "foo"]',
    )
    root_pyproject = root_pyproject.replace(
        'ancestors = ["example_project"]',
        'ancestors = ["example_project", "foo"]',
    )
    (destination / "pyproject.toml").write_text(root_pyproject)
    (destination / "foo/src/foo").mkdir(parents=True)
    (destination / "foo/src/foo/__init__.py").write_text('"""A second workspace package."""\n')
    (destination / "foo/src/foo/usage.py").write_text("from example_project import greeting\n")
    (destination / "foo/pyproject.toml").write_text(
        '[project]\nname = "foo"\nversion = "0.1.0"\nrequires-python = ">=3.14"\n'
        '\n[build-system]\nrequires = ["uv_build>=0.13.10,<0.14"]\n'
        'build-backend = "uv_build"\n\n[tool.uv.build-backend]\nmodule-name = "foo"\n'
    )
    uv = shutil.which("uv")
    assert uv is not None
    # WHEN the one-way import is checked
    lock = run_command([uv, "lock"], cwd=destination, unlock=True)
    assert lock.returncode == 0, lock.stdout + lock.stderr
    sync = run_command([uv, "sync", "--locked", "--group", "dev"], cwd=destination)
    assert sync.returncode == 0, sync.stdout + sync.stderr

    one_way = run_command(
        [uv, "run", "--locked", "pytest", "tests/test_workspace_import_cycles.py", "-q"], cwd=destination
    )
    assert one_way.returncode == 0, one_way.stdout + one_way.stderr

    # THEN adding the reverse import makes the cycle test fail
    (destination / "example_project/src/example_project/uses_foo.py").write_text("from foo import usage\n")
    cyclic = run_command(
        [uv, "run", "--locked", "pytest", "tests/test_workspace_import_cycles.py", "-q"], cwd=destination
    )
    assert cyclic.returncode != 0
    assert "Remove package imports to eliminate cycles" in cyclic.stdout


def test_devcontainer_is_optional_and_uses_its_own_development_image(tmp_path: Path) -> None:
    """The development container has separate config, CI, and Dependabot entries."""
    destination = tmp_path / "devcontainer-project"
    render_project(destination, "application", enabled_options=("devcontainer",))

    config = json.loads((destination / ".devcontainer/devcontainer.json").read_text())
    dockerfile = (destination / ".devcontainer/Dockerfile").read_text()
    readme = (destination / "README.md").read_text()
    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    dependabot = yaml.safe_load((destination / ".github/dependabot.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])

    assert config["build"]["dockerfile"] == "Dockerfile"
    assert "workspaceFolder" not in config
    assert config["postCreateCommand"] == "uv sync --locked --group dev"
    assert ".devcontainer/Dockerfile" in commands
    assert "devcontainers/python:3-3.14-bookworm" in dockerfile
    assert "astral-sh/uv:0.13.10" in dockerfile
    assert "GPU access depends on the host" in readme
    assert not (destination / "Dockerfile").exists()
    assert any(
        update["package-ecosystem"] == "docker" and update["directory"] == "/.devcontainer"
        for update in dependabot["updates"]
    )


def test_production_and_development_containers_can_be_enabled_together(tmp_path: Path) -> None:
    """Both container choices retain separate build files and update entries."""
    destination = tmp_path / "both-containers-project"
    render_project(destination, "package", enabled_options=("docker", "devcontainer"))

    dependabot = yaml.safe_load((destination / ".github/dependabot.yml").read_text())
    docker_directories = {
        update["directory"] for update in dependabot["updates"] if update["package-ecosystem"] == "docker"
    }
    workflow = yaml.safe_load((destination / ".github/workflows/ci.yml").read_text())
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["quality"]["steps"])

    assert (destination / "docker/Dockerfile").is_file()
    assert not (destination / "Dockerfile").exists()
    assert (destination / ".devcontainer/Dockerfile").is_file()
    assert docker_directories == {"/docker", "/.devcontainer"}
    assert "docker build --file docker/Dockerfile" in commands
    assert "docker build --file .devcontainer/Dockerfile" in commands


def test_display_name_is_escaped_in_devcontainer_json(tmp_path: Path) -> None:
    """A human-readable name with quotes remains valid JSON."""
    destination = tmp_path / "quoted-name-project"
    render_project(
        destination,
        "application",
        enabled_options=("devcontainer",),
        answer_overrides={"project_name": 'Example "Project"'},
    )

    config = json.loads((destination / ".devcontainer/devcontainer.json").read_text())

    assert config["name"] == 'Example "Project"'


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("project_name", "Line one\nLine two", "single-line name"),
        ("project_slug", "example.invalid", "lowercase letters and digits"),
        ("package_name", "not-a-package", "valid non-keyword Python identifier"),
        ("package_name", "class", "valid non-keyword Python identifier"),
    ],
)
def test_invalid_project_names_are_rejected(tmp_path: Path, key: str, value: str, message: str) -> None:
    """Invalid output names fail at the Copier questionnaire boundary."""
    destination = tmp_path / "invalid-name-project"

    with pytest.raises(subprocess.CalledProcessError) as error:
        render_project(destination, "package", answer_overrides={key: value})

    assert message in error.value.stderr
