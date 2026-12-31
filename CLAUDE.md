# CLAUDE.md — working agreement for Claude Code in this repository

This is `saulpatinojr/HCW-CloudAssessor_AddOn`, the **lab edition** of the Cloud Assessor (AddOn id `cloud-assessment`,
site route `/tools/cloud-assessment`, origin `https://cloud-assessment.lab.hybridcloudworks.com`): a Python 3.15 FastAPI
application that assesses an uploaded Azure Resource Graph export against a declarative criteria catalog, a vanilla pane
the website frames, fictional samples, a hardened Dockerfile and SHA-pinned workflows. The engine
is **owned upstream** by `saulpatinojr/HCW-CloudAssessor_App`: it was seeded here (ADR-0001), the App adopted it unchanged,
and this repository now installs the App's release wheel, pinned by URL in `pyproject.toml` (the `# CORE_REF` line) and by
sha256 in `uv.lock`. The seed under `packages/` was deleted when the first wheel was adopted (#69); do not re-create it.
Engine and catalog changes go upstream first and arrive here as a new release wheel through `core-update.yml`, which
opens the bump pull request.
**Read `UPSTREAM.md` before changing behaviour here, and update it when you adopt an upstream change.** (It was
`docs/whats-new-upstream.md` until 2026-12-21.)

- Run `uv sync --all-packages`, then `uv run ruff check . && uv run ruff format --check .`,
  `uv run python scripts/check-catalog.py`, `uv run python scripts/check-docs-governance.py` and
  `uv run pytest -q --cov=src` before claiming anything
  works; `make e2e` for anything touching the pane or the API. Never claim a check passed that you did not run.
- Never weaken: the lab's inability to construct an Azure credential (no cloud SDK; `edition.py` refuses to start under
  `IDENTITY_ENDPOINT`/`MSI_ENDPOINT`/`AZURE_CLIENT_SECRET`/`AZURE_FEDERATED_TOKEN_FILE`/`AZURE_CLIENT_ID`/`AZURE_TENANT_ID`;
  `tests/security/test_edition_boundary.py`); fail-closed human verification (uploads answer 503 without a secret unless
  `CA_ALLOW_NO_TURNSTILE=1`, local only); owner-token isolation (hashed, constant-time, 404 for foreign ids); the
  5 MB / 5,000-row / 200-item / 120-minute limits; exact-origin CORS; the content-free log writer; the "not production"
  and "no cloud connectivity by design" labels; the `NOT-AN-AUDIT.md` in every bundle.
- Scoring: severity weights critical 4 / high 3 / medium 2 / low 1; pillar weights in the engine's `scoring.json`; request
  overrides clamp to [0, 10]; **unknown lowers coverage, never score**. Evaluator kinds are only added, never renamed.
- Criteria are paraphrased and attributed (`text` is the single replaceable field, R-005); every `learnUrl` stays
  `verify: true` until the owner confirms it; cite with a `retrievedOn` date. The catalog ships inside the engine wheel,
  so a criterion is changed upstream, never here. The criteria catalog page is generated from the installed engine's
  catalog by `scripts/check-catalog.py --doc` and published on the documentation site; `make rules-doc` writes it into
  the website clone beside this one, and CI checks that it generates the same way twice (see "Documentation model").
- No secrets, tokens, customer inventories or real tenant/subscription ids anywhere, fixtures and tests included.
  Samples use subscription `00000000-0000-0000-0000-000000000001` and `hcw-sample-*` names only.
- No vendor names in anything a visitor can read (not the host, edge, verification provider or workspace platform):
  say "human verification" and "expires after two hours".
- Owner-pasteable commands: no placeholders; bash and PowerShell both acceptable.
- A new credential (a token, key, password or certificate), or a workflow that reads one, is registered in the website repository
  in the same piece of work: a row in its credential register, which gives it a renewal reminder, and its rows in the two standards
  pages. The rule and the files are in that repository's `.claude/CLAUDE.md`, under "A new credential arrives with its register
  row, its test and its reminder". `CLAUDE_CODE_OAUTH_TOKEN`, which `.github/workflows/claude.yml` signs in with, is registered
  there as `gh-claude-code-oauth-token`; it expires a year after the owner makes it.
- `/api/health` is flat (`id`, `version` at the top level); the pane posts `{type:'hcw-addon', id, state}` with states
  `loading | ready | working | unavailable` to each origin in `siteOrigins` only.
- `tests/contract/test_addon_contract.py` holds this add-on to the rules all four share. It and `addon-contract.json` are the
  same files in the other add-ons: change them in every one, never here alone (the note at the top of the test says how).
- ADRs: this edition's own are written on the documentation site, in `docs/addons/cloud-assessor/decisions/` of the
  website repository, from the template there (next number: 0004), and listed in that section's `decision-log.md`;
  upstream ones are linked there, never copied. Record limitations in `VALIDATION.md`. Keep `CHANGELOG.md` current.
  Pull requests open ready for review and follow the template.

## Documentation model

Long-form documentation (the user guide, the output bundle, the threat model, the website routes, the lab-host deployment,
the appliance pointer, the operations runbook, the generated criteria catalog and the decision records) is not written
in this repository. It goes on the HCW documentation site, https://docs.hybridcloudworks.com/addons/cloud-assessor/,
which is written in the `docs/addons/cloud-assessor/` folder of the website repository `saulpatinojr/HCW-HybridCloudWorks`
(owner decisions of 2026-12-20, "the wiki does not exist anymore and /docs should not [be] documentation", and of
2026-12-21, which moved the AddOns' own documentation too). Never add a `docs/` folder or a `wiki/` folder here.
Markdown lives only in `README.md`, `CHANGELOG.md`, `VALIDATION.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`,
`SECURITY.md`, this `CLAUDE.md`, `AGENTS.md`, `UPSTREAM.md` (the working log of upstream changes, read by agents),
`INTEGRATION.md` (the website integration guide; `guide-drift.yml` reads its catalogue row), the two files GitHub reads
from `.github/` (`pull_request_template.md`, `copilot-instructions.md`) and `infrastructure/README.md`.
`scripts/check-docs-governance.py` enforces this and checks that every relative link in those files resolves;
`tests/unit/test_docs_governance.py` runs it in the `test` job. Data that a test or workflow reads stays in the
repository outside `docs/`: `api/openapi.yaml` (the contract test reads it) and `.github/assets/` (the README's screenshot). The
GitHub Wiki is not used: do not write to it or link to it. Where a document goes is decided by its content, not its file
name, and there must never be two sources of truth for one page. A change here that makes a site page wrong (a setting,
a command, an error code, a limit, the version in the runbook's health examples, or the catalog after an engine bump)
updates that page in a website pull request opened alongside it; for the catalog, `make rules-doc`.
