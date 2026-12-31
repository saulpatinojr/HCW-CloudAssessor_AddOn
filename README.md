<p align="center">
  <img src=".github/assets/banner.svg" alt="Cloud Assessor lab edition banner in the app's own purple: the Hybrid Cloud Works logo and name, a 'Lab edition' pill, the product name and the words 'Upload a Resource Graph export, get a scored assessment. No cloud connectivity by design. Expires after two hours', beside three resources, each linked to a score bar. It has a light and a dark version." width="100%">
</p>

<p align="center">
  <a href="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/ci.yml"><img alt="ci workflow status" src="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/security.yml"><img alt="security workflow status" src="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/security.yml/badge.svg"></a>
  <a href="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/publish-images.yml"><img alt="publish-images workflow status" src="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/publish-images.yml/badge.svg"></a>
  <a href="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/core-update.yml"><img alt="core-update workflow status" src="https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/workflows/core-update.yml/badge.svg"></a>
  <a href=".python-version"><img alt="Python 3.15.2 or later" src="https://img.shields.io/badge/python-3.15.2%2B-3776AB?logo=python&logoColor=white"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="lab edition, not production" src="https://img.shields.io/badge/lab%20edition-not%20production-F59E0B">
</p>

The full Cloud Assessor reads a client's Azure scope under a managed identity, which is right for an engagement and too
much to ask of someone who only wants to see what it finds. I built this lab edition so an architect can drop in a
Resource Graph export and read a scored result a minute later, with nothing to install and nothing that can reach Azure.

**Cloud Assessor, lab edition.** Upload an Azure Resource Graph export and get a scorecard per framework and pillar, a
findings table with the evidence, and a report bundle, scored against 25 paraphrased FinOps, Well-Architected cost and
Zero Trust criteria. There is no account, nothing to install in Azure, and **no cloud connectivity by design**: the
upload is processed in memory, returned only to the browser session that holds its owner token, and expires after two
hours or when you delete it. It is not an audit.

