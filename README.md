# Python Project Template

A Copier template for the shared Python repository setup used across this workspace.

## Maintainer setup

Install uv, then bootstrap the locked development environment and local hooks:

```console
uv run --script setup.py
```

Run checks before committing:

```console
uv run prek run --all-files
uv run pytest --cov
uv lock --check
```

Render the working template revision with `uv run copier copy --vcs-ref=HEAD ./ ./.generated-smoke`. This repository ignores that directory and the local `docs/superpowers/` and `.superpowers/` planning artifacts.

The `template/` directory is rendered into downstream projects. Root-level `AGENTS.md` applies only to template maintainers; generated repositories receive their own generic `AGENTS.md`.

## Generate a project

From a project parent directory, run:

```console
uvx copier copy <template-repository> <project-directory>
cd <project-directory>
git init
uv run --script setup.py
```

Choose package/CLI, application, or workspace/research mode. Production Docker, DevContainer, dependency checking, and the empty ML dependency group are separately controlled by the questionnaire. The ML option stays package-independent: downstream projects select JAX, PyTorch, TensorRT, or other packages and configure any required indexes or system libraries locally.

## Release and update downstream projects

Tag reviewed template releases with PEP 440-compatible versions such as `v0.1.0`. In a downstream project, commit local edits you want Copier to preserve, stash unrelated work, make sure the working tree is clean, and run `uvx copier update`. Copier uses the saved answers in `.copier-answers.yml` and merges its changes with committed downstream edits. Review the complete diff, resolve any conflicts, run the generated project's setup and checks, then commit the update. Do not edit the answers file by hand; answer changes belong in the Copier update flow.

Updates are intentionally manual and reviewed. Scheduled update pull requests can be considered after the template has been used in several repositories; template CI currently validates all project modes, optional output, and a tagged update without contacting external services.
