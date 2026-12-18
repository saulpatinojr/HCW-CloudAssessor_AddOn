"""The weekly reminder before an accepted-risk register entry expires (.github/workflows/register-expiry.yml).

`.trivyignore.yaml` gives every entry an `expired_at` date. On that date Trivy stops hiding the finding and
test_image_accepted_risk.py fails on every pull request, so the workflow looks 14 days ahead each Monday and opens one
issue (label `image-scan-register`) when an entry is due. These tests hold its triggers, its permissions, its pins and
the shape of its script, and run the script itself against the real register and made-up ones, with `gh` and `date`
replaced by stand-ins on PATH and the real yq. The script needs mikefarah's yq, which GitHub's Ubuntu runners ship;
the shell tests are skipped only where bash is missing or `yq --version` does not say mikefarah."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "register-expiry.yml"
REGISTER = ROOT / ".trivyignore.yaml"
STEP = "      - name: Open one issue when a register entry is due within 14 days"
TRIGGERS = 'on:\n  schedule:\n    - cron: "41 3 * * 1"\n  workflow_dispatch:\n'
JOB_PERMISSIONS = "    permissions:\n      contents: read\n      issues: write\n"
YQ_EXPRESSION = """'.vulnerabilities[] | "\\(.expired_at) \\(.id)"'"""
# The first draft's form: mikefarah's yq reads an unquoted 2027-01-23 as a timestamp and fails when a string is added
# to it ("unable to parse duration"), so every scheduled run would have gone red.
OLD_YQ_EXPRESSION = """'.vulnerabilities[] | .expired_at + " " + .id'"""


def _code(text: str) -> str:
    """The workflow without comment lines, so a comment can never satisfy an assertion."""
    return "\n".join(line for line in text.replace("\r\n", "\n").split("\n") if not line.lstrip().startswith("#"))


def run_script(text: str) -> str:
    """The step's `run: |` block, exactly as the runner gets it ("" when there is none)."""
    lines = text.replace("\r\n", "\n").split("\n")
    starts = [i for i, line in enumerate(lines) if line == STEP]
    if len(starts) != 1:
        return ""
    runs = [i for i in range(starts[0] + 1, len(lines)) if lines[i] == "        run: |"]
    if not runs:
        return ""
    block: list[str] = []
    for line in lines[runs[0] + 1 :]:
        if line.strip() and not line.startswith("          "):
            break
        block.append(line)
    return textwrap.dedent("\n".join(block)).strip("\n") + "\n"


def workflow_problems(text: str) -> list[str]:
    """Every way the workflow departs from its rules; empty when it holds."""
    code = _code(text)
    found: list[str] = []
    if TRIGGERS not in code or code.count("\non:") + code.startswith("on:") != 1:
        found.append("the triggers must be exactly the Monday 03:41 UTC schedule and workflow_dispatch")
    if re.search(
        r"(?m)^  (push|pull_request\w*|workflow_run|workflow_call|issues|issue_comment|repository_dispatch):", code
    ):
        found.append("the workflow must have no trigger besides the schedule and workflow_dispatch")
    if not re.search(r"(?m)^permissions: \{\}$", code):
        found.append("the workflow's own permissions must be empty (permissions: {})")
    if code.count(JOB_PERMISSIONS) != 1 or len(re.findall(r"(?m)^\s+permissions:", code)) != 1:
        found.append("the one job's permissions must be exactly contents: read and issues: write")
    job_permissions = code.split(JOB_PERMISSIONS, 1)[1] if JOB_PERMISSIONS in code else ""
    if re.match(r" {6}\w", job_permissions):
        found.append("the job asks for a permission besides contents: read and issues: write")
    for ref in re.findall(r"(?m)^\s*-?\s*uses:\s*(\S+)", code):
        if not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref):
            found.append(f"{ref} is not pinned to a full commit SHA")
    if not re.search(r"(?m)^    runs-on: ubuntu-26\.04$", code):
        found.append("the job must run on ubuntu-26.04, like the other workflows")
    if "persist-credentials: false" not in code:
        found.append("the checkout must not keep the token (persist-credentials: false)")
    script = run_script(text)
    if not script:
        found.append("the reminder step or its run: block is missing")
        return found
    if "${{" in script:
        found.append("no ${{ }} may sit inside run: (pass values through env:)")
    for needle in (
        "set -euo pipefail",
        "register=.trivyignore.yaml",
        "label=image-scan-register",
        '"\\(.expired_at) \\(.id)"',
        "date -u -d '+14 days' +%F",
        "gh issue create",
        "::error::",
    ):
        if needle not in script:
            found.append(f"the script lost {needle!r}")
    check = 'open="$(gh issue list --label "$label" --state open --json number --jq length)"'
    listing, stopping, creating = (
        script.find(check),
        script.find('if [ "$open" != "0" ]'),
        script.find("gh issue create"),
    )
    if not 0 <= listing < stopping < creating:
        found.append("the script must count the open issues with the label, and stop on one, before it creates one")
    for name, value in (("GH_TOKEN", "${{ github.token }}"), ("GH_REPO", "${{ github.repository }}")):
        if f"{name}: {value}" not in code:
            found.append(f"the step's env lost {name}")
    return found


