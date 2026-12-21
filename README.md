# Hybrid Cloud Works Cloud Assessment

**The lab edition of the Cloud Assessor: assess an Azure Resource Graph export against paraphrased FinOps, Well-Architected cost and Zero Trust criteria, in memory, with no cloud connectivity by design.**

[![ci](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/ci.yml/badge.svg)](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/ci.yml)
[![security](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/security.yml/badge.svg)](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/security.yml)
[![publish-images](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/publish-images.yml/badge.svg)](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/publish-images.yml)
[![core-update](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/core-update.yml/badge.svg)](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/core-update.yml)
[![python](https://img.shields.io/badge/python-3.15.2%2B-3776AB?logo=python&logoColor=white)](.python-version)
[![image](https://img.shields.io/badge/docker.io-hybridcloudworks%2Fimg--ca--lab--addon-2496ED?logo=docker&logoColor=white)](https://docs.hybridcloudworks.com/addons/cloud-assessor/lab-host/)
[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Upload the JSON that `az graph query` prints, or the CSV that Resource Graph Explorer downloads, and get a scorecard per
framework and pillar, a findings table with evidence, and a report bundle. The lab **never connects to a cloud, never
asks for credentials and keeps nothing**: an upload is processed in memory, returned only to the browser session that
holds its owner token, and expires after two hours or when deleted. Every scorecard states its coverage, because an
export cannot show spend, budgets, role assignments, diagnostic settings, policy state, Defender plans or traffic, and the
report says so in data (`unknown`), not only in prose. It is not an audit.

**Where to try it.** The pane is on the website at [hybridcloudworks.com/tools/cloud-assessment](https://hybridcloudworks.com/tools/cloud-assessment);
you can also run it on your own machine with the Quick start below and open `http://127.0.0.1:8080`. Either way there is
no account and nothing to install in Azure: you export, you upload, you read.

![The Cloud Assessment pane after a run on the built-in sample: a line saying 40 resources, 25 criteria and 95 findings (55 pass, 27 fail, 7 unknown, 6 not applicable); three scorecards, FinOps 69.1, Well-Architected cost 67.1 and Zero Trust 68.9, each with its coverage and its pillars; and the start of the findings table with its criterion, severity, resource, type, state and reason columns.](.github/assets/cloud-assessment-sample-result.png)

*What a run looks like.* The picture shows the built-in fictional sample ("Use the sample export" in the pane), not a
real estate: every resource is named `hcw-sample-*` and the sample's one subscription is the placeholder
`00000000-0000-0000-0000-000000000001`. What you get back is described in
[Output bundle](https://docs.hybridcloudworks.com/addons/cloud-assessor/output-bundle/) (the files in the report bundle) and
[User guide](https://docs.hybridcloudworks.com/addons/cloud-assessor/user-guide/) (how to make the export, what the pane does, and what an export
cannot show).

> **Status:** lab edition, not production. Limitations are recorded in [`VALIDATION.md`](VALIDATION.md). Every criterion's
> reference link is marked `[VERIFY]` until the owner confirms it; the attribution wording awaits owner review
> (`[REVIEW REQUIRED]`, R-005).

## How the pieces relate

```mermaid
flowchart LR
  App["HCW-CloudAssessor_App<br/>upstream: holds the engine and the appliance edition on Azure"]
  subgraph AddOn["HCW-CloudAssessor_AddOn (this repository)"]
    Lab["src/cloud_assessment_lab<br/>lab edition: FastAPI, upload-only, in-memory"]
    Pane["web/<br/>vanilla pane, HCW theme tokens"]
    Lab --> Pane
  end
  Image["docker.io/hybridcloudworks/img-ca-lab-addon<br/>scanned, by digest"]
  Host["lab host<br/>cloud-assessment.lab.hybridcloudworks.com (port 18083, loopback)"]
  Site["hybridcloudworks.com<br/>/tools/cloud-assessment (sandboxed pane)"]
  Lab -- "publish-images.yml on v* tags" --> Image
  Image -- "website repo: addons Ansible role, digest in group_vars" --> Host
  Host -- "frame + status proxy" --> Site
  App -- "engine wheel (model · ingestion · catalog · evaluators · score · reports), pinned by URL and sha256" --> Lab
  App -. "every release: core-update PR (compatible / needs-adaptation)" .-> AddOn
```

The engine was seeded **here** so the lab could ship first, and the App has since adopted it unchanged
([decision record 0001](https://docs.hybridcloudworks.com/addons/cloud-assessor/decisions/0001-lab-edition-upload-only-and-python-engine-seed/)).
The App now owns and releases the engine. This repository installs the release wheel, pinned by URL on the
`# CORE_REF` line of `pyproject.toml` and by sha256 in `uv.lock`; the seed copy was deleted when the first wheel was
adopted ([pull request 69](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/69)).
`.github/workflows/core-update.yml` (every six hours) brings each later release as a pull request tested against this
edition's suites.
What is behind, and the steps to adopt: [`UPSTREAM.md`](UPSTREAM.md). Nothing here can reach Azure: `tests/security/test_edition_boundary.py` fails the build
if anything could, and `publish-images.yml` proves `import azure` fails inside the built image.

## Connecting the website

| Concern | Where it is defined |
|---|---|
| The catalogue row (`id: cloud-assessment`), the `/tools/cloud-assessment` route, the status proxy projection, the pane protocol (`hcw-addon` messages, four states), the sandbox and the `downloads` capability request, the environment table, the copy rules | [`INTEGRATION.md`](INTEGRATION.md) |
| The one site route, pre-render and route-inventory entry | [Website integration](https://docs.hybridcloudworks.com/addons/cloud-assessor/website-integration/) (documentation site) |
| The API the pane calls (`/api/health`, `/api/config`, `/api/catalog`, `/api/sample.*`, `/api/assessments`, bundle and file downloads, delete) | [`api/openapi.yaml`](api/openapi.yaml) |
| Hosting by the website's `addons` Ansible role: image by digest, env table, port 18083 on loopback, container hardening, the human-verification widget and vault key, Docker Hub publishing | [Lab-host deployment](https://docs.hybridcloudworks.com/addons/cloud-assessor/lab-host/) (documentation site) |
| Threats and controls (in-memory data, owner tokens, limits, fail-closed verification, edition boundary) | [Threat model](https://docs.hybridcloudworks.com/addons/cloud-assessor/threat-model/) (documentation site) |

Only public configuration crosses the boundary: the origin and the verification *site key* are public; the verification
*secret* lives in the lab host's vault (`vault_addon_cloud_assessment_turnstile_secret`), never in the site, Git or
Terraform state.

## Quick start

Requires Python 3.15.2 or a later 3.15 release and [`uv`](https://docs.astral.sh/uv/) 0.13.7 or newer.

```bash
uv python pin --no-project 3.15 && uv sync --all-packages
uv run pytest -q --cov=src                          # unit, contract, security, manifest; coverage gate 85
CA_ALLOW_NO_TURNSTILE=1 PORT=8080 uv run python -m cloud_assessment_lab   # http://127.0.0.1:8080
curl -s http://127.0.0.1:8080/api/health
curl -s -X POST http://127.0.0.1:8080/api/assessments -H 'content-type: application/json' --data-binary @samples/sample-resource-graph.json
```

PowerShell:

```powershell
uv python pin --no-project 3.15; uv sync --all-packages
uv run pytest -q --cov=src
$env:CA_ALLOW_NO_TURNSTILE = "1"; $env:PORT = "8080"; uv run python -m cloud_assessment_lab
Invoke-RestMethod http://127.0.0.1:8080/api/health
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/api/assessments -ContentType application/json -InFile samples/sample-resource-graph.json
```

`CA_ALLOW_NO_TURNSTILE=1` is for local development and e2e only: without it and without `TURNSTILE_SECRET`, uploads
answer `503 turnstile_not_configured` (fail closed). Browser suite: `make e2e` (Playwright chromium). Container:
`docker compose up` (hardened, loopback-only).

## Repository map

| Path | What |
|---|---|
| `src/cloud_assessment_lab` | The lab application: `config.py` (`CA_*`), `edition.py` (import-time guard), `store.py`, `security/` (verification, headers, CORS, limits, rate limit, content-free logging), `routes/`, `app.py`, `__main__.py` |
| `web/` | The pane: `index.html`, `app.js`, `styles.css`, `theme.css` (HCW tokens copied with provenance) |
| `samples/` | 40 fictional rows (subscription `00000000-0000-0000-0000-000000000001`, `hcw-sample-*`, `eastus2`) in three export shapes; results pinned in a test |
| `tests/` | `unit`, `contract` (OpenAPI two-way), `security` (edition boundary, no secrets, content-free logs), `end_to_end` (manifest), `e2e` (Playwright, with a host page that applies the site's sandbox) |
| `UPSTREAM.md` | The working log of what the App released and what reaches this edition; read it before changing behaviour |
| `INTEGRATION.md` | The website integration guide (`guide-drift.yml` reads its catalogue row) |
| `api/` | The API contract (`openapi.yaml`, checked two-way by `tests/contract`); the README's screenshot is in `.github/assets/` |
| [`infrastructure/`](infrastructure/README.md) | Dockerfile (two stages, hash-pinned, uid 10001, `HEALTHCHECK`), `versions.env` |
| `scripts/` | `check-catalog.py` (schema drift, link hosts, the criteria catalog page), `check-docs-governance.py` (where Markdown may live, and its relative links), `follow_website_base.py` (moves the base image pin; run by `base-update.yml`), `check_release_version.py` (the release guard: the four version places, the tag and the changelog agree; run by `publish-images.yml`, `ci.yml` and `make lint`), `package-repository.{sh,ps1}` |

## Releases and artifacts

A `v*` tag builds the image, proves the edition boundary inside it, scans it (Trivy, HIGH/CRITICAL, fixed only), pushes
`docker.io/hybridcloudworks/img-ca-lab-addon:v<version>` with provenance and SBOM, attests it, and prints the
digest in the run summary. The website pins that digest in its lab-host `group_vars`; the digest is the only coupling.
The push is skipped unless the owner has enabled the Docker OIDC connection ([Lab-host deployment](https://docs.hybridcloudworks.com/addons/cloud-assessor/lab-host/)); `v0.1.0` and
the release candidate `v0.1.1-rc.1` were pushed that way. What each version contains is in [`CHANGELOG.md`](CHANGELOG.md).
Before anything is built, the release guard (`scripts/check_release_version.py`) refuses a tag that disagrees with the
version in the code or a changelog that is not ready, and a manual run of the workflow (the dry run) runs the same checks;
the steps are under "Releasing a version" in the [operations runbook](https://docs.hybridcloudworks.com/addons/cloud-assessor/operations-runbook/).
Release `0.1.1` is the first image that states its licence (`org.opencontainers.image.licenses=MIT`). It was published on
2026-10-27 by the tag `v0.1.1`: digest `sha256:95082857e3b866743ffa5c827c7b897d085e945d80aa4b710f58926b03170456`,
[release](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/releases/tag/v0.1.1), checks in `VALIDATION.md`.
Release `0.1.2` is the first image whose last stage applies Debian's security updates in a way that cannot be skipped or
stale, so it carries apt `3.0.4` and clears the website's Docker Scout gate (website issue
[1562](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1562)). It is published by the tag `v0.1.2`, which
is the owner's call and is not made by the pull request that prepares it.
Release `0.1.3` changes nothing but the version: it is a rebuild, so the image carries Debian's fixed zlib and clears
CVE-2026-76844 and CVE-2026-85091, which Docker Scout found in `v0.1.2` (website issue
[1600](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1600)). It is published by the tag `v0.1.3`, which
is the owner's call and is not made by the pull request that prepares it.
Release `0.1.4` is another rebuild with no change to the lab application: the image carries Debian's fixed glibc and
clears CVE-2026-19499 and CVE-2026-5435, which Docker Scout found in `v0.1.3`
([website run 45092780931](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/45092780931)). It is
published by the tag `v0.1.4`, which is the owner's call and is not made by the pull request that prepares it.
Release `0.1.5` is another rebuild with no change to the lab application: the image carries Debian's fixed `libzstd1`
and clears CVE-2026-124851, which the website's weekly image scan found in `v0.1.4` (website issue
[2009](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/2009)). It is published by the tag `v0.1.5`, which
is the owner's call and is not made by the pull request that prepares it.
Release `0.1.6` is another rebuild with no change to the lab application: the image is built on
`python:3.15.3-slim-trixie` to clear CVE-2026-136270 and CVE-2026-84243 in glibc, which Docker Scout found in `v0.1.5`
([website run 49742442018](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/49742442018)). It is
published by the tag `v0.1.6`, which is the owner's call and is not made by the pull request that prepares it.

## What the export cannot show

Spend and forecasts; budgets and cost alerts (not in the `resources` table); role assignments and Entra posture
(`authorizationresources`); diagnostic settings; policy compliance; subscription-level Defender plans; network flow and
private DNS resolution. Each maps to a criterion that answers `unknown` with that reason, and to the "Unknown by design"
panel in the pane and `report.md`.

## Contributing, security, license

[`CONTRIBUTING.md`](CONTRIBUTING.md) · [`SECURITY.md`](SECURITY.md) · [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) ·
MIT ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Coding-agent guidance: [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md).