**Try it** on the website at [hybridcloudworks.com/tools/cloud-assessment](https://hybridcloudworks.com/tools/cloud-assessment)
(the pane has a built-in sample export), or run it on your own machine with the [quick start](#run-it-locally).

## Why a lab edition

The full product, [HCW-CloudAssessor_App](https://github.com/saulpatinojr/HCW-CloudAssessor_App), is an appliance that
runs in a client's subscription and reads it live under a managed identity. That is the right shape for an engagement
and the wrong shape for "let me see what this does". The lab edition runs the **same engine** on an export you make
yourself (the JSON that `az graph query` prints, or the CSV that Resource Graph Explorer downloads), so you can judge the
criteria and the report on a sample or on your own estate without granting anything to anyone.

| | Lab edition (this repository) | Full App |
|---|---|---|
| Input | An uploaded Resource Graph export | Live Resource Graph and Cost Management reads |
| Azure identity | None: it cannot construct a credential | User-assigned managed identity, Reader and Cost Management Reader |
| What it keeps | Nothing beyond two hours, in memory only | An in-memory snapshot, refreshed on a timer |
| Cost and spend criteria | `unknown`: an export carries no spend or budgets | Answered from Cost Management |
| Where it runs | Framed by hybridcloudworks.com, or on your machine | In the client's subscription |

![The Cloud Assessment pane after a run on the built-in sample: a line saying 40 resources, 25 criteria and 95 findings (55 pass, 27 fail, 7 unknown, 6 not applicable); three scorecards, FinOps 69.1, Well-Architected cost 67.1 and Zero Trust 68.9, each with its coverage and its pillars; and the start of the findings table with its criterion, severity, resource, type, state and reason columns.](.github/assets/cloud-assessment-sample-result.png)

*What a run looks like.* The picture shows the built-in fictional sample ("Use the sample export" in the pane), not a
real estate: every resource is named `hcw-sample-*` and the sample's one subscription is the placeholder
`00000000-0000-0000-0000-000000000001`.

## What it runs

The engine is not written here. It is the App's released wheel, `cloud-assessor-core`, pinned by URL on the
`# CORE_REF` line of [`pyproject.toml`](pyproject.toml) (today `v0.3.2`) and by sha256 in [`uv.lock`](uv.lock).
[`core-update.yml`](.github/workflows/core-update.yml) checks for a new release every six hours, tests it against this
edition's suites and opens the adoption pull request. Before that it checks GitHub's signed record that the App's own
release workflow built the wheel, and stops if it did not. Engine and catalog changes go upstream first; what reached this
edition, and what is still behind, is logged in [`UPSTREAM.md`](UPSTREAM.md).

Scoring is the engine's: severity weights critical 4, high 3, medium 2, low 1, and **unknown lowers coverage, never
score**. Every scorecard states its coverage, because an export cannot show everything (see
[what the export cannot show](#what-the-export-cannot-show)).

## Limits

| Upload | Rows per upload | Kept for | Stored at once | Uploads per client | Running at once |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **5 MB** | **5,000** | **120 minutes** | **200** | **10 per 10 minutes** | **2** |

A larger upload answers `413 too_large`; past the concurrency cap the API answers `503 overloaded` with
`Retry-After: 2`. When the store is full the oldest assessment is evicted first. The numbers come from
[`src/cloud_assessment_lab/config.py`](src/cloud_assessment_lab/config.py), and `/api/health` reports the upload, row
and expiry limits in force.

## The boundary

The lab edition is technically unable to construct an Azure credential, and it fails closed if anything suggests it
could:

- No cloud SDK ships in it, and an import guard refuses `azure`, `msal` and `boto3` even if one were installed later.
- It refuses to start when `IDENTITY_ENDPOINT`, `MSI_ENDPOINT`, `AZURE_CLIENT_SECRET`, `AZURE_FEDERATED_TOKEN_FILE`,
  `AZURE_CLIENT_ID` or `AZURE_TENANT_ID` is set ([`edition.py`](src/cloud_assessment_lab/edition.py)).
- [`tests/security/test_edition_boundary.py`](tests/security/test_edition_boundary.py) fails the build if any of that
  weakens, and [`publish-images.yml`](.github/workflows/publish-images.yml) proves `import azure` and `import msal` fail
  inside the built image before it is pushed.
- Uploads need human verification and answer `503` until it is configured; the one override is for local runs only.
- Owner tokens are stored hashed and compared in constant time; another session's id answers `404`. CORS allows exact
  origins only, and logs carry counts and codes, never content.
- Every report bundle carries a `NOT-AN-AUDIT.md`.

## How it flows

```mermaid
flowchart LR
  Export["Your Resource Graph export<br/>JSON or CSV"] -- "upload, after human verification" --> Lab
  subgraph AddOn["HCW-CloudAssessor_AddOn (this repository)"]
    Lab["Lab API<br/>in memory, owner token"]
    Engine["cloud-assessor-core wheel<br/>from HCW-CloudAssessor_App"]
    Lab --> Engine
  end
  Engine --> Result["Scorecards, findings,<br/>report bundle"]
  Result -- "this browser session only" --> Pane["Pane on<br/>/tools/cloud-assessment"]
  Result -. "expires after two hours" .-> Gone(("deleted"))
```

## How the website frames it

The site shows the pane in a sandboxed frame at `/tools/cloud-assessment`; nothing from this repository is installed
into the site's bundle. The pane is served from `https://cloud-assessment.lab.hybridcloudworks.com`, and the site's
status proxy reads `/api/health` (a flat object with `id` and `version` at the top level) before it mounts the frame.
The pane reports its state to the site by posting `{type: 'hcw-addon', id: 'cloud-assessment', state}`, where `state`
is `loading`, `ready`, `working` or `unavailable`, and it posts only to the origins listed in `/api/health.siteOrigins`.
The image is `docker.io/hybridcloudworks/img-ca-lab-addon`, published on `vX.Y.Z` tags and pinned by digest in the website's
lab-host configuration; the digest is the only coupling.

<details>
<summary><strong>Where each part of the integration is defined</strong></summary>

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

</details>

## Run it locally

You need Python 3.15.2 or a later 3.15 release and [`uv`](https://docs.astral.sh/uv/) 0.13.7 or newer.

bash:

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

> [!NOTE]
> `CA_ALLOW_NO_TURNSTILE=1` is for local development and the browser tests only. Without it, and without a
> verification secret, uploads answer `503 turnstile_not_configured`: that is the fail-closed design, not a bug.

The other entry points: `make lint` (ruff, catalog, docs governance, release guard), `make e2e` (the Playwright browser
suite) and `docker compose up` (the hardened container, published on `127.0.0.1:8080` only).

## What the export cannot show

Spend and forecasts; budgets and cost alerts (not in the `resources` table); role assignments and Entra posture
(`authorizationresources`); diagnostic settings; policy compliance; subscription-level Defender plans; network flow and
private DNS resolution. Each maps to a criterion that answers `unknown` with that reason, and to the "Unknown by design"
panel in the pane and `report.md`.

## Documentation

| Page | What it covers |
|---|---|
| [Cloud Assessor lab edition](https://docs.hybridcloudworks.com/addons/cloud-assessor/) | The lab edition's section on the documentation site |
| [User guide](https://docs.hybridcloudworks.com/addons/cloud-assessor/user-guide/) | How to make the export, what the pane does, what an export cannot show |
| [Output bundle](https://docs.hybridcloudworks.com/addons/cloud-assessor/output-bundle/) | The files in the report bundle |
| [Criteria catalog](https://docs.hybridcloudworks.com/addons/cloud-assessor/criteria-catalog/) | All 25 criteria, generated from the installed engine |
| [Threat model](https://docs.hybridcloudworks.com/addons/cloud-assessor/threat-model/) | In-memory data, owner tokens, limits, fail-closed verification, the edition boundary |
| [Lab-host deployment](https://docs.hybridcloudworks.com/addons/cloud-assessor/lab-host/) | How the website's lab host runs the image |
| [Operations runbook](https://docs.hybridcloudworks.com/addons/cloud-assessor/operations-runbook/) | Day-to-day operation and releasing a version |
| [Cloud Assessor App](https://docs.hybridcloudworks.com/apps/cloud-assessor/) | The full product this edition is cut from |

> **Status:** lab edition, not production. Limitations are recorded in [`VALIDATION.md`](VALIDATION.md). Every
> criterion's reference link is marked `[VERIFY]` until the owner confirms it.

<details>
<summary><strong>Repository map</strong></summary>

| Path | What |
|---|---|
| `src/cloud_assessment_lab` | The lab application: `config.py` (`CA_*`), `edition.py` (import-time guard), `store.py`, `security/` (verification, headers, CORS, limits, rate limit, content-free logging), `routes/`, `app.py`, `__main__.py` |
| `web/` | The pane: `index.html`, `app.js`, `styles.css`, `theme.css` and `places.js` (the design files every HCW app shares), the logo and the font |
| `samples/` | 40 fictional rows (subscription `00000000-0000-0000-0000-000000000001`, `hcw-sample-*`, `eastus2`) in three export shapes; results pinned in a test |
| `tests/` | `unit`, `contract` (the rules all four add-ons share; OpenAPI two-way), `security` (edition boundary, no secrets, content-free logs), `end_to_end` (manifest), `e2e` (Playwright, with a host page that applies the site's sandbox) |
| `UPSTREAM.md` | The working log of what the App released and what reaches this edition; read it before changing behaviour |
| `INTEGRATION.md` | The website integration guide (`guide-drift.yml` reads its catalogue row) |
| `api/` | The API contract (`openapi.yaml`, checked two-way by `tests/contract`); the README's screenshot is in `.github/assets/` |
| [`infrastructure/`](infrastructure/README.md) | Dockerfile (two stages, hash-pinned, uid 10001, `HEALTHCHECK`), `versions.env` |
| `scripts/` | `check-catalog.py` (schema drift, link hosts, the criteria catalog page), `check-docs-governance.py` (where Markdown may live, and its relative links), `follow_website_base.py` (moves the base image pin; run by `base-update.yml`), `check_release_version.py` (the release guard: the four version places, the tag and the changelog agree; run by `publish-images.yml`, `ci.yml` and `make lint`), `refuse-published-tag.sh` (asks Docker Hub whether a version's image tag already exists, so a published version is never built and pushed a second time; run by `publish-images.yml`), `verify-engine-provenance.sh` (checks GitHub's signed record of who built a new engine release; run by `core-update.yml`), `package-repository.{sh,ps1}` |

</details>

<details>
<summary><strong>Releases and artifacts</strong></summary>

A `vX.Y.Z` tag builds the image, proves the edition boundary inside it, scans it (Trivy, HIGH/CRITICAL, fixed only), pushes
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
Release `0.2.0` gives the pane the look that the website and every HCW app share, fixes the start screen that overlapped
itself, and moves the engine to `cloud-assessor-core` 0.5.0 with no change to any result. It is published by the tag
`v0.2.0`, which is the owner's call and is not made by the pull request that prepares it.

**If a release stops half-way, or someone presses Re-run jobs.** A published version never changes: the website's lab
host uses the image by its digest (the fingerprint of the image), and every build applies Debian's security updates,
so a second build of the same commit is a different image. So before it builds anything, `publish-images.yml` asks
Docker Hub whether the image tag `vX.Y.Z` already exists, in a step named "This version is not already published"
(`scripts/refuse-published-tag.sh`). The image is pushed without a tag first and gets its `vX.Y.Z` tag last, after the
attestation (the signed record of where the image was built), so a run that stops earlier leaves no version tag.

If the answer is yes, the step is red and says "this version is already published; nothing was changed". If it cannot
get an answer (Docker Hub did not reply, or replied with an error), the step is also red and says "could not tell": it
never guesses. A run started by hand (**Run workflow**) is only allowed on `main`, and it never pushes. Only a tag of
the form `vX.Y.Z` starts the workflow.

The check protects versions released from the commit that added it onward. A re-run uses the workflow as it was when
the run first started, so the older release runs do not have it: do not press **Re-run jobs** on
[v0.1.5](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/47458541559) (until 4 January 2027),
[v0.1.6](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/49744784500) (until 15 January 2027),
[v0.2.0](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/52446416047) (until 28 January 2027).
GitHub allows a re-run for [30 days after a run started](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs),
so each button goes away by itself on the date shown.

| What happened | What a re-run does | What to do |
|---------------|--------------------|------------|
| The release finished, and someone pressed **Re-run jobs** | It stops at "This version is not already published". Nothing is rebuilt or moved. | Nothing. If a change is needed, release the next version. |
| The step says "could not tell" | Nothing was built or published. | Press **Re-run failed jobs**. An answer of "HTTP 429" (too many requests) often means the tag exists, so look at [`hybridcloudworks/img-ca-lab-addon` on Docker Hub](https://hub.docker.com/r/hybridcloudworks/img-ca-lab-addon/tags) first. |
| The run failed before the `vX.Y.Z` image tag was given (the build, a check, the scan, the push or the attestation) | It builds a new image and finishes. | If the cause was outside the repository (an outage), press **Re-run failed jobs**. If the cause is in the code or the workflow, a re-run cannot pick up a fix, because it runs the tagged commit: release the next patch version. Docker Hub may keep the first image as a digest that no tag points at; nothing uses it. |
| The run failed after the `vX.Y.Z` image tag was given | It stops: the version is published. | Nothing: the image is out and attested. Only the extra commit tag or the run's summary can be missing; the digest is on the [Tags page on Docker Hub](https://hub.docker.com/r/hybridcloudworks/img-ca-lab-addon/tags). |

"Release the next patch version" means the usual release steps with the last number of `X.Y.Z` raised by one. A tag is
never deleted or moved to get a second try.

</details>

## Contributing, security, license

[`CONTRIBUTING.md`](CONTRIBUTING.md) · [`SECURITY.md`](SECURITY.md) · [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) ·
MIT ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Coding-agent guidance: [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md).