def test_the_workflow_holds() -> None:
    assert workflow_problems(WORKFLOW.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('    - cron: "41 3 * * 1"\n', '    - cron: "41 3 * * *"\n'),
        ("  workflow_dispatch:\n", "  workflow_dispatch:\n  push:\n"),
        ("permissions: {}\n", "permissions: { contents: write }\n"),
        ("      issues: write\n", "      issues: write\n      pull-requests: write\n"),
        ("      contents: read\n      issues: write\n", "      contents: write\n      issues: write\n"),
        ("@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1", "@v7 # v7.0.1"),
        ("          persist-credentials: false\n", "          persist-credentials: true\n"),
        ("register=.trivyignore.yaml", 'register="${{ github.workspace }}/.trivyignore.yaml"'),
        ("register=.trivyignore.yaml", "register=.trivyignore"),
        ("'+14 days'", "'+3 days'"),
        ("label=image-scan-register", "label=security"),
        ('open="$(gh issue list --label "$label" --state open --json number --jq length)"', 'open="0"'),
        ("set -euo pipefail\n", "set -uo pipefail\n"),
        ('if [ "$open" != "0" ]; then', "if false; then"),
        ("--state open --json number --jq length", "--state all --json number --jq length"),
        ("GH_REPO: ${{ github.repository }}", "GH_REPO: saulpatinojr/elsewhere"),
        ("runs-on: ubuntu-26.04", "runs-on: ubuntu-24.04"),
    ],
)
def test_a_weakened_workflow_is_noticed(old: str, new: str) -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert old in text
    assert workflow_problems(text.replace(old, new, 1)), f"replacing {old!r} with {new!r} was not noticed"


# --- the script itself, run with stand-ins for gh and date ------------------------------------------------------------

FAKE_GH = """#!/bin/sh
printf '%s\\n' "$*" >> "$GH_LOG"
case "$1 $2" in
  "issue list")
    case "$*" in *"--jq length"*) echo "${FAKE_OPEN:-0}" ;; *) [ "${FAKE_OPEN:-0}" = 0 ] || echo 7 ;; esac ;;
  "issue create")
    for a in "$@"; do
      [ -n "${next:-}" ] && cp "$a" "$GH_BODY" && next=
      [ "$a" = --body-file ] && next=1
    done
    echo "https://github.com/example/example/issues/8" ;;
esac
exit 0
"""
# Answers the script's one date question as if today were 2027-01-01, so "+14 days" is 2027-01-15.
FAKE_DATE = """#!/bin/sh
[ "$*" = "-u -d +14 days +%F" ] && { echo 2027-01-15; exit 0; }
echo "unexpected date call: $*" >&2
exit 2
"""


def _yq() -> str:
    found = shutil.which("yq")
    if not (found and shutil.which("bash")):
        pytest.skip("bash and mikefarah's yq v4 are needed to run the script (both are on GitHub's Ubuntu runners)")
    version = subprocess.run([found, "--version"], capture_output=True, text=True, check=False).stdout
    if "mikefarah" not in version:
        pytest.skip(f"the yq on PATH is not mikefarah's: {version.strip()!r}")
    return found


