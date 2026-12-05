"""Checks for the optional, framework-neutral ML dependency group."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

import pytest

from tests.test_template_rendering import render_project

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("mode", ["package", "application", "workspace"])
@pytest.mark.parametrize("ml_option", ["disabled", "enabled"])
def test_ml_group_is_optional_in_every_project_mode(tmp_path: Path, mode: str, ml_option: str) -> None:
    """The optional group is empty and opt-in without choosing a framework."""
    enabled = ml_option == "enabled"
    project = tmp_path / f"{mode}-project"
    render_project(project, mode, enabled_options=("ml",) if enabled else ())
    config = tomllib.loads((project / "pyproject.toml").read_text())
    groups = config["dependency-groups"]

    assert ("ml" in groups) is enabled
    default_groups = config["tool"]["uv"]["default-groups"]
    assert "dev" in default_groups
    assert "ml" not in default_groups
    readme = (project / "README.md").read_text()
    assert ("## Machine learning and compute" in readme) is enabled
    assert not (project / "ML_DEPENDENCIES.md").exists()
    if enabled:
        assert groups["ml"] == []
        for example in ("JAX", "PyTorch", "TensorRT"):
            assert example in readme
        assert "uv resolves dependency groups together" in readme
