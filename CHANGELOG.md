# Changelog

All notable changes to this repository are recorded here. The format follows Keep a Changelog; versions are semver tags.

## [Unreleased]

### Security

- Three new flaws in SQLite's full-text search, CVE-2026-154739, CVE-2026-154740 and CVE-2026-159452, are reviewed and
  accepted until 2027-01-23 in `.trivyignore.yaml`. SQLite comes with the base image and has no fixed Debian 13 package.
  The lab does not use it: no installed file of the application names it, and importing every module does not load it.

### Fixed

- **A security advisory was named by the wrong number.** The image scan needs Trivy 0.72.0 or later because older
  versions have a flaw in how they install plugins. The notes, a workflow comment and a test message called it
  GHSA-69fq-xp46-6x23, which is another event: the malicious Trivy releases of March 2026. The right number is
  GHSA-8rc5-4fr6-64pw. The version used, 0.76.1, was right and has not changed.

## [0.2.1] - 2026-12-31

Fixes to how the lab handles its visitors' requests, and to how this repository builds and releases. The engine moves from
`cloud-assessor-core` 0.5.0 to 0.6.0, which changes only its version number, so the same upload gets the same scores and
findings. Publishing the image is the tag `v0.2.1`, which is not part of the pull request that prepares this version.

### Security

- **A new engine release is taken only when GitHub's signed record says the App built it.** `core-update.yml` pins
  each release by hash, but a hash only proves that the file has not changed since the pin was written; it does not
  say who made the file. The App attaches build provenance to its releases: a signed record of which repository,
  workflow and tag built them. Nothing here read it. Now `scripts/verify-engine-provenance.sh` downloads the release's
  wheel and that record, checks the hash against `uv.lock`, and has `gh attestation verify` check that the App's own
  `publish-core.yml` built it for that tag. It runs before any of the new engine's code runs, and again before the
  pull request is opened. If the record is missing, wrong or cannot be read, the run stops and nothing is adopted. It
  uses no token and needs no new permission. A release older than `v0.4.0` has no such record, so `core-update.yml`
  can no longer be told to go back to one. Ordinary CI runs and image builds are unchanged and make no extra download.

### Added

- **One contract test, the same in every add-on.** The four add-ons follow one integration standard, and nothing checked
  that they still do. `tests/contract/addon-contract.json` now lists 22 of its rules (the health answer, the headers,
  the error shape, the limits, human verification, owner tokens, expiry, the log), and `tests/contract/test_addon_contract.py`
  tests each one against the running app, offline, in the `test` job. A failure starts with the rule that is broken.
  Both files are shared with the other add-ons: `tests/contract/addon-contract.sha256` holds their fingerprints, and a
  change made here alone fails with the steps to follow.

### Fixed

- **An unexpected error no longer writes its text to the log, and its answer has the standard headers.** The handler for
  errors nobody planned for ran outside the part that adds the headers. Its 500 answer had none of them, and the server
  then wrote the error's full text and traceback to the container log, where it could quote an upload. The error is now
  caught inside that part. The answer is the same `internal_error`, and the log gets the error's class name only.
- **One slow upload no longer holds everybody else up.** The human-verification call and the assessment ran on the event
  loop (the one thread that answers every request), so while one upload waited, nothing else was answered. That includes
  `/api/health`, which the website reads with a 5-second limit, so a healthy tool could show as unavailable. Both now run
  in threads of their own. This also makes the documented limit of two assessments at once real: before, the second
  always waited for the first. A place is taken before the export is read, so a busy lab answers `503 overloaded` first.
- **Three smaller points Cloud Crawler already had right.** An upload that takes more than 30 seconds to arrive is refused
  with `408 request_timeout`; before, it could hold a connection open. A client is counted by its IP address, an IPv6
  client by its /64 network (the block one subscriber gets), and text that is not an address is ignored. JSON nested too
  deep to read, and a refusal from the verification service without reasons, answer `400 invalid_json` and
  `403 turnstile_failed`; both used to answer 500. `src/cloud_assessment_lab/security/limits.py` is now the same as Cloud Crawler's.
- **A release that is already published is not published again.** `publish-images.yml` builds the lab image on a
  version tag and pushes it to Docker Hub. Two things could have published a version a second time. Pressing
  **Re-run jobs** on an old release run keeps the tag, so the run would have built a new image (every build applies
  Debian's security updates, so it is never the same image twice) and moved the version tag to it. And the **Run
  workflow** box lets a person pick a tag, and such a run was treated as a release, because only the ref was
  checked and not what started the run. Now the workflow asks first, in a step named "This version is not already
  published": `scripts/refuse-published-tag.sh` asks Docker Hub, without signing in, whether `img-ca-lab-addon:vX.Y.Z`
  exists, and stops the run when the answer is yes or when it cannot get an answer. It is the script
  HCW-CloudAssessor_App uses, with only the image name in its header changed. The dry run asks the same question
  about the version it rehearses. A run started by hand is only allowed on `main` (a first step refuses any other
  ref), and every step that can reach Docker Hub now needs the event to be a tag push, not only the ref to be a tag.
  The image is pushed without a tag and gets its `vX.Y.Z` tag last, after the attestation, so a run that stops
  half-way leaves no version tag and can be re-run. The workflow now starts only for a tag of the form `vX.Y.Z`
  (`v[0-9]+.[0-9]+.[0-9]+`), not for any tag that begins with `v`; the release guard already refused every other
  shape. The check covers versions released from this change onward: a re-run uses the workflow as it was when its
  run started, so these release runs must not be re-run while GitHub still offers it (30 days after a run
  started): [v0.1.5](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/47458541559) (until 4 January 2027), [v0.1.6](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/49744784500) (until 15 January 2027), [v0.2.0](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/actions/runs/52446416047) (until 28 January 2027).
  No job is renamed, so the required checks are the same. What to do on a re-run and after a release that stopped
  half-way is in [README.md](README.md), "If a release stops half-way". `tests/unit/test_refuse_published.py`
  holds the script and the order of the steps. No behavior changes for visitors.

### Changed

- **Every workflow has a concurrency group and every job a time limit.** A concurrency group is GitHub's rule that
  runs sharing a name go one at a time. A newer push to a pull request now cancels the run on its older commit, which
  nobody needs. A push to `main` is never cancelled: its group is named after the commit, so every merged commit keeps
  a run of its own. A publish is never cancelled and each tag has a group of its own. `core-update` and the `@claude`
  job wait for a run in progress and never cancel it; `@claude` requests on different tickets do not wait for each
  other. If three `@claude` requests land on one ticket while the first is still running, the second is dropped and
  shows as cancelled, because GitHub keeps only one waiting run in a group. Each job that had no `timeout-minutes` has
  one now: about three times its longest successful run of the last 30, and never under 5 minutes (45 for the browser
  tests, whose longest run took 14 minutes 40 seconds, and for the `core-update` job that runs them when it finds a
  release; 30 for the publish, so that a slow run is not cut between the push and the attestation step that follows
  it), so a stuck job stops then and not after GitHub's default of six hours. The names of the required checks are
  unchanged. Tests hold both rules. No behavior changes.
- **The `@claude` job sets up Python 3.15, uv and Node.js 26, like `ci.yml`.** It used the GitHub runner's own Python 3.14 and Node.js 24, and the
  runner has no uv. A test keeps the job on the versions `ci.yml` uses. No behavior changes.
- **The `@claude` job writes no credit line and commits under the owner's name.** The owner is the only author of this
  repository. The job now tells Claude never to add a `Co-authored-by`, `Generated with`, `Generated by` or
  `Claude-Session` line, to push its branch and leave the pull request to a session, and it saves commits under the
  owner's GitHub name, not `claude[bot]`. These are the same three settings the website repository's `claude.yml` has
  had since 2026-12-28; this copy lacked them. No behavior changes for visitors.
- **The logo file no longer carries an embedded file-credential record.** `web/logo.svg` held a C2PA record that the
  tool that saved it had added. Only that metadata is gone: the drawing is the same, and the file goes from 8.3 KB to
  0.6 KB. No behavior changes.
- **The README pictures have the new HCW app look.** The banner (`.github/assets/banner.svg`) is redrawn in Cloud
  Assessor's own purple, with the Raincloud logo and the Figtree lettering, and it follows the reader's light or dark
  setting. The sample-result picture shows today's pane with the same built-in sample and the same numbers as before.
  The banner's description and the badge colors follow. No behavior changes.

## [0.2.0] - 2026-12-28

The pane gets the look that the Hybrid Cloud Works website and every HCW app now share: the Raincloud logo, CloudAssessor's own
purple and the Figtree font. The start screen no longer overlaps itself. The engine moves from `cloud-assessor-core` 0.3.2 to
0.5.0, whose changes are to the App's own wording and to deployment, so the same upload gets the same scores and findings here.
The image is published by the tag `v0.2.0`, which is the owner's call and is not made by the pull request that prepares this
version.

### Security

- **`starlette` moves from 1.10.0 to 1.11.2** (reported by a third-party dependency scanner on 2026-12-21). 1.11.2
  stops a route pattern with two parameters in one path segment from backtracking, a denial-of-service fix, and 1.11.1
  anchors route patterns to the true end of the path. No route here uses two parameters in one segment, so no route
  changes behaviour. `uv.lock` was regenerated with `uv lock --upgrade-package starlette` using the pinned uv 0.13.8.
  The same scanner's low-severity "timing attack" note on `turnstile_required` in `config.py` was a false alarm (it
  compared the secret with an empty string, which tells an attacker nothing); the line now reads
  `bool(self.turnstile_secret)`, which means the same and no longer trips the scanner.

### Changed

- **The pane has the new HCW app look.** CloudAssessor's own color (purple), the Raincloud logo, the Figtree font and a
  row of places that stays in view: Upload, then Scorecard, Findings, Unknown and Report once there is a result.
  `web/theme.css`, `web/styles.css` and `web/places.js` are the shared design files that every HCW app holds, so they are
  the same in the App. Each severity in the findings has a shape of its own before the word. What the pane does, its
  words, its addresses and what it says to the website are unchanged.

- **`INTEGRATION.md`'s copy of the website catalogue row now links the documentation site.** Its `docsUrl` was this repository's README; it is now https://docs.hybridcloudworks.com/addons/cloud-assessor/, matching the website's row after website pull request [2261](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/2261). The Cloud Assessor summary in it also changes from "reliability, security, cost and operations criteria" to "FinOps, cost optimisation and Zero Trust criteria", what this edition's catalogue actually holds. No behaviour changes.

- **`README.md` is rewritten as a visual front page, with a banner at `.github/assets/banner.svg`** (the Cloud Assessor
  green with a "Lab edition" pill; the screenshot in `.github/assets/` is reused). It now says why a lab edition exists
  and how it differs from the full App, what it runs (the App's released engine wheel, pinned on the `# CORE_REF`
  line), the limits as a number board (5 MB, 5,000 rows, 120 minutes, 200 stored, 10 uploads per 10 minutes, 2 at
  once), the edition boundary, a flow diagram, how the website frames the pane, the local run, and the documentation
  site pages. The integration table, the repository map and the release history are kept in collapsed sections. No
  behaviour changed.

- **The documentation moved to the HCW documentation site, https://docs.hybridcloudworks.com/addons/cloud-assessor/** (owner decisions of 2026-12-20, "the wiki does not
  exist anymore and /docs should not [be] documentation", and of 2026-12-21, which moved the AddOns' own documentation).
  This repository has no `docs/` folder any more. The user guide, the output bundle, the threat model, the website
  routes, the lab-host deployment, the appliance pointer, the operations runbook, the generated criteria catalog and the
  decision records 0001 to 0003 are pages of the site's "Cloud Assessor AddOn" section, written in the website
  repository's `docs/addons/cloud-assessor/`; new decision records are written there (next number 0004). The copies of
  the MigrateOrchestrator App's ADR-0008, ADR-0011 and ADR-0028 were identical to the records already on the site, so they
  were not moved; the site's decision log links them, and keeps the note of 2026-10-31 that was at the top of the
  ADR-0028 copy. What a check, a workflow or an agent reads stayed in the repository, outside `docs/`:
  `docs/whats-new-upstream.md` is now `UPSTREAM.md` and `docs/website-integration/integration-guide.md` is now
  `INTEGRATION.md` (both at the root; `guide-drift.yml` passes `guide-path: INTEGRATION.md` to the website's reusable
  check, whose pinned commit supports it), `docs/api/openapi.yaml` is now `api/openapi.yaml`, and the README's screenshot
  is in `.github/assets/`. Every reference was updated: `CLAUDE.md` (with a new "Documentation model" section), `AGENTS.md`,
  `CONTRIBUTING.md`, `SECURITY.md`, `NOTICE`, `README.md`, the pull request template, the copilot instructions,
  `dependabot.yml`, the workflows, the tests and `repository.manifest.json`.