def run(
    tmp_path: Path, register: str | None, open_issues: int = 0, script: str | None = None
) -> tuple[int, str, list[str], str]:
    """Run the step's script in a made-up checkout: its exit code, its output, the gh calls and the issue body."""
    yq = _yq()
    work, bin_dir = tmp_path / "work", tmp_path / "bin"
    work.mkdir()
    bin_dir.mkdir()
    for name, body in (("gh", FAKE_GH), ("date", FAKE_DATE)):
        (bin_dir / name).write_text(body, encoding="utf-8")
        (bin_dir / name).chmod(0o755)
    (bin_dir / "yq").symlink_to(yq)
    if register is not None:
        (work / ".trivyignore.yaml").write_text(register, encoding="utf-8")
    log, body = tmp_path / "gh.log", tmp_path / "body.md"
    env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "GH_LOG": str(log),
        "GH_BODY": str(body),
        "GH_REPO": "example/example",
        "GH_TOKEN": "not-a-token",
        "FAKE_OPEN": str(open_issues),
    }
    script = script or run_script(WORKFLOW.read_text(encoding="utf-8"))
    done = subprocess.run(
        ["bash", "-c", script], cwd=work, env=env, capture_output=True, text=True, timeout=60, check=False
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return done.returncode, done.stdout + done.stderr, calls, body.read_text(encoding="utf-8") if body.exists() else ""


def _register(*entries: tuple[str, str]) -> str:
    lines = ["vulnerabilities:"]
    for vuln_id, when in entries:
        lines += [f"  - id: {vuln_id}", "    statement: >-", "      A made-up reason.", "    owner: someone"]
        lines.append(f"    expired_at: {when}")
    return "\n".join(lines) + "\n"


def _creates(calls: list[str]) -> list[str]:
    return [call for call in calls if call.startswith("issue create")]


def test_the_real_register_runs_and_opens_at_most_one_issue(tmp_path: Path) -> None:
    code, output, calls, _body = run(tmp_path, REGISTER.read_text(encoding="utf-8"))
    assert code == 0, output
    assert len(_creates(calls)) <= 1


def test_nothing_due_opens_nothing(tmp_path: Path) -> None:
    code, output, calls, _body = run(
        tmp_path, _register(("CVE-2026-0001", "2027-01-16"), ("CVE-2026-0002", "2027-06-01"))
    )
    assert code == 0, output
    assert calls == []
    assert "The earliest review date is 2027-01-16." in output


def test_one_entry_due_opens_exactly_one_issue(tmp_path: Path) -> None:
    register = _register(
        ("CVE-2026-0001", "2027-06-01"), ("CVE-2026-0002", "2027-01-15"), ("CVE-2026-0003", "2027-03-01")
    )
    code, output, calls, body = run(tmp_path, register)
    assert code == 0, output
    creates = _creates(calls)
    assert len(creates) == 1
    assert "--title Image scan register: entries due for review by 2027-01-15 --label image-scan-register" in creates[0]
    assert any(call.startswith("label create image-scan-register") for call in calls)
    assert "`CVE-2026-0002`, review date 2027-01-15" in body
    assert "CVE-2026-0001" not in body and "CVE-2026-0003" not in body
    assert "https://github.com/example/example/blob/main/.trivyignore.yaml" in body
    assert (
        "Close this issue in the pull request that removes the entries or moves their dates; while it stays open, "
        "the next reminder is not opened." in body
    )
    assert body.rstrip().endswith("---\n_Opened by the weekly register-expiry workflow._")


def test_an_entry_already_past_its_date_is_due(tmp_path: Path) -> None:
    code, output, calls, body = run(
        tmp_path, _register(("CVE-2026-0001", "2026-11-30"), ("CVE-2026-0002", "2027-01-10"))
    )
    assert code == 0, output
    assert len(_creates(calls)) == 1
    assert "by 2026-11-30" in _creates(calls)[0]
    assert "`CVE-2026-0001`, review date 2026-11-30" in body and "`CVE-2026-0002`, review date 2027-01-10" in body


def test_quoted_dates_are_read_too(tmp_path: Path) -> None:
    code, output, calls, _body = run(tmp_path, _register(("CVE-2026-0001", '"2027-01-02"')))
    assert code == 0, output
    assert len(_creates(calls)) == 1


def test_an_open_issue_means_no_second_one(tmp_path: Path) -> None:
    code, output, calls, _body = run(tmp_path, _register(("CVE-2026-0001", "2027-01-02")), open_issues=1)
    assert code == 0, output
    assert _creates(calls) == []
    assert any(call.startswith("issue list --label image-scan-register --state open") for call in calls)


@pytest.mark.parametrize(
    "register",
    [
        None,
        "",
        "vulnerabilities: []\n",
        "something: else\n",
        "vulnerabilities:\n  - id: CVE-2026-0001\n    owner: someone\n",
        "vulnerabilities:\n  - expired_at: 2027-01-02\n",
        "vulnerabilities:\n  - id: null\n    expired_at: 2027-01-02\n",
        "vulnerabilities:\n  - id: CVE-2026-0001\n    expired_at: null\n",
        "vulnerabilities:\n  - id: CVE-2026-0001\n    expired_at: next year\n",
        ": [\n",
        "# nothing here\n",
        _register(("not-an-advisory", "2027-01-02")),
        _register(('"CVE-2026-0001 and more"', "2027-01-02")),
        _register(('"[link](https://example.com)"', "2027-01-02")),
    ],
)
def test_a_register_that_cannot_be_checked_fails_the_run(tmp_path: Path, register: str | None) -> None:
    code, output, calls, _body = run(tmp_path, register)
    assert code != 0, output
    assert "::error::" in output
    assert _creates(calls) == []


def test_a_ghsa_id_is_read(tmp_path: Path) -> None:
    code, output, calls, body = run(tmp_path, _register(("GHSA-abcd-1234-wxyz", "2027-01-02")))
    assert code == 0, output
    assert len(_creates(calls)) == 1 and "`GHSA-abcd-1234-wxyz`, review date 2027-01-02" in body


def test_the_old_expression_fails_with_the_real_yq(tmp_path: Path) -> None:
    """Proves these tests run the real yq: the `+` form of the first draft fails on the real register."""
    script = run_script(WORKFLOW.read_text(encoding="utf-8"))
    assert f"yq -r {YQ_EXPRESSION}" in script
    code, output, calls, _body = run(
        tmp_path, REGISTER.read_text(encoding="utf-8"), script=script.replace(YQ_EXPRESSION, OLD_YQ_EXPRESSION, 1)
    )
    assert code != 0 and "yq could not read" in output, output
    assert _creates(calls) == []
