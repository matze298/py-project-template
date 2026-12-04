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
    assert config["tool"]["uv"]["default-groups"] == ["dev"]
    guide = project / "ML_DEPENDENCIES.md"
    assert guide.is_file() is enabled
    if enabled:
        assert groups["ml"] == []
        content = guide.read_text()
        for example in ("JAX", "PyTorch", "TensorRT"):
            assert example in content
        assert "uv resolves all dependency groups together" in content
        assert "ML_DEPENDENCIES.md" in (project / "README.md").read_text()