- **The criteria catalog page is generated here and published on the site.** `scripts/check-catalog.py --doc` now also
  takes `--out FILE`; `make rules-doc` writes the page into the website clone beside this one
  (`../HCW-HybridCloudWorks/docs/addons/cloud-assessor/criteria-catalog.md`). The `catalog-check` job no longer compares
  a committed `docs/rules/catalog.md`: it checks that the page generates and that two generations are identical, and
  `tests/unit/test_catalog_doc.py` does the same in the test job. `core-update.yml` no longer regenerates the page or
  carries it from the bump job to the job that holds the App key: the artifact may now hold only `pyproject.toml` and
  `uv.lock`, and one that carries anything else, the old catalog page included, is refused. The pull request template
  says how to refresh the site page after a bump whose catalog changed.

### Security

- **The image scan now uses a Trivy version chosen here, 0.76.1, instead of whatever the scan action ships with.**
  Trivy is the scanner `publish-images.yml` runs on the image before a release. The scan action
  (`aquasecurity/trivy-action` v0.36.0) installs Trivy v0.70.0 unless told otherwise, and Trivy releases before 0.72.0 have a
  path-traversal flaw in their plugin handling (GHSA-8rc5-4fr6-64pw). The gate step now sets `version: v0.76.1`, the
  same release `HCW-CloudCrawler_App` scans with; the action hands it to `aquasecurity/setup-trivy`, which downloads
  that release and checks it against the release's sha256 checksums. The register pass right after it skips setup and
  runs the same binary. `tests/security/test_image_accepted_risk.py` now fails when the pin is removed, is not one exact
  release, is older than 0.72.0, is written twice, or when the gate skips setup or the register pass sets a version of
  its own.
- **A weekly reminder now opens an issue before an accepted-risk entry runs out.** Every entry in `.trivyignore.yaml`
  has an expiry date; on that date the finding shows again in the scan and the register test fails on every pull
  request. The new workflow `.github/workflows/register-expiry.yml` runs every Monday at 03:41 UTC (and by hand), looks
  14 days ahead, and when an entry is due (or already past its date) opens one issue labelled `image-scan-register`
  that lists the entries and says what to do. It never opens a second issue while one is open, and a register it
  cannot read, with no entries or with an entry missing its date or id, fails the run so the daily session sees it.
  An entry passes only with a `YYYY-MM-DD` date and a `CVE-` or `GHSA-` id, so nothing else from the file reaches
  the issue, and the issue says to close it in the pull request that removes the entries or moves their dates. It
  uses only the built-in `GITHUB_TOKEN` (read the repository, write issues); no new secret. GitHub turns off a public
  repository's scheduled workflows after 60 days with no activity, so the register test failing on pull requests stays
  the second safety net. `tests/security/test_register_expiry_workflow.py` holds its triggers, permissions, runner,
  pins and script, and runs the script against the real register and made-up ones with the real `yq` (mikefarah's)
  and stand-ins for `gh` and `date`; it also shows that `.expired_at + " " + .id` fails there, because `yq` reads the
  unquoted date as a timestamp. Both new files are listed in
  `repository.manifest.json`, and the register's header mentions the reminder.
- **The image scan now has an accepted-risk register, so findings with no fix are seen and decided.** The scan in
  `publish-images.yml` (the release and its dry run) only ever failed on HIGH or CRITICAL findings that have a fix
  ("fixed only"), so findings with no fix yet were never shown to anyone. That check, the gate, is unchanged and still
  stops the run. A second pass of the same pinned Trivy now runs right after it, includes findings with no fix, and
  lists every one that the new file `.trivyignore.yaml` does not accept, as a warning and a table in the run summary.
  It does not fail the run, and a broken register pass shows a warning rather than a silent result. Each entry in `.trivyignore.yaml` (the "register") names the
  vulnerability, gives a reason a stranger can check, names the owner who answers for it, and has an expiry date at
  most 180 days ahead, after which the finding shows again. The gate never reads the file, so an entry can never hide
  a finding that has a fix. The file starts with the 14 HIGH findings with no fix in the published image v0.1.6 (all
  in the Debian 13 base: ncurses, systemd, acl, util-linux, perl-base, SQLite, dpkg and glibc), each with a reason
  checked on that image, all expiring on 2027-01-23. The entries were proposed by a session on 2026-12-18 and reviewed
  in its pull request; `owner` names who answers for each decision, and renewing or removing an entry is a reviewed
  change. The reasons follow the owner's accepted register in `HCW-CloudCrawler_App` and were re-checked for this
  image; the owner can reject any entry by removing it. Four util-linux reasons rest partly on how the container is
  run (every capability dropped and `no-new-privileges`, set by `docker-compose.yml` and the website's lab-host role,
  not by the image), and the register's header says so. The summary reads the report only when it is Trivy's JSON
  format 2 with a list of results, so an empty or changed report shows a warning instead of "every finding accepted",
  and it escapes every value it copies into a warning or a table cell. `tests/security/test_image_accepted_risk.py` fails on every pull
  request when an entry is incomplete, past its date, too far ahead or listed twice, or when the gate or the register
  pass is weakened or moved (including a Trivy setting in the workflow's or the job's settings, a separate cache
  folder for either pass, a `trivy.yaml` at the root, or a summary step that is not `if: always()`), and it runs the
  summary step's own shell against made-up reports. `.trivyignore.yaml` is listed in `repository.manifest.json`, and the threat model
  (`docs/security/threat-model.md`) says what the scan now does. The image itself does not change, and this entry does
  not change the version.
- **The build now stops if the image ever gains what three unfixable base-image findings need.** The base image
  (Debian 13) carries three HIGH findings that Debian has said it will never fix in Debian 13 (`no-dsa`):
  CVE-2026-119586 in `libsqlite3-0` (the flaw is in the `sqlite3` command-line program), CVE-2026-91094 in `dpkg` (the
  flaw is in `dpkg-source`, part of `dpkg-dev`) and CVE-2026-146838 in glibc (it needs a Yiddish `yi_US` locale, or
  another CP1255 or CP1258 one, to be in use). The image scan in `publish-images.yml` reports only findings that have
  a fix ("fixed only"), so these three never show there. Today none of them can be reached, because the image has no
  `sqlite3` program, no `dpkg-source` and no such locale. The `image` job of `ci.yml` (every pull request) and the
  edition boundary step of `publish-images.yml` (the dry run and the release) now check all three and fail if one
  appears, and `tests/security/test_image_unfixable_findings_guard.py` fails if a check is removed from either
  file. The check of the locale settings (`LANG`, `LC_ALL`, `LC_CTYPE`) first missed CP1258 and a lower-case `yi_us`,
  although the list of installed locales already covered both; it now catches `yi_US` in any letter case, CP1255 and
  CP1258, and the test runs the pattern in a shell to prove it. The image itself does not change, and this entry does
  not change the version.

### Fixed

- **`VALIDATION.md` no longer calls the license undecided.** Under "Limitations recorded" it said the MIT license was
  `[REVIEW REQUIRED]` because the upstream decision R-003 was undecided. The owner decided it on 2026-10-25 (MIT, and
  the repository is public; R-003 in `HCW-CloudAssessor_App`'s `REVIEW.md`), and `LICENSE`, `NOTICE` and
  `pyproject.toml` already said MIT. Documents only; nothing in the application or the image changed.
- **The start screen of the pane no longer overlaps itself.** Two faults, both in how the pane is drawn
  (`web/styles.css` only); no text, behaviour or message to the website changed.
  - The dashed box you drop a file on sat on top of the paragraph above it and the buttons below it. It is a `<label>`,
    which a browser lays out as part of a line of text unless told otherwise, so its 24px of padding spilled over its
    neighbours. `.dropzone` now has `display: block` and `margin-top: 10px`.
  - "Download sample JSON" and "Download sample CSV" were dark and underlined while "Use the sample export" beside
    them was light. The two downloads are links (`<a class="button secondary">`) and the rule for the light style was
    written for `button.secondary` only. `a.button` and `a.button.secondary` now give links the same look.

  These are the rules Cloud Crawler's pane already has, and the Network Assessment pane got the same fix. The findings
  table was checked too and already fits its box at 1280 px, so it was left alone. **The live tool keeps the old look
  until the next release:** the website shows the published image, and a new image is published only when the owner
  cuts the next version tag. This entry does not change the version.

### Added

- **`scripts/check-docs-governance.py`**, run by `tests/unit/test_docs_governance.py` in the test job and by `make lint`:
  it refuses any file under `docs/`, any `wiki/` folder, Markdown outside the short allowed list in `CLAUDE.md`, and a
  relative link in that Markdown to a file that does not exist.
- **A picture of the tool in the README.** `README.md` now shows the pane after a run on the built-in fictional sample
  (`.github/assets/cloud-assessment-sample-result.png`, listed in `repository.manifest.json`), with links to the two pages
  that describe what a run gives back. Every resource in the picture is named `hcw-sample-*`; nothing in it is real.
- **A release guard, the same one the Cloud Crawler add-on has.** A `v*` tag publishes the image and cannot be taken
  back, so `publish-images.yml` now runs `scripts/check_release_version.py` before it builds anything. On a tag it
  refuses the run unless the tag is `v` plus the version that `pyproject.toml`, `__version__`,
  `repository.manifest.json` and the `uv.lock` entry all name, `CHANGELOG.md` has a dated, non-empty section for that
  version and nothing left under `[Unreleased]`, and the tagged commit is on `main`. A manual run (the dry run, which
  never pushes) runs the same checks with `--rehearse`, taking the tag to be `v` plus the code's version, and is also
  red when that tag already exists, so a green dry run on a commit means its tag will pass. `make lint` and the `lint`
  job of `ci.yml` run the no-tag check on every pull request, so the four version places cannot drift apart. The
  checkout of the publish job now fetches the full history, which the "is on `main`" check needs. Tests:
  `tests/unit/test_release_guard.py` and `tests/security/test_publish_images_release_guard.py`. The steps are under
  "Releasing a version" in `docs/operations/runbook.md`. No new secret and no change to any job's permissions. A release-candidate tag such as `v0.1.1-rc.1` (published once,
  before the guard) is now refused: such a tag publishes nothing, but its name is then used up. Until the next release
  pull request raises the version, a manual dry run on `main` is red by design, on the existing `v0.1.6` tag and on this
  entry under `[Unreleased]`.

## [0.1.6] - 2026-12-16

This release exists to rebuild the published image on the newer base image. The website's weekly Docker Scout check
(the scan that looks for known vulnerabilities in the images the lab host runs) failed on the published
`img-ca-lab-addon:v0.1.5` with two HIGH findings that have a fix available, both in glibc (the GNU C library, a system
package that comes with the base image): `CVE-2026-136270` and `CVE-2026-84243`, fixed in Debian's `2.41-12+deb13u6`
([website run 49742442018](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/49742442018)). `v0.1.5`
was built on `python:3.15.2-slim-trixie`; `main` has since moved to `python:3.15.3-slim-trixie`. A published image does
not change, so the fix reaches the lab host only through a new build, and a new build is published only by a new tag.
The image is published by the tag `v0.1.6`, which is the owner's call and is not made by the pull request that prepares
this version.

The lab application's own code did not change since `v0.1.5`: `src/` (apart from the version string), the pane
(`web/`), the API description (`docs/api/openapi.yaml`) and the samples are identical. The version moves from `0.1.5` to
`0.1.6` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only), in `__version__`
(`src/cloud_assessment_lab/__init__.py`), in `repository.manifest.json` and in the two sample lines of
`docs/operations/runbook.md`, so `/api/health` and the `X-Addon-Version` header say `0.1.6`. `docs/api/openapi.yaml`
keeps `info.version: 0.1.0`, because that field is the version of the API document and the API has not changed.

### Changed

