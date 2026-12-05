# Template maintainer guidance

This repository is the source for a Copier template. Keep the template source, generated output, and this maintainer policy distinct.

## Shared Python preferences

- Use type hints and Google-style docstrings for Python code.
- Structure behavior tests with separate `# GIVEN`, `# WHEN`, and `# THEN` comments; keep each comment concise and specific.
- Keep comments concise and focused on why the code or decision needs explanation.
- Test this project's behavior with fixed local fixtures; do not test third-party or standard-library behavior.
- Keep changes scoped to the requested behavior and use inline Ruff or ty suppressions with a short reason.

## Local workflow

- Use `uv run prek run --all-files` and `uv run pytest --cov` before committing.
- Use `uv lock --check` to verify the committed lockfile.
- Render a smoke project with `uv run copier copy ./ ./.generated-smoke` and remove it when finished.
- Keep `docs/superpowers/` and `.superpowers/` planning artifacts local and uncommitted.

## Editing the template

- Generated project files live under `template/`; root files maintain the Copier source repository.
- Keep generated `AGENTS.md` generic. Project-specific architecture, data policies, and agent instructions belong in the downstream project.
- Exercise every affected Copier answer combination and inspect rendered paths and contents before committing.
- Keep enabled and disabled container output distinct: the production image is for runtime, while the DevContainer is for development. Neither should assume GPU access or mount local data/secrets by default.
- Treat a generated project as a normal, clean Git repo with `.copier-answers.yml`; commit downstream work before running `copier update`, review the diff, resolve conflicts, and run generated checks.
- Release the template with PEP 440-compatible Git tags. Template update workflows may create review branches and pull requests; never merge those updates automatically.
- Keep framework, accelerator, dataset, model storage, and remote service choices opt-in and project-owned.
- Keep the Copier update lifecycle test local and self-contained; it must not contact GitHub or mutate real downstream repositories.
