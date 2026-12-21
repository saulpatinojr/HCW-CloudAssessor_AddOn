# Contributing

1. Fork/branch, `uv sync --all-packages`, make the change, then `uv run ruff check . && uv run ruff format --check .`, `uv run python scripts/check-catalog.py`, `uv run pytest -q --cov=src`, and `make e2e` for pane or API changes.
2. Engine changes are made upstream in `HCW-CloudAssessor_App`, released, and adopted here (ADR-0001; the engine arrives here as a release wheel, and the seed that used to live under `packages/` is not re-created): pydantic only, no HTTP, no cloud SDK; evaluator kinds are added, never renamed; `MODEL_VERSION` moves only when `Resource` changes. See `UPSTREAM.md`.
3. Catalog changes keep criteria paraphrased and attributed, carry a `learnUrl` on an allowed host and a `retrievedOn` date, and, if the model changed, `catalog/schema.json`. They are made upstream; after adopting them here, refresh the criteria catalog page on the documentation site with `make rules-doc` (website clone beside this one) in a website pull request.
4. Fill the PR template honestly: what you ran, what you did not, and why. Pull requests open ready for review.
5. Keep `VALIDATION.md` and `CHANGELOG.md` current; this edition's decision records are written on the documentation site (https://docs.hybridcloudworks.com/addons/cloud-assessor/decision-log/), and upstream ones are linked there, not copied.
6. Be kind; see `CODE_OF_CONDUCT.md`.