- **The image is republished on `python:3.15.3-slim-trixie`, so the lab host can leave `v0.1.5`**, which Docker Scout
  flags for two HIGH glibc vulnerabilities with a fix available (`CVE-2026-136270` and `CVE-2026-84243`, fixed in
  `2.41-12+deb13u6`;
  [website run 49742442018](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/49742442018)).
  The base image moved to the website's current digest of `python:3.15.3-slim-trixie` (`sha256:b70a7fb3e60c…`) on
  `main` before this release ([#141](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/141)); this release
  only publishes a build of it. The image's last stage still applies Debian's updates on every publish run, so the build
  also picks up any newer fix Debian's archive serves that day.
- Dependabot's updates since `v0.1.5`, listed here because they did not add entries of their own: uvicorn 0.55.0 to
  0.56.0 ([#138](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/138)) and fastapi 0.165.1 to 0.165.2
  ([#139](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/139)), both of which reach the image, and
  `anthropics/claude-code-action` v1.0.295 to v1.0.296 in `claude.yml`
  ([#140](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/140)), which does not. The engine pin stays
  `cloud-assessor-core 0.3.2`.
- Dependencies brought up to date (owner request of 2026-12-05). Nothing in the lab application's own code, the pane or
  the engine changed; the engine stays `cloud-assessor-core` 0.3.2 (the `# CORE_REF` line), and the Cloud Assessor,
  Cloud Crawler and Network Assessment add-ons now lock the same version of every package they share.
  - Python: `pyproject.toml` moves fastapi 0.165.0 to 0.165.1 (uvicorn was already 0.55.0, the newest), and `uv lock
    --upgrade` (uv 0.13.8, the version `ci.yml` pins) moved every locked package to its newest release the pins allow:
    anyio 4.15.1 to 4.16.0, cachecontrol 0.14.4 to 0.15.0, charset-normalizer 3.5.2 to 3.5.3, click 8.5.0 to 8.5.1,
    coverage 7.17.0 to 7.18.0, fastapi 0.165.0 to 0.165.1, filelock 4.2.11 to 4.3.3, idna 3.20 to 3.21, markdown-it-py
    4.2.0 to 4.3.0 and opentelemetry-api 1.45.2 to 1.46.1. Of these, anyio, click, fastapi, idna and opentelemetry-api
    are in the set the image installs; the rest are test and audit tools. `pip-audit` finds no known vulnerability in
    the new runtime set.
  - GitHub Actions, still pinned by full commit: `actions/setup-node` 7.1.0 to v7.2.0 (`8fccf151`) in `ci.yml` (`e2e`
    job) and `core-update.yml`; `anthropics/claude-code-action` v1.0.291 to v1.0.295 (`55f40d5a`) in `claude.yml`;
    `github/codeql-action` `init` and `analyze` in `security.yml` (an untagged commit `7bac640a`, commented only `# v4`)
    move to v4.39.5 (`915412ff`), the same commit Cloud Crawler's CodeQL workflow already used; and the website's
    reusable `addon-guide-check.yml` in `guide-drift.yml` from `813fa7ba` to `f6ab9569` (the website's `main` today, the
    pin MigrateOrchestrator already uses), because that file changed on the website since the old pin: it now also
    fetches the two helper scripts the drift check was split into. Every other pin was already the newest release; their
    comments now name the exact version (`# v7.0.1` instead of `# v7`), so a reader no longer has to look a commit up to
    know what it is.

## [0.1.5] - 2026-12-02

This release exists to rebuild the published image so that it carries Debian's fixed `libzstd1` (the Zstandard
compression library, a system package that comes with the base image). On 2026-12-01 the website's weekly image scan
found one HIGH vulnerability with a fix available in the published `img-ca-lab-addon:v0.1.4`:
`CVE-2026-124851` in `libzstd1` at `1.5.7+dfsg-1`, fixed in `1.5.7+dfsg-1+deb13u1`
([website run 46595476556](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/46595476556), tracked in
[HCW-HybridCloudWorks#2009](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/2009)). Nothing in this
repository has to change to fix the finding: the image's last stage already applies Debian's updates on every publish
run, with a per-run cache bust so an older upgrade result is never reused (the Security entry of `0.1.2` below). An
image that is already published does not change, though, so the fix reaches the lab host only through a new build, and
a new build is published only by a new tag. The image is published by the tag `v0.1.5`, which is the owner's call and
is not made by the pull request that prepares this version.

The lab application's own code did not change since `v0.1.4`: `src/` (apart from the version string), the pane
(`web/`), the API description (`docs/api/openapi.yaml`) and the samples are identical. What landed on `main` since
`v0.1.4` is listed under "Changed" and "Fixed" below, plus changes that are not listed separately: the base image moved
twice to the website's current digest of `python:3.15.2-slim-trixie` (from `sha256:65a65fc7b30b…` to
`sha256:63bb298d2b7b…`, then on 2026-12-01 to `sha256:08a4c22c92b7…`,
[#129](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/129)), and Dependabot's dependency updates, of
which these reach the image: fastapi 0.162.2 to 0.165.0, pydantic 2.14.3 to 2.14.4 (with pydantic-core 2.50.4 to
2.50.5) and annotated-doc 0.0.5 to 0.0.7. The engine pin stays `cloud-assessor-core 0.3.2`.

The version moves from `0.1.4` to `0.1.5` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only), in
`__version__` (`src/cloud_assessment_lab/__init__.py`), in `repository.manifest.json` and in the two sample lines of
`docs/operations/runbook.md`, so `/api/health` and the `X-Addon-Version` header say `0.1.5`. `docs/api/openapi.yaml`
keeps `info.version: 0.1.0`, because that field is the version of the API document and the API has not changed.

### Changed

- **`docs/whats-new-upstream.md` notes that App releases gain a provenance file**
  ([HCW-CloudAssessor_App#115](https://github.com/saulpatinojr/HCW-CloudAssessor_App/pull/115)). Each App release will
  carry `cloud_assessor_core-<version>.intoto.jsonl`, the engine's build provenance. Nothing here changes: the engine
  is still pinned by URL and by sha256 in `uv.lock`.

### Fixed

- **A Copilot review no longer starts the `@claude` workflow** (the same change as
  [HCW-HybridCloudWorks#1946](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1946)).
  `.github/workflows/claude.yml` also started on a pull request review and on a comment on a line of the diff, so each
  Copilot review started it, and GitHub holds any run that Copilot starts until a person approves it
  ([GitHub changelog, 2025-04-15](https://github.blog/changelog/2025-04-15-upcoming-breaking-changes-and-releases-for-github-actions/)).
  In the website repository every review left held runs and a red "failure" run with no jobs. No review or line
  comment here had asked for `@claude`, so the two triggers are removed. `@claude` still works in an issue and in any
  comment on an issue or on a pull request's conversation tab; to ask about a line, name the file and line in that
  comment. A new test, `tests/security/test_claude_workflow_triggers.py`, fails if either trigger comes back or if
  any way the workflow can start stops checking who wrote the comment or issue.
- **The test that guards who may start the `@claude` workflow no longer has two blind spots**
  ([#127](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/issues/127); the same fix as
  [HCW-HybridCloudWorks#1950](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1950)).
  `tests/security/test_claude_workflow_triggers.py` used to cut the job's `if:` condition into its ways in only where
  a line ended in `||`, so a condition added after `||` in the middle of a line was never checked for the author rule,
  and it read only the `claude` job, so a second job with a weaker condition passed. It now cuts at every `||` outside
  brackets and quotes, requires each piece to name its event and carry the author check, and fails when the workflow
  has any job but `claude`. New test cases feed it edited copies of the workflow text (a bare `contains(...)` after a
  mid-line `||`, a second job) and show both are caught. `.github/workflows/claude.yml` is unchanged; no hole was found
  in it.

## [0.1.4] - 2026-11-23

This release exists to rebuild the published image so that it carries Debian's fixed glibc (the GNU C Library, the
basic system library every program in the image uses). On 2026-11-23 Docker Scout (the scanner behind the website's
gate, which refuses a lab image with a known, fixable vulnerability) found two HIGH glibc vulnerabilities in the
published `img-ca-lab-addon:v0.1.3`, in the packages `libc6` and `libc-bin` at `2.41-12+deb13u4`
([website run 45092780931](https://github.com/saulpatinojr/HCW-HybridCloudWorks/actions/runs/45092780931), tracked in [HCW-HybridCloudWorks#1779](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1779)):
[CVE-2026-19499](https://security-tracker.debian.org/tracker/CVE-2026-19499), a write past the end of a buffer in
`strfmon`, and [CVE-2026-5435](https://security-tracker.debian.org/tracker/CVE-2026-5435), a write past the end of a
buffer in three old DNS debugging functions. Debian fixed both in `glibc 2.41-12+deb13u5`, which arrived with
Debian 13.8 on 2026-11-21. The base image this repository follows, the website's pin of `python:3.15.2-slim-trixie`
(`sha256:65a65fc7b30b…`), was built on 2026-11-05 and Docker Hub still serves that same digest for the tag, so there is
no newer base to move to yet. Nothing in this repository has to change to fix the findings: the image's last stage
already applies Debian's updates on every publish run, with a per-run cache bust so an older upgrade result is never
reused (the Security entry of `0.1.2` below). An image that is already published does not change, though, so the fix
reaches the lab host only through a new build, and a new build is published only by a new tag. The image is published
by the tag `v0.1.4`, which is the owner's call and is not made by the pull request that prepares this version.

The lab application's own code did not change since `v0.1.3`: `src/` (apart from the version string), the pane
(`web/`), the API description (`docs/api/openapi.yaml`) and the samples are identical. What landed on `main` since
`v0.1.3` is listed under "Added", "Changed" and "Fixed" below, plus changes that are not listed separately: the base
image moved to the website's current digest of `python:3.15.2-slim-trixie` (from `sha256:e97b88e416c3…` to
`sha256:65a65fc7b30b…`), and Dependabot's dependency updates, of which two reach the image (fastapi 0.162.0 to 0.162.2
and pydantic 2.14.1 to 2.14.3, with the packages they pull in). The engine pin stays `cloud-assessor-core 0.3.2`.

The version moves from `0.1.3` to `0.1.4` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only), in
`__version__` (`src/cloud_assessment_lab/__init__.py`), in `repository.manifest.json` and in the two sample lines of
`docs/operations/runbook.md`, so `/api/health` and the `X-Addon-Version` header say `0.1.4`. `docs/api/openapi.yaml`
keeps `info.version: 0.1.0`, because that field is the version of the API document and the API has not changed.

### Added

- **An `@claude` mention now starts Claude Code** (owner request 2026-11-14). A new workflow, `.github/workflows/claude.yml`, runs the Claude Code action when the owner, a member or a collaborator writes `@claude` in an issue, a pull request comment or a review; before this, such a comment did nothing. It signs in with the `CLAUDE_CODE_OAUTH_TOKEN` repository secret (the owner's Claude subscription, not an API key) and needs the [Claude GitHub App](https://github.com/apps/claude) installed on the repository. It follows the [official example](https://github.com/anthropics/claude-code-action/blob/main/examples/claude.yml), with both actions pinned to a commit, the `ubuntu-26.04` runner, a 60-minute limit, a read-only job token (the action writes with the app's own token) and a check on who wrote the comment, because the repository is public. It works only once the file is on `main`, the secret is saved and the app is installed.

### Changed

- **`CLAUDE.md` now says where a new credential is registered** (owner instruction 2026-11-22). A token, key or certificate added here, or a workflow that reads one, gets a row in the website repository's credential register in the same piece of work, which is what puts it on the admin portal's Credentials tab and gives it a renewal reminder ([HCW-HybridCloudWorks#1760](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1760)). The `@claude` sign-in token, `CLAUDE_CODE_OAUTH_TOKEN`, was set up without one and is registered there now. No code changes.

- **`@claude` mentions now run on Opus** (owner decision 2026-11-19). `.github/workflows/claude.yml` passes `--model claude-opus-5-5` to Claude Code through the action's `claude_args` input (the action has no `model` input of its own). Before this, runs used the Claude Code default model for the owner's plan. Opus gives stronger answers on hard tasks and uses the subscription's limits faster; removing the line goes back to the default.

- **The workflow runtime check is brought up to round five, the last planned round: a step whose `shell:` is written but empty now uses the job's or the workflow's default shell** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` (the test that fails a workflow step which runs Python or Node.js before its job has chosen the version) now matches round five of the check, taken unchanged from the canonical Python copy in HCW-NetworkEyes_App ([HCW-NetworkEyes_App#405](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/405)), which works the same way as the website's own check ([HCW-HybridCloudWorks#1726](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1726)); only this repository's lists are its own. In plain terms: A step can carry a `shell:` line with nothing useful in it: `shell:` alone, `~`, `null` (or `Null`, `NULL`), only a comment, `''` or `""`. GitHub's runner then uses the job's `defaults.run.shell`, else the workflow's, exactly as if the line were not there (actions/runner, `ScriptHandler.cs`). The check read such a step as using the runner's plain default shell instead, so a default such as `sudo python3 {0}` (which runs the step with the runner's own Python, through sudo) went unreported. It is now reported, and pipx is read under that default too. Also, a job whose own `defaults.run.shell` is null (`shell:`, `~`, `null` or only a comment, YAML's "no value") now uses the workflow's default, as the website's copy reads it; a quoted `''` or `""` still counts as the job's own empty shell. The owner decided on 2026-11-14 that round five is the last planned round. After it, this check changes only when (1) a real HCW workflow trips it or would get past it, or (2) a reviewer shows a way past it that a workflow could plausibly be written with. Any other edge case a reviewer raises is added to the known-limits list in the test file's header, not to a new round. No workflow here uses these forms, so nothing new is found; the test file grows from 1129 to 1134 cases.
- **`docs/whats-new-upstream.md` records that the App's Python 3.15.2 and round-four pull request merged** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). Its two 2026-11-14 entries said that pull request was not open yet; [HCW-CloudAssessor_App#106](https://github.com/saulpatinojr/HCW-CloudAssessor_App/pull/106) merged on 2026-11-14 with both changes, and [HCW-NetworkEyes_App#403](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/403), described there as open, merged the same day. Documentation only; nothing in the code, tests or workflows changes.
- **The workflow runtime check is brought up to round four: it reads `coproc` and a `shell:` as the runner passes it on, and holds Python to 3.15.2** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` (the test that fails a workflow step which runs Python or Node.js before its job has chosen the version) now matches round four of the check, taken unchanged from the canonical Python copy in HCW-NetworkEyes_App ([HCW-NetworkEyes_App#403](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/403)), which works the same way as the website's own check ([HCW-HybridCloudWorks#1725](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1725)); only this repository's lists are its own. Its `PYTHON_FLOOR` (the lowest Python a set-up step may ask for) moves from 3.15.0 to 3.15.2, the newest 3.15 release and the same minimum this repository's own Python asks for since the owner's decision of 2026-11-14: a set-up step that asks for 3.15.0 or 3.15.1, or a command named `python3.15.1`, is now below the floor, while a line-only `3.15` still means the newest release and passes. It also reads `coproc` (bash's way to start a command in the background, `coproc node x.js`; a name written first, `coproc NAME node x`, is itself the command unless a compound command such as `{ …; }` or `while` follows it), and reads a step's `shell:` the way the runner really passes it on: without a shell, so in `shell: sudo env PATH="$PATH:/usr/bin" bash -e {0}` env gets the literal text `$PATH:/usr/bin` and the step's `python3` is quietly the runner's own from `/usr/bin` (the plain `PATH="$PATH"` form is reported too, to be safe, though env then finds no `bash` and the step stops with exit code 127) ([ScriptHandlerHelpers.cs](https://raw.githubusercontent.com/actions/runner/main/src/Runner.Worker/Handlers/ScriptHandlerHelpers.cs), `ParseShellOptionString`; [ProcessUtils.Unix.cs](https://raw.githubusercontent.com/dotnet/runtime/main/src/libraries/System.Diagnostics.Process/src/System/Diagnostics/ProcessUtils.Unix.cs), `GetNextArgument`). A `shell:` that holds a GitHub expression (a `${{ … }}` value GitHub fills in before the step runs), which only a job's `defaults.run.shell` may do, is read as each value of the job's matrix when it is a `${{ matrix.X }}` and the matrix has no `include`; any other expression cannot be read, so the step is always reported for both Node.js and Python, whatever was set up before it, and a step that runs pipx under such a `shell:` is reported too. None of these forms is used in this repository's workflows, so the check reports exactly what it did before and its lists stay as they were. The test file grows from 1049 to 1129 cases. Test only.
- **Python 3.15.2 is now the minimum** (owner decision 2026-11-14). The owner decided that every Hybrid Cloud Works Python repository requires the latest stable release of Python 3.15, which is 3.15.2 (released 2026-10-25). `requires-python` in `pyproject.toml` moves from `>=3.15.1,<3.16` to `>=3.15.2,<3.16`, and `uv.lock` is re-locked with uv 0.13.8, the version CI uses: only the lock's own Python range changed, and no package version moved. The image already runs `python:3.15.2-slim-trixie` (`infrastructure/docker/versions.env`), so it does not change. The engine wheel pinned today (`v0.3.2`, `Requires-Python: <3.16,>=3.14.6`) still accepts every Python the project allows, and so will the App's next wheel (`>=3.15.2,<3.16`); `tests/security/test_engine_static_metadata.py` checks that, and its made-up cases now use the project's new range. `make setup` now runs `uv python pin --no-project 3.15`: `.python-version` still names the line only, `3.15` (the workflows read it), but uv refuses to pin that line against the new range because the line also covers 3.15.0 and 3.15.1, so `make setup` stopped with "The requested Python version `3.15` is incompatible". `--no-project` skips only that check; `uv sync` still picks an interpreter inside the range. The two quick-start commands in `README.md` (bash and PowerShell) change the same way.
- **`NOTICE` now states the license decision and how the engine arrives.** It said the license was undecided upstream and that this edition used MIT until the owner confirmed it, but the owner decided MIT on 2026-10-25 (R-003 in HCW-CloudAssessor_App's `REVIEW.md`), and both repositories are public. It also described the engine seed, which was deleted when the first release wheel was adopted. It now reads like the other add-ons' `NOTICE` files: the MIT decision, the engine's history (seeded here, written in HCW-CloudAssessor_App, installed as its release wheel pinned by URL and sha256, no engine source kept here) and its source link. The attribution paragraph and the theme-token note are unchanged in substance.
- **The workflow runtime check is brought up to round three** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` (the test that fails a workflow step which runs Python or Node.js before its job has chosen the version) now matches the third round of the check, taken unchanged from the canonical Python copy in HCW-NetworkEyes_App ([HCW-NetworkEyes_App#399](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/399)), which works the same way as the website's own check ([HCW-HybridCloudWorks#1722](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1722)); only this repository's lists are its own. In plain terms, it catches more of the ways a step can quietly use the runner's own Node.js or Python. A command written in quotes (`'node' x.js`), with a backslash in it, or run by `eval` or `builtin` now counts. A command run through `sudo` counts as using the runner's own version, because sudo looks programs up on its own fixed list of folders (`sudo env "PATH=$PATH" ...` hands it the job's own list instead). A step whose `shell:` is `python` or `node {0}`, set on the step or in `defaults.run.shell`, runs that runtime. `unset`, `export -n` and `declare +x` (which take a setting away from the programs a script starts) are read, and the last of them in a shell wins. For the Python that `pipx` (a tool that runs Python programs in their own folder) is given, a bare `python3`, a path under `/usr/local/bin`, a path that climbs out of setup-python's folder with `..`, and a pattern the shell would still expand (`python*`, `~/...`) no longer count, and `${{ env.X }}` is worked out one level at a time, as GitHub does. The test's small YAML reader (the code that reads the workflow files) reads values the way YAML does (escapes in double quotes, a comment after a value or a matrix entry, `3.10` read as `3.1`, as GitHub hands it to an action) and now stops with an error on a shape it cannot read (for example `strategy:` written on one line, a YAML anchor or alias, or a matrix item continued on the next line) instead of quietly skipping it. Its lists stay empty. Nothing new is found in this repository's workflows, and it has no composite action, so no workflow changes. The test grows from 699 to 901 cases. Copilot's review of this pull request and of its sister pull requests then found six more ways past the check, and a review of those fixes one more, all closed first in the two canonical copies (the website's JavaScript and HCW-NetworkEyes_App's Python) and copied here unchanged: a `sudo` inside a script that `sudo` already runs (there `$PATH` is already sudo's own list of folders, so `sudo bash -c 'sudo env PATH=$PATH node x'` still gets the runner's Node.js); a PATH replaced or removed for one command (`env PATH=/usr/bin python3 x`, `env -u PATH node x`, `command -p python3 x`, which fall back to the system's default folders); the runner's interpreter named by its folder or by an older version (`/usr/bin/python3`, `/usr/local/bin/node`, `python3.14`); one-line `case` clauses (`case "$k" in a) node x ;; esac`); a `${{ matrix.* }}` in the workflow-level `env:`, which GitHub does not fill in there; pipx under a step's `shell:` that clears or changes `PIPX_DEFAULT_PYTHON` (`shell: env -u PIPX_DEFAULT_PYTHON bash -e {0}`); and free-threaded Python names (`python3.14t`), which were not read as Python at all and now are, against the same floor. Copilot's second round on these pull requests found six more, closed first in both canonical copies the same way: a bare `python3t`, which is whatever free-threaded Python PATH finds; `env -i` (`--ignore-environment`, `env -`), which clears PATH so the runner's own runtime is found; the last `PATH=` given to env wins, so `env -i PATH=$PATH node x` keeps the set-up one; a step listed in `INDIRECT_RUNTIME` whose `shell:` runs through sudo or replaces PATH; pipx given a bare name other than `python3.15` itself (`--python python3.15t`); and a `defaults:` written as a one-line mapping, nested ones included (`defaults: {run: {shell: "python {0}"}}`), which the workflow reader now reads whole, stopping only on one YAML refuses (a plain value holding a brace, or braces and quotes that do not balance or do not match). None of these forms is used in this repository's workflows, so the check reports exactly what it did before, and the test file grows to 1049 cases.
- **CI, the security workflow, the engine-update workflow and the image build use uv 0.13.8** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). uv is the tool that installs this project's Python packages and keeps `uv.lock` (the file that records the exact versions installed). 0.13.8 is a patch release of uv (released 2026-11-12, [release notes](https://github.com/astral-sh/uv/blob/0.13.8/CHANGELOG.md)) with no change to the lock format. `UV_VERSION` in `ci.yml`, the `uv==` lines in `security.yml` and `core-update.yml` and the uv image in `infrastructure/docker/Dockerfile` (now `ghcr.io/astral-sh/uv:0.13.8@sha256:5cc1805e…ac85`, the digest the registry gives for that tag) all move together, as the check in `ci.yml` requires. The hash-checked install in the pull-request job of `core-update.yml` moves to the sha256 of uv 0.13.8's Linux x86_64 wheel on PyPI (`e18a57b8…8984`). `uv.lock` did not change, and the image's exported requirements are byte for byte the same under 0.13.7 and 0.13.8. The runbook's uv commands now name 0.13.8. `README.md` still asks for uv 0.13.7 or newer: that minimum is unchanged, because nothing here needs 0.13.8. The App (HCW-CloudAssessor_App) moves its own workflows, including the one that builds the engine wheel, to 0.13.8 in its own pull request; `docs/whats-new-upstream.md` says what that means here. Its "Last updated: 2026-11-04" line had fallen behind the entries added since; it now gives the date of the newest entry and, separately, when the "Current upstream state" table was last re-read.
- **The workflows read the uv version as a shell variable** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). In the four `uv` install steps of `ci.yml`, `python -m pip install "uv==${{ env.UV_VERSION }}"` becomes `python -m pip install "uv==${UV_VERSION}"`. `UV_VERSION` is set once in the workflow's own `env:` block, so the version installed is the same; the difference is that GitHub no longer pastes the value into the script text before the shell runs it (a `${{ }}` expression is filled in first, which zizmor, the workflow security checker, reports as a possible template injection at its strictest setting). The other steps of the same file already wrote it this way. No job name changes.
- **The workflow runtime check is refreshed to round two** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` (the test that fails a workflow step which runs Python or Node.js before its job has chosen the version) is brought up to the second round of the check, taken unchanged from the canonical Python copy in HCW-NetworkEyes_App ([HCW-NetworkEyes_App#395](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/395)), which works the same way as the website's own check ([HCW-HybridCloudWorks#1719](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1719)); only this repository's lists are its own. It now reads a script the way the shell runs it in more places: the script a shell is fed through a heredoc (`bash <<'EOF'`, a block of text handed to a command), the commands a heredoc's text runs with `$(...)`, and `$'...'` strings, while the rest of a heredoc's text and a `$` the shell passes on as text stay plain text. A step that runs `pipx` must hand pipx the Python a set-up step installed: the runner's own (`/usr/bin/python3`, or the Azure CLI's `/opt/az/bin/python3`) and a value the test cannot work out (`"$(command -v python3)"`) no longer count, `${{ steps.<id>.outputs.python-path }}` counts only from an earlier `actions/setup-python` step that is sure to have run, a shell variable set earlier in the script counts only in the same shell, and `sudo` passes the setting on only with `-E` or `--preserve-env`. Composite actions (`.github/actions/<name>/action.yml`, a list of steps that workflows reuse) are checked like a job of their own. A version file is read only when it is a `.python-version`, `.nvmrc` or `.node-version` file inside the checkout, `3.15.x` reads as the 3.15 line, YAML's folded `>` scripts and empty values are read as YAML reads them, and a workflow written in a shape the reader cannot follow (a step list on one line) now fails the test instead of being skipped. Its lists stay empty. Nothing new is found in this repository's workflows, and it has no composite action, so no workflow changes. It also carries the fourth review round's fixes (Copilot on [HCW-NetworkEyes_AddOn#109](https://github.com/saulpatinojr/HCW-NetworkEyes_AddOn/pull/109), [HCW-MigrateOrchestrator_AddOn#75](https://github.com/saulpatinojr/HCW-MigrateOrchestrator_AddOn/pull/75) and [HCW-MigrateOrchestrator_App#118](https://github.com/saulpatinojr/HCW-MigrateOrchestrator_App/pull/118)): a comment after a block value in `env:` or `with:` (a value written over several lines after `|`) ends the value instead of being read into it; a GitHub expression given to pipx chooses its Python only when it is setup-python's `python-path` output, `env.pythonLocation`, or an `env.X` or `matrix.X` whose value does, and `$pythonLocation` counts only after a set-up step; a runner path written with `.` or `..` (`/usr/bin/../bin/python3`) is still the runner's; and a set-up step under `(a || b) && c` now covers a later step under `a && c`. The test grows from 354 to 699 cases.
- **The workflow check reads every command the website's check reads** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` (the test that fails a workflow step which runs Python or Node.js before its job has chosen the version) is brought up to the finished copy in HCW-NetworkEyes_App ([HCW-NetworkEyes_App#394](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/394)), which works the same way as the website's own check. It now also counts `yarn` and `pnpm` (Node.js programs) and `pytest` and `pipx` (Python programs); a script handed to a shell on the runner (`bash -c '...'`); more words that run the next one (`nohup`, `stdbuf`, `timeout`, `command -p`, `env -S`); and it fails a step that runs `pipx` without telling it which Python to use (`--python`, or `PIPX_DEFAULT_PYTHON`), because pipx otherwise builds its tools on the runner's own Python even after a set-up step. A set-up step with its own `if:` is matched more strictly: only values that stay the same for the whole job are compared by their text (not `env.*`, which an earlier step can change). The test also gains the three lists the other copies have, each empty here and each needing a written reason for any entry: steps whose called script starts a runtime, `pipx` steps kept as they are on purpose, and set-up steps kept below the floor on purpose. No workflow needed a change: the check finds nothing new in this repository's workflows, and the scripts they call start no other runtime. The test grows from 121 to 354 cases.
- **Every workflow job that runs Python or Node.js on the runner now chooses the version itself** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). The GitHub-hosted runner (the machine GitHub lends each job) comes with its own Python 3.14 and Node.js 24, older than the program's floors of Python 3.15 and Node.js 26, and three places used them. Both jobs of `base-update.yml` (`plan` and `open-pr`) now install the Python that `.python-version` names with `actions/setup-python` before they run `scripts/follow_website_base.py`, and the `bump` job of `core-update.yml` installs Node.js 26 with `actions/setup-node` before its browser suite runs `npm`. None of the three keeps a cache (files saved from earlier runs), because each job holds a token or hands its result to the job that opens the pull request. The action pins are the ones `ci.yml` already uses. `tests/security/test_base_update_workflow.py` and `tests/security/test_core_update_app_token.py` check the new steps, the `adhoc-packages` ignore in `.github/zizmor.yml` follows the `npm install @playwright/test` line from line 179 to 185 of `core-update.yml`, and `VALIDATION.md` now lists a run on the chosen Python as not yet seen.
- **A test fails any workflow step that runs Node.js or Python before its job has chosen the version** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). `tests/security/test_workflow_runtime_setup.py` reads every file in `.github/workflows` and flags a step that calls `node`, `npm`, `npx`, `python`, `python3` or `pip` as a command before the job has used `actions/setup-node` or `actions/setup-python`, so the runner's own versions cannot come back unnoticed. It is a port of the website's check. Deliberate exceptions would be listed in the test, each with its reason; there are none here, and the test also fails when a listed exception no longer exists. A set-up step with its own `if:` now covers only later steps under the same condition (or one of its top-level `||` terms), a command in backticks counts like one in `$(...)`, an allow-list entry needs a reason, and every set-up step must ask for Python 3.15 or Node.js 26 or newer. A step's condition now counts GitHub's unwritten `success()`, so a set-up step with no `if:` no longer covers a later `always()`, `failure()` or `!cancelled()` step; a quoted `NAME="a b"` prefix, `uv` and `uvx` count; astral-sh/setup-uv counts as setting Python up only with a `python-version`; and an exact version must meet the full floor (Node.js 26.11.0). The `lint` job's setup-python step now runs after an earlier failure too (`if: ${{ !cancelled() }}`), like the lint-tools install that uses it. A path in front of the interpreter (`/usr/bin/python3`) now counts, as do `python3.15.2`, a wrapper's options (`sudo -u nobody`), a command after a `case` pattern, and a heredoc, a comment or a script quoted across lines for a container no longer do; `&&` and `||` of status functions are followed; and a version with trailing text (`26.11.0-rc.1`, `26.11.0.0`) is reported as unreadable.
- **CI, the security workflow, the engine-update workflow and the image build use uv 0.13.7** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). uv is the tool that installs this project's Python packages and keeps `uv.lock` (the file that records the exact versions installed). It moves from 0.11.32, which cannot download a stable Python 3.15, to 0.13.7, the version the rest of the estate uses. `UV_VERSION` in `ci.yml`, the `uv==` lines in `security.yml` and `core-update.yml` and the uv image in `infrastructure/docker/Dockerfile` (now `ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d39…b490`, the digest the registry gives for that tag) all move together, as the check in `ci.yml` requires. The hash-checked install in the pull-request job of `core-update.yml` moves to the sha256 of uv 0.13.7's Linux x86_64 wheel on PyPI (`2c9bdc4a…5e25`). The lock's packages are unchanged and the image's exported requirements are byte for byte the same under both versions. uv 0.13.7 needs the engine's static metadata (the next entry) to lock without asking GitHub.
- **uv no longer asks the engine's release address for its metadata** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). uv 0.13 and later, before re-resolving `uv.lock`, send a HEAD (a request for headers only) to the engine wheel's address on GitHub, and on 2026-11-13 GitHub's signed download link answered it with `401` from a cloud session, so `uv lock` and `uv lock --check` failed. `pyproject.toml` now gives uv the engine's dependency list itself, in a `[[tool.uv.dependency-metadata]]` entry copied from the wheel's own `METADATA` file, as the Cloud Crawler add-on already does; uv then never contacts the address (a cold-cache `uv lock` made 100 requests, all to PyPI). `uv.lock` gains the entry in its `[manifest]` block and nothing else changes in it; the image's exported requirements are byte for byte the same. The entry's version line carries the marker `CORE_METADATA`, and `scripts/adopt_core_wheel.py --bump` (which `core-update.yml` runs in both of its jobs) now moves it with the pin, both lines or neither. `tests/security/test_engine_static_metadata.py` holds the entry to the pin, the lock and the installed wheel. Dependabot's uv job, which runs a newer uv, is spared the same failure. The runbook explains it under "Keeping uv away from the engine's address", with the steps for a release that changes the engine's dependencies.
- **ruff 0.17.4, aimed at Python 3.15** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). ruff (the linter and formatter CI runs) moves from 0.17.3 to 0.17.4 in `pyproject.toml` and `uv.lock`, and `ruff.toml` now says `target-version = "py315"`, the Python this add-on runs on, as the Cloud Crawler add-on already does. ruff found nothing new to fix.

### Fixed

- **`CLAUDE.md` and the pull request template describe the engine as it is installed today.** Both still described the `packages/cloud-assessor-core` seed, which was deleted when the first release wheel was adopted ([pull request 69](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/69)): `CLAUDE.md` said the seed was "two releases behind" and waiting for adoption, told sessions to run `pytest --cov=packages`, and pointed at `catalog/scoring.json` and `--write-schema`, which refuses an installed wheel. Both now say the engine and its catalog arrive as the App's release wheel (pinned by URL and sha256), name `pytest -q --cov=src` as the check, and the template's catalog and engine sections become one section for a wheel bump.
- **CI measures coverage on `src/` only, without a check for the deleted engine seed.** The coverage step in `ci.yml` added `--cov=packages` when `packages/cloud-assessor-core/pyproject.toml` existed. That file went with the seed when the first release wheel was adopted ([pull request 69](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/69)), so the branch could never run again; the step now runs `pytest -q --cov=src` directly, with the same 85 percent gate. `make test` drops the same dead check. The `adhoc-packages` ignore in `.github/zizmor.yml` follows the Playwright install line, which moved from line 218 to 216 of `ci.yml`. The comment in `.github/dependabot.yml`, the README (its diagram, its test commands and a table row that linked the deleted `packages/cloud-assessor-core/README.md`), `AGENTS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `SECURITY.md`, the attribution line in `NOTICE` and `.github/CODEOWNERS` stop describing the seed as present. The first-adoption code in `core-update.yml` (which deletes the seed) is left as it is: it no longer runs, and removing it is a separate change.
- **The code for the one-time switch from the engine seed to the release wheel is removed** ([HCW-HybridCloudWorks#1707](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1707)). That switch (the "first adoption") happened once, in [pull request 69](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/69), and its code could never run again, because the pin no longer carries the `-seed` marker it waited for. `core-update.yml` loses the `-seed` branch in both of its jobs (the one that ran `git rm -r packages/cloud-assessor-core`), its tag checks accept only `v<major>.<minor>.<patch>`, and a `pyproject.toml` with no `CORE_REF` line now fails the run instead of being read as "the seed is still local". The bump now carries only the three files a wheel-to-wheel bump changes (`pyproject.toml`, `uv.lock`, `docs/rules/catalog.md`): the Dockerfile and `.dockerignore`, which only the first adoption edited, leave the artifact, the pull-request job's allowed list and the pull request's `add-paths`, and the job no longer accepts any deletion. `scripts/adopt_core_wheel.py` keeps only `--bump`. `scripts/check-catalog.py` loses `--write-schema`, which wrote only the seed's catalog and has refused the installed wheel since the switch. The tests that only ran while the seed existed are removed; `tests/security/test_edition_boundary.py` gains a check that the seed stays deleted, and two new tests cover the missing `CORE_REF` and a script call without `--bump`. A third test checks that both jobs refuse a pin that still ends in `-seed`: the job that reads the pin stops before it writes any output, and the job that opens the pull request refuses it with its own check, not only through the script. `VALIDATION.md` stops describing the workflow as waiting for its first adoption and records that the App opened the adoption ([pull request 69](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/69)) and the first wheel-to-wheel bump ([pull request 72](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/72)). The comments in the Dockerfile and `ruff.toml` that still described the seed are corrected, and the `adhoc-packages` ignore in `.github/zizmor.yml` follows the Playwright install line from line 193 to 177 of `core-update.yml`.
- **The entry for [pull request 85](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/85) moves here from `[0.1.3]`.** It was filed under the already-tagged 0.1.3 release by mistake; that change merged after the tag.

## [0.1.3] - 2026-11-09

This release exists to rebuild the published image so that it carries Debian's fixed zlib. Docker Scout (the scanner
behind the website's gate, which refuses a lab image with a known, fixable vulnerability) found two HIGH zlib
vulnerabilities, CVE-2026-76844 and CVE-2026-85091, in the published `img-ca-lab-addon:v0.1.2`
([website issue 1600](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1600)). Nothing in this repository
has to change to fix them: the image's last stage already applies Debian's security updates on every publish run, with
a per-run cache bust so an older upgrade result is never reused (the Security entry of `0.1.2` below). An image that is
already published does not change, though, so the fix reaches the lab host only through a new build, and a new build
is published only by a new tag. The image is published by the tag `v0.1.3`, which is the owner's call and is not made by
the pull request that prepares this version.

The lab application's own code did not change since `v0.1.2`: `src/` (apart from the version string), the pane
(`web/`), the API description (`docs/api/openapi.yaml`) and the samples are identical. What landed on `main` since
`v0.1.2` is listed under "Fixed" and "Changed" below: the base image moved to the website's current digest of
`python:3.15.2-slim-trixie` (`sha256:e97b88e416c3…`), CI lints the workflows and the Dockerfile, a wording fix in the
notes, and two dependency updates that are not listed separately (hatchling, the build backend, 1.32.4 to 1.33.0 in
[pull request 78](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/78), and two pinned GitHub Actions in
[pull request 79](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/79)). The engine pin stays
`cloud-assessor-core 0.3.2`.

The version moves from `0.1.2` to `0.1.3` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only), in
`__version__` (`src/cloud_assessment_lab/__init__.py`), in `repository.manifest.json` and in the two sample lines of
`docs/operations/runbook.md`, so `/api/health` and the `X-Addon-Version` header say `0.1.3`. `docs/api/openapi.yaml`
keeps `info.version: 0.1.0`, because that field is the version of the API document and the API has not changed.

### Fixed

- **The notes say where the HCW Main Admin App is installed today.** `VALIDATION.md` and the comments in `.github/workflows/core-update.yml` said the App "is being added" to HCW-CloudCrawler_App and HCW-CloudAssessor_App, or would be there "once the owner adds it"; it has been installed there since 2026-11-05. The proof run is tracked on [HCW-CloudCrawler_App#70](https://github.com/saulpatinojr/HCW-CloudCrawler_App/issues/70). Wording only.

### Changed

- **The base image follows the website's current digest** ([pull request 82](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/82)): `python:3.15.2-slim-trixie` moves to `sha256:e97b88e416c3…`, the digest the website's lab image moved to on 2026-11-07 ([HCW-HybridCloudWorks#1585](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1585)), a newer build of the same Debian 13 "trixie" image. Opened by `base-update.yml`, which changes the image reference in `infrastructure/docker/versions.env` and the two `FROM` lines of `infrastructure/docker/Dockerfile`; this changelog entry was added to its pull request by hand.
- **CI lints the workflows and the Dockerfile on every pull request** ([HCW-HybridCloudWorks#1575](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1575)). The required `lint` job now ends with actionlint 1.7.12, zizmor 1.31.1 (offline) and hadolint 2.14.0 (failing at warning), the same pinned releases and SHA-256 digests as the website's CI; CodeRabbit ran these until it was removed on 2026-11-06. `.github/actionlint.yaml` declares the `ubuntu-26.04` runner label, which actionlint 1.7.12 predates.
- **The lint step's downloads retry, and its Dockerfile list cannot hide a git failure** ([HCW-HybridCloudWorks#1575](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1575)), matching the website's job ([HCW-HybridCloudWorks#1580](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1580)). The two `curl` downloads take `--retry 3 --retry-all-errors`, so a temporary network error (a dropped connection, a brief outage) no longer fails the required job; every file is still checked against its SHA-256. The zizmor install keeps pip's own default of five retries (the website's `--retries 3` lowered it and is removed there too). hadolint's file list is written to a file before it is read, so a failing `git ls-files` stops the step instead of reading as "no Dockerfile tracked", and the pathspecs now match `Dockerfile`, `Dockerfile.*` and `*.Dockerfile` only, not any name that merely contains the word.

## [0.1.2] - 2026-11-05

This release exists so that the published image carries apt `3.0.4`. On 2026-11-05 the website's Docker Scout gate
(the check that refuses a lab image with a known, fixable vulnerability) stopped `img-ca-lab-addon` on apt
CVE-2026-109518, fixed in `3.0.4` ([website issue 1562](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1562)).
[Pull request 76](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/76) makes the image's last stage apply
Debian's security updates in a shape that cannot be skipped or stale (the Security entry below), and a fix in the
Dockerfile reaches the lab host only through a new published image, so a tag is needed. The image is published by the
tag `v0.1.2`, which is the owner's call and is not made by the pull request that prepares this version.

The lab application's own code did not change since `v0.1.1`: `src/`, the pane (`web/`), the API description
(`docs/api/openapi.yaml`) and the samples are identical (`git diff v0.1.1 main` over them is empty). What changed is what
the image is built from and runs: the engine is now the App's released wheel `cloud-assessor-core 0.3.2` (catalog
`1.1.0`, 25 criteria) instead of the `0.1.0` seed that used to live in this repository, the base image is the website's
`python:3.15.2-slim-trixie` (it was Python 3.14), two libraries moved (Starlette 1.9.0 to 1.10.0, msgpack 1.2.3 to
1.2.4), and the security updates above. The engine-update workflow (`core-update.yml`) was hardened in the same
period. The entries below, from "Security" to "Changed", are the detail; `VALIDATION.md` (run 2026-11-05) records what
was checked for this version.

The version moves from `0.1.1` to `0.1.2` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only,
re-locked with uv 0.11.32, the version CI uses), in `__version__` (`src/cloud_assessment_lab/__init__.py`), in
`repository.manifest.json` and in the two sample lines of `docs/operations/runbook.md`, so `/api/health` and the
`X-Addon-Version` header say `0.1.2`. `docs/api/openapi.yaml` keeps `info.version: 0.1.0`, because that field is the
version of the API document and the API has not changed.

### Security
- The image's runtime stage applies Debian's security updates in a shape that cannot be skipped or stale, so the
  published image clears apt CVE-2026-109518
  ([website issue 1562](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1562)). On 2026-11-05 the
  website's Docker Scout gate refused `img-ca-lab-addon` for `apt 3.0.3` / `libapt-pkg7.0 3.0.3`, fixed in `3.0.4`
  and published only in `trixie-security`; the newest `python:3.15-slim-trixie` digest still shipped `3.0.3`, so no
  base move could clear it. The stage already ran `apt-get upgrade`, but a cached layer could carry an old result
  into a new publish run, and a failed index fetch left apt as it was. Now, as in the NetworkEyes App's
  [pull request 349](https://github.com/saulpatinojr/HCW-NetworkEyes_App/pull/349): the update runs with
  `--error-on=any` (a missing index fails the build), every `apt-get` runs with `-o Acquire::Retries=0` (the
  advisory needs a download retry to slip an unverified package past the base's apt), and the layer names a per-run
  `PUBLISH_CACHE_BUST` build argument that `ci.yml` and both builds in `publish-images.yml` pass as the run id and
  attempt, so each publish run upgrades afresh and the image scanned is the image pushed. A local build on the
  current base went from `apt 3.0.3` to `3.0.4`. `tests/security/test_image_security_updates.py` pins every part
  and the build argument in both workflows.

### Fixed
- `core-update.yml`'s compatibility step could report a bump as `compatible` when its lint or catalog check had
  failed: the step ran `ruff && check-catalog && pytest` as one list under `set -e`, and bash does not exit on a
  failure inside such a list (only the last member counts), so an earlier failure fell through to the browser suite
  and the step reported success. Each check is now its own line, and `tests/security/test_core_update_app_token.py`
  runs the step with stubbed tools that fail one check at a time and requires the step to fail. The same defect was
  found and fixed first in the NetworkEyes add-on
  ([its pull request 75](https://github.com/saulpatinojr/HCW-NetworkEyes_AddOn/pull/75)), where its first real bump
  was opened as `compatible` with a refused catalog. Refs saulpatinojr/HCW-MigrateOrchestrator_AddOn#50.
- `core-update.yml`'s two `setup-python` steps read `.python-version` (`python-version-file`) instead of carrying a
  literal copy of it, so the interpreter is named in one place. A literal copy drifts: in the Cloud Crawler add-on,
  whose `pull-request` job also forbids uv's own Python downloads, `3.14` drifted against `3.14.6` and its scheduled
  run failed with `No interpreter found` (its run 41944145931). This repository's `pull-request` job does not forbid
  downloads, so the same drift would have been hidden by a download rather than failing; the file-read removes it
  either way. `tests/security/test_core_update_app_token.py` pins the file-read and keeps `BASE_PYTHON_VERSION` on
  the line `.python-version` names, inside `requires-python`.

### Security
- `core-update.yml` now runs from `main` only, and auto-merge no longer listens to the `bump` job's report. These are
  two High findings from a review of the same two-job workflow in the MigrateOrchestrator add-on
  ([its pull request 57](https://github.com/saulpatinojr/HCW-MigrateOrchestrator_AddOn/pull/57#discussion_r4430793870)),
  and they apply here as merged in pull request 67.
  - Main only. A person with write access could start the workflow by hand on another branch
    (a manual run of `core-update.yml` with `--ref` set to any branch other than `main`), and the `pull-request` job would
    then run that branch's
    `scripts/adopt_core_wheel.py` before minting the App token. Now the first step of each job stops the run with an
    error that names the branch unless it was started on `refs/heads/main`, the `pull-request` job's `if:` also
    requires `main`, and both checkouts take the exact commit the run was started for (`github.sha`).
    `create-pull-request` is told `base: main`, which it needs when the checkout is a commit. The `bump` job has no
    job-level `if:` on purpose, so a refused run shows as failed rather than skipped.
  - Auto-merge. The outcome file comes from the job that ran upstream code, so a compromised release could rewrite it
    to `success`. Auto-merge now needs the repository variable `CORE_AUTOMERGE` to be `true`, a run that is not a
    probe, and the `pull-request` job's own byte-for-byte check; it never reads the outcome. GitHub merges only after
    the "Protect main" ruleset's required checks (`lint`, `test`, `image`, `package`, `e2e`, `catalog-check`,
    `pip-audit`, `secret-scan`, `dependency-review`) pass on the bump pull request itself. The outcome still picks the
    label, the title, the body text and the not-compatible warning, so when `CORE_AUTOMERGE` is `true` a `needs-adaptation` bump also has
    auto-merge turned on and merges once its checks pass (normally after someone fixes it on its branch); select
    **Disable auto-merge** on the pull request to hold one.
  - `tests/security/test_core_update_app_token.py` checks both guards. `docs/whats-new-upstream.md`, `VALIDATION.md`, a
    dated note on the ADR-0028 copy and the workflow's own comments now say the same: only a bump whose required checks
    pass merges, and the outcome picks only the label, the title, the body text and the not-compatible warning. Not run
    on GitHub yet; see `VALIDATION.md`.

### Changed
- **Notes on the HCW Main Admin App now say it is also going on two App repositories.** On 2026-11-04 the owner
  chose to reuse the App for the lockfile workflow of `HCW-CloudCrawler_App` and `HCW-CloudAssessor_App`
  (HCW-CloudCrawler_App issue #70), so once it is installed there it covers six repositories, not four. The
  `core-update.yml` comment and `VALIDATION.md` (key rotation, where the App is installed and the accepted-risk note)
  now say so. Those two repositories use their own private key, so rotating this repository's key is unchanged.
  Comments and documentation only.
- The project's Python floor is `3.15.1` (`requires-python = ">=3.15.1,<3.16"`) and `.python-version` names the minor
  line only, `3.15` (the Makefile's `uv python pin` likewise), not an exact patch: `actions/setup-python` with `3.15`
  hands out whichever 3.15.x its image carries (3.15.1 on one run, 3.15.2 on the next), the pinned uv 0.11.32 cannot
  download the other patch, and an exact `.python-version` made `uv sync --frozen` fail in CI with `No interpreter found
  for Python 3.15.x` on every other run. The image still runs the website's `python:3.15.2-slim-trixie` digest.

- The engine update to `v0.2.1` is now set up to happen by itself. The engine (`cloud-assessor-core`) is written in
  `HCW-CloudAssessor_App` and released there as a wheel (a ready-to-install package file); this repository still ran
  the old local copy, the seed under `packages/cloud-assessor-core`. The dependency line in `pyproject.toml` now carries
  the marker `CORE_REF v0.1.0-seed`, and `core-update.yml` (every six hours, or by hand) treats a pin that ends in
  `-seed` as the first adoption: `scripts/adopt_core_wheel.py` rewrites the line to the `v0.2.1` wheel's URL and removes
  the workspace entries and the Dockerfile and `.dockerignore` lines for the seed, `git rm -r` deletes the seed, and
  `uv lock` downloads the wheel and records its sha256 in `uv.lock`. The App's GitHub App token then opens the pull
  request, so the required checks run on it, and with `CORE_AUTOMERGE=true` it is queued for auto-merge, which waits
  for those checks (since the Security entry above, for every bump, `compatible` or not).
  This is done by the workflow because the wheel's sha256 can only enter `uv.lock` through `uv lock`, which needs to
  download the release asset. Each bump now also regenerates `docs/rules/catalog.md`, so the drift check in `ci.yml`
  passes when a release changes the catalog. Refs saulpatinojr/HCW-MigrateOrchestrator_AddOn#50.
- Made ready for the wheel without changing behaviour today (the bump pull request cannot change workflows, so these
  had to come first): `scripts/check-catalog.py` reads the catalog the installed engine loads and prints `cost-evidence`
  checks; `tests/unit/test_api.py` compares the catalog version with the installed catalog; the edition-boundary tests
  scan the engine wherever it is installed and check its declared requirements; `pyproject.toml` allows a direct
  (URL) reference, which hatchling otherwise refuses; `security.yml` leaves the engine out of `pip-audit`, which cannot
  find it on PyPI (`--strict` would fail, checked locally), as the seed already was; `ci.yml` and the `Makefile`
  measure `packages/` only while the seed's tracked `pyproject.toml` exists. `tests/unit/test_adopt_core_wheel.py` runs
  the script and the workflow's own steps against copies of the real files. `repository.manifest.json` no longer lists
  seed files, and the `ruff.toml` ignore for the seed's tests is gone (it ignored a rule that is not selected).
- `core-update.yml` is split into two jobs after an independent review. `bump` runs this repository's scripts and the
  new engine's code with no secret and uploads the result as an artifact; `pull-request` runs no project code, accepts
  only the five bump paths and deletions under the seed, applies them, and only then mints the GitHub App token. Before,
  upstream code ran in the same job that later received the App's key, and a step can reach later steps of its job.
  The compatibility outcome now picks the label, the title, the body text and the not-compatible warning; auto-merge needs `CORE_AUTOMERGE` (and, since the
  Security entry above, no longer reads the outcome). Both tags must
  be `v<major>.<minor>.<patch>` before anything is written to the step outputs, and later bumps move the pin with an
  exact replacement (`scripts/adopt_core_wheel.py --bump`) instead of a `sed` script, which a crafted tag could have
  turned into a shell command through GNU sed's `e` flag. `scripts/check-catalog.py --write-schema` writes only the
  seed's catalog (the in-project `.venv` is inside the repository, so it had written into an installed release). The
  edition-boundary tests forbid the engine to import a network module, and the health test reads the catalog version
  from `criteria.json` directly instead of through the loader the route itself uses.
- The `pull-request` job of `core-update.yml` no longer trusts the artifact's contents (Copilot review of pull request
  67). Code in the `bump` job could have rewritten any of the five allowed files before they were collected. The job now
  regenerates the bump itself with main's `scripts/adopt_core_wheel.py` and `uv lock --no-build` (uv installed by
  version and sha256), and refuses the artifact unless `pyproject.toml`, `uv.lock`, the Dockerfile, `.dockerignore` and
  the deletions are byte-identical. `docs/rules/catalog.md` is the only file taken from the artifact, and only as plain
  Markdown; the bump pull request's `catalog-check` proves it matches the engine. Both jobs lock with `--no-build`.
- The `image` job in `ci.yml` checks that the built image runs the Python that `infrastructure/docker/versions.env`
  names as `BASE_PYTHON_VERSION`, so a base digest that is not that Python fails the pull request
  ([saulpatinojr/HCW-HybridCloudWorks#1386](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1386)).
- **The base image and the Python line moved from 3.14 to 3.15, following the website
  ([saulpatinojr/HCW-HybridCloudWorks#1386](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1386)).** The
  website's lab base moved to `python:3.15.2-slim-trixie` on 2026-10-31
  ([its pull request 1468](https://github.com/saulpatinojr/HCW-HybridCloudWorks/pull/1468)). `base-update.yml` refuses a
  move to another Python minor line on purpose (a person must decide, because the Dockerfile, `pyproject.toml` and the
  workflows name the line), so `base-follows-website` in `security.yml` had been red on `main` since then. This change
  is that decision: `infrastructure/docker/versions.env` (`BASE_IMAGE`, `BASE_DIGEST`, `BASE_PYTHON_VERSION`) and both
  `FROM` lines moved to the website's pin, every `python3.14` path in the Dockerfile and in `scripts/adopt_core_wheel.py`
  became `python3.15`, `requires-python` became `>=3.15.2,<3.16` (with `.python-version`, the `Makefile`, the README and
  `uv.lock` re-locked for CPython 3.15 with the uv version CI uses), and `ci.yml`, `security.yml` and `core-update.yml`
  set up Python 3.15 on the runner. No package version in `uv.lock` changed; only its wheels are now the CPython 3.15
  ones. The engine wheel (`cloud-assessor-core`, released by `HCW-CloudAssessor_App`) must itself allow Python 3.15
  before this builds, and the `v0.3.0` wheel does not (`Requires-Python: <3.15`), so this change also moves the engine
  pin from `v0.3.0` to `v0.3.2`, the metadata-only release that widens the ceiling to `<3.16` (the `v0.3.1` tag published nothing: the App's changelog guard stopped every tag workflow, so `0.3.2` carries the same change)
  ([App #81](https://github.com/saulpatinojr/HCW-CloudAssessor_App/pull/81); no engine code changed, catalog `1.1.0`
  stays). `docs/whats-new-upstream.md` (entry dated 2026-11-04) records the trial that proved the chain on 3.15.

## [0.1.1] - 2026-10-27

This release exists so that the image on Docker Hub states its licence. The image
`docker.io/hybridcloudworks/img-ca-lab-addon` now carries the label `org.opencontainers.image.licenses=MIT`. (A label is a
small note stored inside an image. Registries and scanners read this one to learn which licence the software is under,
and the ticket for this release notes that Docker's free open-source programme checks it.) The label has been in the
Dockerfile since [pull request 44](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/44), but a label reaches
Docker Hub only when a tag is pushed, and the newest tag so far, `v0.1.1-rc.1`, was built before the label was added
([ticket 47](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/issues/47)). `v0.1.1` is the first tag that includes
it.

The application's own code did not change since `v0.1.0`: `src/`, the pane (`web/`), the API description
(`docs/api/openapi.yaml`) and the samples are identical, and the engine seed (`packages/cloud-assessor-core`) differs only
in one dependency range in its `pyproject.toml`. What changed is what the image is built from (a newer base image and
four newer libraries) and the automation around it. Because the libraries are part of what runs, it is the test suite
(`VALIDATION.md`, run 2026-10-27) and the in-image checks that CI and the publish run make that show behaviour is the same.

The version moves from `0.1.0` to `0.1.1` in `pyproject.toml`, in `uv.lock` (the `cloud-assessment-lab` entry only), in
`__version__` (`src/cloud_assessment_lab/__init__.py`) and in `repository.manifest.json`, so `/api/health` and the
`X-Addon-Version` header say `0.1.1`. The engine seed keeps its own version, `0.1.0`, and `docs/api/openapi.yaml` keeps
`info.version: 0.1.0`, because that field is the version of the API document and the API has not changed. The image was
published on 2026-10-27 by the tag `v0.1.1` (digest `sha256:95082857e3b866743ffa5c827c7b897d085e945d80aa4b710f58926b03170456`;
[release](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/releases/tag/v0.1.1)).

In short, since `v0.1.0`:

- The image states its licence, as above ([pull request 44](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/44)).
- The image is built on Python 3.14.8 (it was 3.14.7) and four of its libraries are newer: FastAPI 0.143.0 to 0.162.0,
  Starlette 1.7.0 to 1.9.0, pydantic 2.14.0 to 2.14.1 and pydantic-core 2.50.0 to 2.50.1 (pull requests
  [17](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/17) and
  [43](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/43), and the Dependabot updates in `git log v0.1.0..main`).
- The Docker Hub repository is named `img-ca-lab-addon` (it was `hcw-addon-cloud-assessment`), and a crafted tag name can
  no longer inject a command into the last step of the publish workflow ([pull request 38](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/38)).
- The base image now follows the website's pin by itself: a daily workflow opens a pull request when the website moves,
  and a person still reviews and merges it ([pull request 49](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/49)).
- A manual run of the publish workflow (`publish-images.yml`) is now a true dry run: it builds, checks and scans the image
  but never pushes, because only a `v*` tag does. Before, a manual run on `main` went on to the Docker login
  ([pull request 60](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/60)).
- The engine-update workflow (`core-update.yml`) opens its pull request through the HCW Main Admin GitHub App, so this
  repository's required checks run on that pull request ([pull request 42](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/42)
  and [pull request 45](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/45)). It does nothing yet: the
  repository has not pinned an upstream engine release (`pyproject.toml` has no `CORE_REF` line).
- A weekly check compares this repository's integration guide with the website's catalogue row ([pull request 41](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/41)).
- Dependabot uses the `uv` ecosystem, so one dependency pull request updates `pyproject.toml` and `uv.lock` together
  ([pull request 17](https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/pull/17)).

The entries below are the detail.

### Added
- `.github/workflows/guide-drift.yml` switches on the website's check that this repository's integration guide still says what the website says (website issue saulpatinojr/HCW-HybridCloudWorks#1356). It calls a reusable workflow (a workflow that another repository can call, like a function) from the website repository, pinned to a full commit, and compares the catalogue row pasted into `docs/website-integration/integration-guide.md` with the website's row for `cloud-assessment`, field by field. It runs on pull requests that touch the guide or this workflow, every Monday at 06:35 UTC and on demand. It holds no secret and has `contents: read` only. To switch it off, delete the file. How to read a failure: https://github.com/saulpatinojr/HCW-HybridCloudWorks/blob/main/docs/runbooks/addon-guide-drift.md
- `.github/dependabot.yml` groups `pydantic` and `pydantic-core` so they arrive in one pull request. pydantic requires one exact `pydantic-core`, so a `pydantic-core` bump on its own cannot resolve; the same failure closed the App repository's Dependabot pull requests.
- The base image now follows the website's pin by itself, so nobody has to remember to move it. `.github/workflows/base-update.yml` runs once a day (and on demand), compares `infrastructure/docker/versions.env` with the website's `lab-image/versions.env` and, when they differ, opens one pull request that moves `versions.env` and every external `FROM` line together. A person still reviews and merges that pull request; nothing is merged automatically. How it works: the run reads the website's file at one recorded commit; `scripts/follow_website_base.py` (tests: `tests/unit/test_follow_website_base.py`) checks each value against a strict pattern, refuses a key that appears twice, and edits only those two files; before the pull request is opened, the run asks the registry whether the new digest is an index (one entry that lists every platform) with every platform the old digest had, and the pull request says whether that comparison could be made (it cannot when the registry no longer shows the old digest; then only `linux/amd64` is checked). While a pull request from the run is open and its branch already holds the website's pin, the daily run leaves it alone, so a fix a person pushed to it is not overwritten; when the website moves again the branch is rebuilt, and when the pin is no longer needed the run closes the pull request by deleting its branch. The script stops, and the run goes red with nothing opened, for a different image repository, a different Python minor line (3.14 to 3.15) or a Dockerfile it cannot move completely, because those need a person's decision; `docs/operations/runbook.md` says what to do for each. The pull request is opened by the HCW Main Admin GitHub App exactly as `core-update.yml` does it (repository variable `HCW_MAIN_ADMIN_CLIENT_ID`, repository secret `HCW_MAIN_ADMIN_PRIVATE_KEY`, no environment), so this repository's required checks run on it, and its commit is credited to the App's bot user. `tests/security/test_base_update_workflow.py` pins that credential handling down and runs the two decision scripts against stand-ins for `docker` and `gh`; these are checks made before the first real run, which is the live proof (runbook, "Keeping the base image on the website's pin", and `VALIDATION.md`). `tests/unit/test_base_image_pin.py` fails if `versions.env` and a `FROM` line ever disagree, in the regular `pytest` run as well as in the `lint` job of `ci.yml`. `versions.env` no longer names a Python version in its header comment, because an automatic move would leave that sentence out of date. Background: the website bumped its pin on 2026-10-21 and this repository's `base-follows-website` check then sat red on `main` until a person fixed it by hand ([saulpatinojr/HCW-HybridCloudWorks#1386](https://github.com/saulpatinojr/HCW-HybridCloudWorks/issues/1386)); that job stays as the second line of defence.
- `docs/whats-new-upstream.md`: a running note of what the App released and changed that reaches this edition (current upstream state, the two releases not yet adopted, the compatibility trial, the adoption steps, and open upstream decisions). `CLAUDE.md` and `docs/README.md` point to it.

### Changed
- The lab image repository on Docker Hub is renamed from `hybridcloudworks/hcw-addon-cloud-assessment` to `hybridcloudworks/img-ca-lab-addon` (owner naming convention `img-<short name>-<job>-<type>`, 2026-10-25), and its tag is now the full release tag (`v0.1.0`, not `0.1.0`). `publish-images.yml` (`IMAGE`, the tag, the image title label), the local `:dev` build tag, the README and the deployment and integration documents follow. The container name on the lab host (`hcw-addon-cloud-assessment`) is **not** changed: the website's host role owns it. Nothing is published by this change; the next `v*` tag pushes to the new name once the Docker OIDC connection allows it (`docs/deployment/lab-host.md`, step 4).
- Hardening: the last step of `publish-images.yml` printed the release version straight into a shell command (`echo "image_tag: ${{ steps.version.outputs.version }}"`). The version comes from the pushed tag's name, so a crafted tag name could inject a command. It now reaches the shell through the environment variable `IMAGE_TAG` and is printed as `"${IMAGE_TAG}"`. This was already present before the rename; only people with write access can push tags.
- `core-update.yml` opens its bump pull request with a short-lived GitHub App token (`actions/create-github-app-token`, pinned to v3.3.0; the HCW Main Admin App, installed on this repository: its client ID is the repository variable `HCW_MAIN_ADMIN_CLIENT_ID`, which is not a secret, and its private key is the repository secret `HCW_MAIN_ADMIN_PRIVATE_KEY`, which is never printed; the job no longer runs in an environment) instead of `GITHUB_TOKEN`. The token step names this repository (`repositories: ${{ github.repository }}`) and sets no `owner`, so even an empty value could only fall back to this repository, never to every repository the App is installed on. Why: a pull request opened with `GITHUB_TOKEN` starts no workflow, so the required checks of the `Protect main` ruleset would never run on it and it could not merge. The token is minted for this repository only, with Contents and Pull requests write, after the compatibility check and just before the pull request is opened; `GITHUB_TOKEN` is now `contents: read` only. Because the App's pull request starts this edition's own CI, the "do not trigger other workflows" comment is gone; the compatibility check in the run still decides the label (since the main-only entry under Security, it no longer decides whether auto-merge is requested). Turning on auto-merge no longer fails the run when the repository setting "Allow auto-merge" is off; it warns and leaves the pull request to merge by hand. A manual run with `probe=true` mints the token, makes a read-only call and lists the repositories the token covers (the run fails unless that is this repository only), and opens no pull request and asks for no auto-merge even when a newer release exists, to prove the credential while the workflow is still inert (no `CORE_REF` line yet). `tests/security/test_core_update_app_token.py` pins all of it (no `GITHUB_TOKEN` passed to `create-pull-request`, the token step first, the HCW Main Admin variable and secret, the token limited to this repository, exactly the two permissions, SHA pins, and none of the old credential names left). To rotate the key, generate a new private key on the settings page of the App (https://github.com/settings/apps), replace the repository secret `HCW_MAIN_ADMIN_PRIVATE_KEY` in every repository that holds the key (this one: https://github.com/saulpatinojr/HCW-CloudAssessor_AddOn/settings/secrets/actions; the App is installed on the four add-on repositories, so check the other three), then delete the old key on the settings page of the App. The settings page can hold several keys, so a separate key per repository lets you revoke one without touching the others.
- `docs/website-integration/integration-guide.md` follows the website after hybridcloudworks.com#1359 (issues #1353 and #1354, owner decisions of 2026-10-24): the row now holds `downloads` and `clipboard-write` (it held `navigate` and `downloads`), the frame address carries `?theme=dark|light` read once from the site's theme, the clipboard grant is write only, and the row copy is taken from website commit b0cf0055.
- `docs/website-integration/integration-guide.md` now follows the website's real catalogue row. The row pasted into it was
  written before the row shipped and had drifted: 5 of its 10 fields differed from the website's (summary, pane path,
  technology, status and capabilities, plus the `comingSince` and `comingReason` fields). The block is now a copy of the
  website's current row, with the website commit it came from, and says the website is the authority. The guide also
  says that the site frames `origin + panePath` with no `?theme=` parameter (the pane still honours one), and that the
  site grants `navigate` and `downloads` where this AddOn asked for `downloads` and `clipboard`; the owner confirms
  whether that is intended. Compared field by field with a script on 2026-10-24: 0 of 10 now differ.
- **Documents say who owns the engine.** `CLAUDE.md`, `AGENTS.md`, `README.md`, `CONTRIBUTING.md`, the pull request template and `.github/copilot-instructions.md` still said the engine is "seeded here and moves upstream" and "edited here until the App adopts it". The App adopted it (its "Engine adopted" entry) and has released it as `v0.2.0` and `v0.2.1`, so they now say the App owns it and the seed here is not edited until it is replaced by the release wheel. `ADR-0001` is left as written (a historical record). Documents only; no code, test or dependency changed.
- Dependency updates pass CI as Dependabot opens them. Its `pip` updater rewrote `pyproject.toml` and the committed
  `requirements.lock.txt` but never `uv.lock`, so every one of its pull requests failed the export check (#12 to #15).
  `.github/dependabot.yml` now uses the `uv` ecosystem, which moves `pyproject.toml` and `uv.lock` together. The
  committed export is gone: the image's build stage runs `uv export --frozen` from `uv.lock` with the uv CI uses, by
  digest, and still installs with `pip --require-hashes --no-deps`; uv never reaches the lab stage. CI checks
  `uv lock --check` and that the Dockerfile's uv is `UV_VERSION`; `pip-audit` audits the same export. The engine
  declares `pydantic>=2.14,<3` (the app keeps the exact pin), so the two cannot be bumped apart while the engine is
  the seed; the App's engine must carry the same range before its wheel is adopted (HCW-CloudAssessor_App#15).
  CI builds the image on every pull request, resolves the uv digest for `UV_VERSION` rather than trusting any
  digest, and a weekly job flags the base drifting from the website's pin.
- Base image `python:3.14.8-slim-trixie` by digest, the website's current pin (CONTRACT-DECISIONS item 20). There is
  no docker Dependabot entry: the base follows the website, and the uv image follows `UV_VERSION`.
- The base image digest follows the website's current pin again (`python:3.14.8-slim-trixie@sha256:fbecd461...`, same
  tag, newer build; `versions.env` and both `FROM` lines). The website rebuilt on it on 2026-10-21; `security.yml`'s
  `base-follows-website` job, which runs on `main` and weekly only, had been red on `main` since its first run after
  that (2026-10-23). An image built from the next tag uses the current base; a tag already published keeps the base
  it was built on.
- The lab image states its open-source licence in the form registries and scanners read.
  `infrastructure/docker/Dockerfile` sets `org.opencontainers.image.licenses="MIT"` on the final stage (the SPDX id
  of `LICENSE`, the MIT License). The `image` job in `ci.yml` fails when the built image lacks the label or `LICENSE`
  stops being MIT, and the pre-publish check in `publish-images.yml` fails when the image about to be pushed lacks it.
  The `labels:` input of `publish-images.yml` must not set this label: it would override the Dockerfile's. The image
  tags on Docker Hub on 2026-10-26 (`0.1.0`, `v0.1.0` and `v0.1.1-rc.1`) were built without the
  label and are not changed; the label reaches Docker Hub with the next tagged release, which is `v0.1.1`.
- Libraries in the image, by Dependabot pull requests (checked by comparing the committed `requirements.lock.txt` at
  `v0.1.0` with what `uv export --no-dev` prints now): four of the fourteen third-party packages the image installs
  moved, FastAPI 0.143.0 to 0.162.0, Starlette 1.7.0 to 1.9.0, pydantic 2.14.0 to 2.14.1 and pydantic-core 2.50.0 to
  2.50.1. The other ten did not move. Other locked packages that are not in the image (for example ruff 0.17.0 to 0.17.2,
  coverage and certifi) also moved. The engine seed's `pyproject.toml` now allows `pydantic>=2.14,<3` where it said
  `pydantic==2.14.0` (see the Dependabot entry below for why); the seed's version stays `0.1.0`.

## [0.1.0] - 2026-10-11

The first tagged release (tag `v0.1.0`, commit `6cd7ab6`, 2026-10-11). The entries below are the ones that file held at that
tag, word for word; everything added to this file after the tag is under 0.1.1.

### Changed
- Repository hygiene: `.github/dependabot.yml` groups GitHub Actions updates under `all-actions` and removes the unused `/tests/e2e` npm entry; `tests/unit/test_config.py` and `tests/unit/test_edition.py` use `as_posix()`, `os.pathsep`, and `SYSTEMROOT` forwarding for cross-platform Windows/Linux test parity.
- `core-update.yml`'s checkout no longer persists credentials: two Authorization headers made GitHub answer `400` to `create-pull-request`'s push (reproduced twice in the Migrate App's `rules-refresh`, fixed there in saulpatinojr/HCW-AzMigrateOrchestrator_App#24).
- README: a "where to try it" paragraph for new visitors; the relationship diagram and text say the App now holds the engine and the seed here is deleted at its first release.
- `core-update.yml` pins the upstream engine as the GitHub Release wheel asset by URL, so `uv lock` records its sha256 and the image's `pip install --require-hashes` keeps verifying it; the `git+https` form it described before cannot be hash-checked by pip and would have broken the image build on the first adoption. No PyPI step is needed (ADR-0001 amended).
- Code scanning: the e2e host page accepts only a loopback `?addon=` origin for the frame and the message filter, and the unit test asserts the exact `script-src` and `frame-src` source lists instead of a substring (closes the three CodeQL alerts raised on #5; test and harness code only, no runtime change).
- Cross-AddOn standardization (program Phase 5D): the concurrency-cap answer is `503 overloaded` (was `busy`), the code
  the Azure Migrate AddOn already uses; log event renamed to match.
- Numeric settings are bounded to 1,000,000,000 (`MAX_SETTING`), so an absurd value cannot push a TTL, window or
  bucket into arithmetic the clocks cannot represent; mirrors the Azure Migrate AddOn's safe-integer rule.

### Added
- Engine seed `packages/cloud-assessor-core` 0.1.0 (pydantic only): `Resource` model (`MODEL_VERSION = 1`), JSON-path-lite,
  `arg-json` / `arg-csv` ingestion (array or `az graph query` envelope with the paged warning; Resource Graph Explorer
  CSV with JSON cells; portal "All resources" CSV accepted with the "no properties column" warning; BOM strip, delimiter
  sniff, formula neutralisation, row caps), catalog loader with a generated JSON Schema (draft 2020-12) drift check and a
  `learnUrl` host allow-list, six evaluator kinds (`tag-present`, `property-equals` with `anyOf`, `property-exists`,
  `sku-in`, `count-threshold` resource/estate, `cross-resource` has-child/estate-has/has-sibling) with `when`
  applicability, `missingIs` and `anyPass`, severity- and pillar-weighted scorecards where unknown lowers coverage and
  never score, `report.md`, `report.json`, `findings.csv` (neutralised), `NOT-AN-AUDIT.md`, `bundle.zip` (STORE), and
  the log-path redaction guard.
- Catalog 1.0.0: 25 paraphrased, attributed criteria (`CA-FIN-001..007`, `CA-WAF-001..007`, `CA-ZT-001..011`) with
  `verify: true` and `retrievedOn: 2026-10-10` on every reference link; `scoring.json`.
- Lab application `src/cloud_assessment_lab` 0.1.0 (FastAPI 0.143.0, uvicorn 0.54.0, pydantic 2.14.0): `CA_*` settings,
  import-time edition guard (no cloud SDK importable, refusal under identity endpoints, a `sys.meta_path` finder that
  refuses `azure`, `msal`, `boto3`), in-memory store (UUID4, hashed owner tokens, TTL sweep, eviction), human
  verification with `action` echo and fail-closed posture (`CA_ALLOW_NO_TURNSTILE=1` for local use only), security
  headers with configurable `frame-ancestors`, exact-origin CORS, 5 MB streamed cap, 5,000 rows, per-client token bucket
  (`CA_TRUST_PROXY` for `X-Forwarded-For`), concurrency bound, content-free JSON logs, the flat `/api/health` envelope
  and the documented route set with the error envelope.
- Vanilla pane (`web/`) with the HCW theme tokens copied with provenance, `?theme=` selection, the `hcw-addon` message
  bridge (`loading | ready | working | unavailable`), upload preview, scorecards with coverage sentences, filterable
  findings, detail panel, "Unknown by design" panel, bundle download, "Copy report" fallback and immediate delete.
- Samples (40 fictional rows in three export shapes) with pinned expected results; unit, contract (OpenAPI two-way),
  security (edition boundary, no secrets, content-free logs), manifest and Playwright suites (standalone and framed).
- Docs (website integration, routes, API, lab host, appliance pointer, runbook, threat model, user guide, bundle,
  generated criteria catalog, ADR-0001..0003 and copies of upstream ADR-0008/0011/0028), hardened two-stage Dockerfile
  on the website's base-image digest, local compose, SHA-pinned `ci`, `security`, `publish-images` (Docker Hub by OIDC,
  Trivy before push, image-level boundary check) and inert `core-update` workflows, Dependabot, CODEOWNERS, PR template.
