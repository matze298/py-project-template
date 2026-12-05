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
uvx --from "copier>=9.14.1,<10" copier copy https://github.com/matze298/py-project-template <project-directory>
cd <project-directory>
git init
uv run --script setup.py
```

Choose package/CLI, application, or workspace/research mode. Production Docker, DevContainer, dependency checking, and the empty ML dependency group are separately controlled by the questionnaire. The ML option stays package-independent: downstream projects select JAX, PyTorch, TensorRT, or other packages and configure any required indexes or system libraries locally.

## Migrate an existing repository

Use `copier copy` for first-time adoption. Use `copier update` only after the project has a `.copier-answers.yml` file from a previous Copier run.

1. Commit or stash existing work, create a migration branch, and run this command from the existing repository root:

   ```console
   uvx --from "copier>=9.14.1,<10" copier copy https://github.com/matze298/py-project-template .
   ```

2. Answer the project questions. Choose the structure that best fits the repository and review the package name and other answers before continuing. Copier records these choices in `.copier-answers.yml`.
3. Review every file Copier adds or replaces. The first `copy` has no previous template state for a three-way merge, so do not pass `--overwrite` or `--force`. Preserve project-specific dependencies, configuration, CI, and documentation; merge template defaults into them deliberately. If an existing file should be left untouched during rendering, use Copier's `--skip <path>` option and merge that file manually afterward.
4. Inspect `git status --short`, review the tracked-file changes with `git diff`, and open each new or replaced file. Pay particular attention to `pyproject.toml`, `README.md`, `AGENTS.md`, and the workflows; the generated defaults are starting points, not a requirement to discard project policy.
5. Run the generated project's setup and checks from its README. Keep the final project-specific configuration, then commit `.copier-answers.yml` and the template files you adopted together.

For later template changes, first commit local work and make sure the working tree is clean, then run `uvx --from "copier>=9.14.1,<10" copier update`. Copier uses the saved answers and previous template revision to merge updates with committed project changes; review the resulting diff and resolve conflicts before committing. See the [Copier CLI reference](https://copier.readthedocs.io/en/latest/reference/cli/) for available options.

## Release and update downstream projects

Tag reviewed template releases with PEP 440-compatible versions such as `v0.1.0`. In a downstream project, commit local edits you want Copier to preserve, stash unrelated work, make sure the working tree is clean, and run `uvx copier update`. Copier uses the saved answers in `.copier-answers.yml` and merges its changes with committed downstream edits. Review the complete diff, resolve any conflicts, run the generated project's setup and checks, then commit the update. Do not edit the answers file by hand; answer changes belong in the Copier update flow.

Updates remain review-only. When enabled in a downstream repository, the scheduled workflow checks for a newer tagged release each Monday and opens or refreshes a pull request on `automation/copier-template-update`; it never merges automatically. It skips refreshes if the update branch contains manual commits or its history cannot be inspected safely. Template CI validates all project modes, optional output, and a tagged update without contacting external services.
