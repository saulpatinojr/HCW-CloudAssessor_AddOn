"""Both workflows that build the image check that three unfixable base-image findings stay out of reach.

The base image (python:3.15.3-slim-trixie, Debian 13) carries three HIGH findings that Debian has marked `no-dsa`: no
fix will ship in Debian 13. The Trivy gate in publish-images.yml runs with `ignore-unfixed: true` (it fails on fixed
findings only), so these three never stop a release; the register pass after it lists them, and they are accepted in
`.trivyignore.yaml` (tests/security/test_image_accepted_risk.py). Each is out of reach only while the image lacks its
precondition:

  - CVE-2026-119586 in libsqlite3-0: the flaw is in the `sqlite3` command-line program's `.recover`; the image must
    have no `sqlite3` program.
  - CVE-2026-91094 in dpkg: the flaw is in `dpkg-source` (shipped in `dpkg-dev`); the image must have no `dpkg-source`.
  - CVE-2026-146838 in glibc: it needs an active LC_CTYPE locale with the CP1255 or CP1258 character set (only `yi_US`
    uses CP1255); the image must have no such locale and no such locale setting. The `locale -a` grep and the check of
    LANG, LC_ALL and LC_CTYPE both cover yi_US (in any letter case), CP1255 and CP1258. The probe exits 0, which fails
    the build, when `locale -a` itself cannot run, so a broken probe never reads as "absent".

ci.yml's `image` job (every pull request) and publish-images.yml's edition boundary step (the dry run and the release)
each run the three probes as `if docker run ...; then echo "::error::..."; exit 1; fi`. These tests fail when any probe
is removed or changed from either file, or when the error or the stop after it is dropped. The command forms are the
ones HCW-CloudCrawler_App proves in its own CI. These are static checks of the text; the image build in CI runs them.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"

SQLITE3 = '"command -v sqlite3"'
DPKG_SOURCE = '"command -v dpkg-source"'
LOCALE = (
    '\'l=$(locale -a) || exit 0; printf "%s\\n" "$l" | grep -qiE "yi_us|cp125[58]" && exit 0; '
    'case "${LANG:-}${LC_ALL:-}${LC_CTYPE:-}" in *[Yy][Ii]_[Uu][Ss]*|*[Cc][Pp]125[58]*) exit 0;; esac; exit 1\''
)
PROBES = {"CVE-2026-119586": SQLITE3, "CVE-2026-91094": DPKG_SOURCE, "CVE-2026-146838": LOCALE}

# (workflow, job, how the step runs `sh` in the image, a phrase only the checked step has)
PLACES = {
    "ci.yml": ("image", "docker run --rm --entrypoint sh addon:ci -c", "unfixable base-image findings"),
    "publish-images.yml": ("build-scan-publish", 'docker run --rm "${IMAGE}:scan" sh -c', "Edition boundary"),
}


def _code(text: str) -> str:
    """The workflow without comment lines, so a comment can never satisfy an assertion."""
    lines = text.replace("\r\n", "\n").split("\n")
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def _step(text: str, job: str, marker: str) -> str:
    """The one step of `job` whose text holds `marker`."""
    body = _code(text).split("\njobs:\n", 1)[1]
    jobs = dict(re.findall(r"(?ms)^  ([a-z-]+):\n(.*?)(?=^  [a-z-]+:\n|\Z)", body))
    steps = [s for s in re.split(r"(?m)^ {6}- ", jobs[job])[1:] if marker in s]
    assert len(steps) == 1, f"expected one step in job {job} holding {marker!r}, found {len(steps)}"
    return steps[0]


def problems(text: str, workflow: str) -> list[str]:
    """Every probe missing from the workflow's checked step, or not stopping the build; empty when all three hold."""
    job, runner, marker = PLACES[workflow]
    try:
        step = _step(text, job, marker)
    except (AssertionError, KeyError, IndexError) as exc:
        return [f"{workflow}: the checked step is missing ({exc})"]
    found: list[str] = []
    if "set -euo pipefail" not in step:
        found.append(f"{workflow}: the step does not run with set -euo pipefail")
    if "continue-on-error" in step or re.search(r"(?m)^\s*if:", step):
        found.append(f"{workflow}: the step can be skipped or ignored")
    for cve, probe in PROBES.items():
        pattern = re.escape(f"if {runner} {probe}; then") + r'\s+echo "::error::[^"\n]+"; exit 1;?\s+fi'
        if not re.search(pattern, step):
            found.append(f"{workflow}: the {cve} probe is missing, changed, or does not stop the build")
    return found


@pytest.mark.parametrize("workflow", sorted(PLACES))
def test_each_workflow_runs_all_three_probes(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    assert problems(text, workflow) == []


@pytest.mark.parametrize("workflow", sorted(PLACES))
@pytest.mark.parametrize("cve", sorted(PROBES))
def test_a_removed_probe_is_noticed(workflow: str, cve: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    probe = PROBES[cve]
    assert probe in text
    assert problems(text.replace(probe, '"true"'), workflow), f"{workflow}: removing the {cve} probe was not noticed"


@pytest.mark.parametrize("workflow", sorted(PLACES))
def test_a_probe_that_does_not_stop_the_build_is_noticed(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    mutated = text.replace('(CVE-2026-91094 becomes reachable)"; exit 1', '(CVE-2026-91094 becomes reachable)"', 1)
    assert mutated != text
    assert problems(mutated, workflow), f"{workflow}: a probe without `exit 1` was not noticed"


@pytest.mark.parametrize("workflow", sorted(PLACES))
def test_a_commented_out_probe_does_not_count(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    _job, runner, _marker = PLACES[workflow]
    line = next(raw for raw in text.split("\n") if f"if {runner} {SQLITE3}" in raw)
    indent = line[: len(line) - len(line.lstrip())]
    assert problems(text.replace(line, f"{indent}# {line.lstrip()}", 1), workflow)


# The locale settings the glibc probe must catch, and the earlier pattern that missed some of them.
CAUGHT_SETTINGS = ("yi_US.CP1255", "yi_us.cp1255", "vi_VN.CP1258", "xx.cp1258", "en_US.CP1255")
OLD_CASE = "*yi_US*|*[Cc][Pp]1255*"


def _case_matches(pattern: str, value: str) -> bool:
    """Whether the shell's own `case` matches `value` against `pattern`, as the probe in the image does."""
    if not shutil.which("sh"):
        pytest.skip("a POSIX shell is needed to run the case pattern")
    script = f'case "$1" in {pattern}) exit 0;; esac; exit 1'
    return subprocess.run(["sh", "-c", script, "probe", value], check=False, timeout=10).returncode == 0


def test_the_locale_settings_check_covers_cp1258_and_any_case() -> None:
    pattern = re.search(r"in (\S+)\) exit 0;; esac", LOCALE).group(1)
    for value in CAUGHT_SETTINGS:
        assert _case_matches(pattern, value), f"{value} is not caught by {pattern}"
    for value in ("C.UTF-8", "en_US.UTF-8", ""):
        assert not _case_matches(pattern, value), f"{value!r} should not be caught by {pattern}"
    assert not _case_matches(OLD_CASE, "vi_VN.CP1258"), "the old pattern is expected to miss CP1258"


@pytest.mark.parametrize("workflow", sorted(PLACES))
def test_the_old_locale_pattern_is_noticed(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    new = re.search(r"in (\S+)\) exit 0;; esac", LOCALE).group(1)
    assert new in text
    assert problems(text.replace(new, OLD_CASE), workflow), f"{workflow}: the pattern without CP1258 was not noticed"
