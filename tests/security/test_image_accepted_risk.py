"""The lab image's accepted-risk register and the two Trivy passes in publish-images.yml, pinned as tests.

The image scan in publish-images.yml runs Trivy twice on the image it is about to publish:

  - the gate: HIGH and CRITICAL findings that have a fix available fail the run (`ignore-unfixed: true`,
    `exit-code: "1"`). It must never read the register, so an accepted-risk entry can never hide a finding that a
    base-image or package update would remove.
  - the register pass, after the gate: HIGH and CRITICAL findings with no fix that `.trivyignore.yaml` does not accept
    are listed as warnings and in the run summary. It does not fail the run (`exit-code: "0"`, `continue-on-error`);
    a broken pass shows a warning from the summary step, which runs `if: always()` and reads the report with jq only.

`.trivyignore.yaml` must give every entry an id, a reason a stranger can check, an owner and an expiry date at most 180
days ahead, and must not hold an entry past its expiry: a stale decision turns this test red on every pull request
until someone re-reads the entry. The gate also pins the Trivy release the action installs, at 0.72.0 or later
(GHSA-69fq-xp46-6x23), and the register pass runs that same binary. The format follows the register
HCW-CloudCrawler_App keeps for its own image. These are static checks of the files, plus the summary step's own shell
run against made-up reports; how Trivy and GitHub behave is recorded in VALIDATION.md."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import textwrap
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / ".trivyignore.yaml"
WORKFLOW = ROOT / ".github" / "workflows" / "publish-images.yml"
JOB = "build-scan-publish"
MAX_DAYS_AHEAD = 180
MIN_STATEMENT_WORDS = 12
REQUIRED = ("id", "statement", "owner", "expired_at")
OPTIONAL = ("paths", "purls")
OWNER_NAME = "saulpatinojr"
VULN_ID = re.compile(r"^(CVE-\d{4}-\d{4,}|GHSA(-[23456789cfghjmpqrvwx]{4}){3}|DSA-\d+-\d+|DLA-\d+-\d+)$")
TRIVY_ACTION = re.compile(r"(?m)^\s*uses:\s*aquasecurity/trivy-action@([0-9a-f]{40})\s+# v\S+\s*$")
# The gate pins the Trivy release the action installs (the action's `version` input; v0.36.0 of the action would install
# Trivy v0.70.0). 0.72.0 is the first release with the fix for the plugin path-traversal flaw GHSA-69fq-xp46-6x23.
TRIVY_FLOOR = (0, 72, 0)
VERSION_INPUT = re.compile(r"(?<![\w-])version:\s*([^,}\s]+)")
EXACT_RELEASE = re.compile(r"""["']?v(\d+)\.(\d+)\.(\d+)["']?""")


def parse_register(text: str) -> list[dict[str, str]]:
    """Read the register: a `vulnerabilities:` list of flat entries; scalars are plain, quoted or `>-` folded blocks.

    The format is deliberately narrow (the tests use no YAML library). A line that does not fit is an error, so the file
    cannot drift into a shape this test does not understand."""
    entries: list[dict[str, str]] = []
    key = ""
    block = False
    seen_root = False
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line == "vulnerabilities: []":
            return []
        if line == "vulnerabilities:":
            seen_root = True
            continue
        if not seen_root:
            raise ValueError(f"line {number}: expected 'vulnerabilities:' first: {line!r}")
        start = re.fullmatch(r"  - (\w+): ?(.*)", line)
        field = re.fullmatch(r"    (\w+): ?(.*)", line)
        match = start or field
        if match:
            if start:
                entries.append({})
            if not entries:
                raise ValueError(f"line {number}: a field before the first '- ' entry")
            key, value = match.group(1), match.group(2).strip()
            if key in entries[-1]:
                raise ValueError(f"line {number}: {key} appears twice in one entry")
            block = value in (">-", ">", "|", "|-")
            entries[-1][key] = "" if block else value.strip("\"'")
        elif block and line.startswith("      "):
            entries[-1][key] = f"{entries[-1][key]} {line.strip()}".strip()
        else:
            raise ValueError(f"line {number}: not an entry, a field or a folded line: {line!r}")
    if not seen_root:
        raise ValueError("no 'vulnerabilities:' list")
    return entries


def problems(entries: list[dict[str, str]], today: date) -> list[str]:
    """Every way an accepted-risk entry is not acceptable; an empty list means the register is sound."""
    found: list[str] = []
    ids: list[str] = []
    for position, entry in enumerate(entries, start=1):
        label = entry.get("id") or f"entry {position}"
        for name in REQUIRED:
            if not entry.get(name, "").strip():
                found.append(f"{label}: no {name}")
        for name in entry:
            if name not in REQUIRED + OPTIONAL:
                found.append(f"{label}: unknown field {name}")
        if entry.get("id"):
            ids.append(entry["id"])
            if not VULN_ID.fullmatch(entry["id"]):
                found.append(f"{label}: id is not a CVE, GHSA, DSA or DLA identifier")
        if entry.get("statement") and len(entry["statement"].split()) < MIN_STATEMENT_WORDS:
            found.append(f"{label}: the reason is too short to be checked by a stranger")
        if entry.get("owner") and entry["owner"] != OWNER_NAME:
            found.append(f"{label}: owner is not {OWNER_NAME}, who answers for this repository's decisions")
        raw = entry.get("expired_at", "").strip()
        if raw:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
                found.append(f"{label}: expired_at {raw!r} is not a YYYY-MM-DD date")
            else:
                try:
                    expiry = date.fromisoformat(raw)
                except ValueError:
                    found.append(f"{label}: expired_at {raw!r} is not a YYYY-MM-DD date")
                else:
                    if expiry <= today:
                        found.append(f"{label}: expired on {expiry}; re-read the entry and renew or remove it")
                    elif expiry > today + timedelta(days=MAX_DAYS_AHEAD):
                        found.append(f"{label}: expires {expiry}, more than {MAX_DAYS_AHEAD} days ahead")
    found.extend(f"{name}: listed more than once" for name in sorted({i for i in ids if ids.count(i) > 1}))
    return found


GOOD = {
    "id": "CVE-2026-0001",
    "statement": "the flawed tool is installed but nothing in the lab image runs it and the container has no shell",
    "owner": OWNER_NAME,
    "expired_at": "2027-01-23",
}
TODAY = date(2026, 12, 18)


def test_the_register_is_sound_today() -> None:
    entries = parse_register(REGISTER.read_text(encoding="utf-8"))
    assert entries, "the register lists no entries; write `vulnerabilities: []` only when the scan finds nothing"
    assert problems(entries, date.today()) == []


def test_a_sound_entry_passes() -> None:
    assert problems([dict(GOOD)], TODAY) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"statement": ""}, "no statement"),
        ({"statement": "not reachable in this image"}, "reason is too short"),
        ({"owner": ""}, "no owner"),
        ({"owner": "someone-else"}, f"owner is not {OWNER_NAME}"),
        ({"expired_at": ""}, "no expired_at"),
        ({"expired_at": "next quarter"}, "not a YYYY-MM-DD date"),
        ({"expired_at": "2027-1-23"}, "not a YYYY-MM-DD date"),
        ({"expired_at": "2027-02-30"}, "not a YYYY-MM-DD date"),
        ({"expired_at": "2026-12-18"}, "expired on 2026-12-18"),
        ({"expired_at": "2026-01-01"}, "expired on 2026-01-01"),
        ({"expired_at": "2027-06-17"}, "more than 180 days ahead"),
        ({"id": "fake finding"}, "not a CVE, GHSA, DSA or DLA identifier"),
        ({"id": ""}, "no id"),
        ({"reason": "an extra field"}, "unknown field reason"),
    ],
)
def test_each_way_an_entry_can_be_wrong_is_reported(change: dict[str, str], expected: str) -> None:
    entry = {**GOOD, **change}
    assert any(expected in line for line in problems([entry], TODAY)), problems([entry], TODAY)


def test_the_last_allowed_day_is_accepted() -> None:
    assert problems([{**GOOD, "expired_at": str(TODAY + timedelta(days=MAX_DAYS_AHEAD))}], TODAY) == []


def test_an_entry_missing_a_field_altogether_is_reported() -> None:
    for name in REQUIRED:
        entry = {k: v for k, v in GOOD.items() if k != name}
        assert any(f"no {name}" in line for line in problems([entry], TODAY)), name


def test_a_duplicate_id_is_reported() -> None:
    assert "CVE-2026-0001: listed more than once" in problems([dict(GOOD), dict(GOOD)], TODAY)


def test_the_parser_reads_quoted_plain_and_folded_values() -> None:
    text = (
        "# comment\nvulnerabilities:\n  - id: CVE-2026-0001\n    statement: >-\n      first part\n      second part\n"
        '    owner: "someone"\n    expired_at: 2027-01-23\n'
    )
    assert parse_register(text) == [
        {"id": "CVE-2026-0001", "statement": "first part second part", "owner": "someone", "expired_at": "2027-01-23"}
    ]


@pytest.mark.parametrize(
    "text",
    [
        "- id: CVE-2026-0001\n",
        "vulnerabilities:\n    id: CVE-2026-0001\n",
        "vulnerabilities:\n  - id: CVE-2026-0001\n    id: CVE-2026-0002\n",
        "vulnerabilities:\n  - id: CVE-2026-0001\n  stray: line\n",
        "misconfigurations:\n  - id: AVD-1\n",
    ],
)
def test_a_register_the_parser_cannot_read_is_an_error_not_a_pass(text: str) -> None:
    with pytest.raises(ValueError):
        parse_register(text)


def test_no_plain_trivyignore_beside_it() -> None:
    """Trivy reads `.trivyignore` from the working directory by default, so the gate would honour one; there is none."""
    assert not (ROOT / ".trivyignore").exists()


STRAY_TRIVY_CONFIG = ("trivy.yaml", "trivy.yml")


def stray_trivy_config(root: Path) -> list[str]:
    """Trivy reads `trivy.yaml` from the working directory by default, so one at the root would change the gate too."""
    return [name for name in STRAY_TRIVY_CONFIG if (root / name).exists()]


def test_no_trivy_config_file_at_the_root() -> None:
    assert stray_trivy_config(ROOT) == []


@pytest.mark.parametrize("name", STRAY_TRIVY_CONFIG)
def test_a_trivy_config_file_at_the_root_is_noticed(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("severity: [CRITICAL]\n", encoding="utf-8")
    assert stray_trivy_config(tmp_path) == [name]


# --- the workflow -------------------------------------------------------------------------------------------------


def _parts(text: str) -> tuple[str, str, list[str]]:
    """The workflow's header (before `jobs:`), the publish job's header (before `steps:`) and its steps, comment lines
    removed so a comment can never satisfy an assertion."""
    code = "\n".join(line for line in text.replace("\r\n", "\n").split("\n") if not line.lstrip().startswith("#"))
    header, body = code.split("\njobs:\n", 1)
    jobs = dict(re.findall(r"(?ms)^  ([a-z-]+):\n(.*?)(?=^  [a-z-]+:\n|\Z)", body))
    job_header, steps = jobs[JOB].split("\n    steps:\n", 1)
    return header, job_header, re.split(r"(?m)^ {6}- ", "\n" + steps)[1:]


def _steps(text: str) -> list[str]:
    return _parts(text)[2]


def _condition(step: str) -> str | None:
    """The step's `if:` value as written, None when it has none, and "" (never a valid answer) when it has several."""
    found = re.findall(r"(?m)^\s*if:\s*(.*?)\s*$", step)
    return None if not found else found[0] if len(found) == 1 else ""


def _one(steps: list[str], marker: str) -> tuple[int, str]:
    found = [(i, s) for i, s in enumerate(steps) if marker in s]
    assert len(found) == 1, f"expected one step holding {marker!r}, found {len(found)}"
    return found[0]


def workflow_problems(text: str) -> list[str]:
    """Every way the two passes depart from the rules above; empty when both hold."""
    try:
        header, job_header, steps = _parts(text)
        trivy = [(i, s) for i, s in enumerate(steps) if TRIVY_ACTION.search(s)]
        gate_index, gate = _one(steps, "Scan before publishing")
        register_index, register = _one(steps, "Register pass (")
        summary_index, summary = _one(steps, "Register pass summary")
    except (AssertionError, IndexError, KeyError) as exc:
        return [f"a step is missing or doubled ({exc})"]
    found: list[str] = []
    if "TRIVY_" in header:
        found.append("no TRIVY_ setting may sit in the workflow's env, where it would reach the gate too")
    if "TRIVY_" in job_header:
        found.append("no TRIVY_ setting may sit in the job's env, where it would reach the gate too")
    for _i, step in trivy:
        if "cache-dir" in step:
            found.append("a Trivy step sets cache-dir; both passes must share the default cache (the gate's database)")
    if len(trivy) != 2:
        found.append(f"expected exactly two Trivy steps (the gate and the register pass), found {len(trivy)}")
    pins = {TRIVY_ACTION.search(s).group(1) for _i, s in trivy if TRIVY_ACTION.search(s)}
    if len(pins) != 1:
        found.append("the gate and the register pass must use the same pinned Trivy action")
    if not TRIVY_ACTION.search(gate):
        found.append("the gate is not the pinned Trivy action")
    for needle in ('exit-code: "1"', 'severity: "HIGH,CRITICAL"', "ignore-unfixed: true"):
        if needle not in gate:
            found.append(f"the gate lost {needle}")
    for forbidden in ("trivyignores", "ignorefile", "TRIVY_IGNOREFILE", "continue-on-error", "if:", "skip-setup-trivy"):
        if forbidden in gate:
            found.append(f"the gate must not have {forbidden}")
    versions = VERSION_INPUT.findall(gate)
    if len(versions) != 1:
        found.append("the gate must pin the Trivy version once (version: vX.Y.Z), not leave it to the action's default")
    else:
        release = EXACT_RELEASE.fullmatch(versions[0])
        if not release:
            found.append(f"the gate's Trivy version must be one exact release (vX.Y.Z), not {versions[0]!r}")
        elif tuple(int(part) for part in release.groups()) < TRIVY_FLOOR:
            found.append(f"the gate's Trivy {versions[0]} is older than 0.72.0 (GHSA-69fq-xp46-6x23)")
    if not gate_index < register_index < summary_index:
        found.append("the register pass and its summary must come after the gate, in that order")
    if not TRIVY_ACTION.search(register):
        found.append("the register pass is not the pinned Trivy action")
    for needle in (
        'exit-code: "0"',
        'severity: "HIGH,CRITICAL"',
        "ignore-unfixed: false",
        "trivyignores: .trivyignore.yaml",
        "skip-setup-trivy: true",
        'cache: "false"',
        'TRIVY_SKIP_DB_UPDATE: "true"',
        'TRIVY_SKIP_JAVA_DB_UPDATE: "true"',
        "continue-on-error: true",
        "id: register",
    ):
        if needle not in register:
            found.append(f"the register pass lost {needle}")
    if VERSION_INPUT.search(register):
        found.append("the register pass must not set a Trivy version: it skips setup and runs the gate's pinned Trivy")
    if "ignore-unfixed: true" in register:
        found.append("the register pass must see the findings with no fix")
    if _condition(register) is not None:
        found.append("the register pass must not have an if: (it runs whenever the gate passed)")
    if _condition(summary) != "always()":
        found.append("the register summary must run with exactly if: always(), so a broken pass is always reported")
    if "continue-on-error" in summary:
        found.append("the register summary must not have continue-on-error (it exits 0 on its own)")
    for needle in ("steps.register.outcome", "::warning", "GITHUB_STEP_SUMMARY", ".trivyignore.yaml"):
        if needle not in summary:
            found.append(f"the register summary lost {needle}")
    if re.search(r"exit [1-9]", summary):
        found.append("the register summary must not fail the run")
    return found


def test_the_gate_and_the_register_pass_hold() -> None:
    assert workflow_problems(WORKFLOW.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('exit-code: "1", severity: "HIGH,CRITICAL", ignore-unfixed: true', 'exit-code: "0", severity: "HIGH"'),
        ("version: v0.76.1 }", "version: v0.76.1, trivyignores: .trivyignore.yaml }"),
        ("trivyignores: .trivyignore.yaml", "trivyignores: .other.yaml"),
        ('exit-code: "0"', 'exit-code: "1"'),
        ("ignore-unfixed: false", "ignore-unfixed: true"),
        ("Register pass (", "Report ("),
        ("exit 0\n", "exit 1\n"),
        ("        continue-on-error: true\n", ""),
        (', TRIVY_SKIP_JAVA_DB_UPDATE: "true"', ""),
        ('TRIVY_SKIP_DB_UPDATE: "true", ', ""),
        ('cache: "false"\n', 'cache: "true"\n'),
        ("        if: always()\n", ""),
        ("        if: always()\n", "        if: false\n"),
        ("        if: always()\n", "        if: always() && false\n"),
        ("        if: always()\n", "        if: success()\n"),
        ("        id: register\n", "        id: register\n        if: false\n"),
        ("\nenv:\n", "\nenv:\n  TRIVY_IGNOREFILE: .trivyignore.yaml\n"),
        ("      attestations: write\n", "      attestations: write\n    env: { TRIVY_SEVERITY: CRITICAL }\n"),
        ('cache: "false"\n', 'cache: "false"\n          cache-dir: /tmp/trivy\n'),
        ("version: v0.76.1 }", 'version: v0.76.1, cache-dir: "/tmp/trivy" }'),
        ("      - name: Scan before", "      - continue-on-error: true\n        name: Scan before"),
        (", version: v0.76.1 }", " }"),
        ("version: v0.76.1", "version: v0.71.9"),
        ("version: v0.76.1", "version: v0.70.0"),
        ("version: v0.76.1", "version: latest"),
        ("version: v0.76.1", "version: v0.76"),
        ("version: v0.76.1 }", "version: v0.76.1, version: v0.70.0 }"),
        ("ignore-unfixed: true, version", "ignore-unfixed: true, skip-setup-trivy: true, version"),
        ("skip-setup-trivy: true\n", "skip-setup-trivy: true\n          version: v0.70.0\n"),
    ],
)
def test_a_weakened_workflow_is_noticed(old: str, new: str) -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert old in text
    assert workflow_problems(text.replace(old, new, 1)), f"replacing {old!r} with {new!r} was not noticed"


@pytest.mark.parametrize("pin", ["v0.72.0", '"v0.76.1"', "'v0.80.2'", "v1.0.0"])
def test_a_trivy_pin_at_or_above_the_floor_is_accepted(pin: str) -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "version: v0.76.1 }" in text
    assert workflow_problems(text.replace("version: v0.76.1 }", f"version: {pin} }}", 1)) == []


def test_a_register_pass_moved_before_the_gate_is_noticed() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    gate_start = text.index("      - name: Scan before publishing")
    gate_end = text.index("\n      # The accepted-risk register.", gate_start) + 1
    gate = text[gate_start:gate_end]
    moved = text[:gate_start] + text[gate_end:]
    publishing = moved.index("      - name: Publishing is enabled")
    moved = moved[:publishing] + gate + moved[publishing:]
    assert workflow_problems(moved)


# --- the summary step's shell, run against made-up reports ------------------------------------------------------------

SUMMARY_NAME = "      - name: Register pass summary"


def summary_script(text: str) -> str:
    """The `run: |` block of the summary step, exactly as the runner gets it."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith(SUMMARY_NAME))
    run = next(i for i in range(start + 1, len(lines)) if lines[i] == "        run: |")
    block: list[str] = []
    for line in lines[run + 1 :]:
        if line.strip() and not line.startswith("          "):
            break
        block.append(line)
    return textwrap.dedent("\n".join(block)).strip("\n") + "\n"


def run_summary(tmp_path: Path, report: str | None, outcome: str = "success") -> tuple[int, str, str]:
    """Run the step's shell as the runner would: the report in RUNNER_TEMP, the summary in GITHUB_STEP_SUMMARY."""
    if not (shutil.which("bash") and shutil.which("jq")):
        pytest.skip("bash and jq are needed to run the summary step (both are on the CI runner)")
    if report is not None:
        (tmp_path / "trivy-register.json").write_text(report, encoding="utf-8")
    summary = tmp_path / "summary.md"
    summary.write_text("", encoding="utf-8")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "RUNNER_TEMP": str(tmp_path), "OUTCOME": outcome}
    env["GITHUB_STEP_SUMMARY"] = str(summary)
    script = summary_script(WORKFLOW.read_text(encoding="utf-8"))
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60, check=False)
    return done.returncode, done.stdout, summary.read_text(encoding="utf-8")


def _report(*vulnerabilities: dict[str, str]) -> str:
    return json.dumps(
        {"SchemaVersion": 2, "Results": [{"Target": "img (debian 13.8)", "Vulnerabilities": list(vulnerabilities)}]}
    )


FINDING = {
    "VulnerabilityID": "CVE-2026-0001",
    "PkgName": "libexample1",
    "InstalledVersion": "1.0-1",
    "Severity": "HIGH",
    "Status": "affected",
}
UNREADABLE = "could not be read"


@pytest.mark.parametrize(
    "report",
    [
        "{}",
        '{"SchemaVersion": 2, "Results": null}',
        '{"SchemaVersion": 2}',
        '{"SchemaVersion": 3, "Results": []}',
        '{"Results": []}',
        "this is not JSON",
        "[]",
    ],
)
def test_a_report_that_is_not_trivy_format_2_is_never_read_as_all_accepted(tmp_path: Path, report: str) -> None:
    code, out, summary = run_summary(tmp_path, report)
    assert code == 0
    assert UNREADABLE in out and "::warning" in out
    assert UNREADABLE in summary and "Every HIGH or CRITICAL finding" not in summary


@pytest.mark.parametrize(("report", "outcome"), [(None, "success"), (_report(FINDING), "failure"), ("", "success")])
def test_a_register_pass_that_did_not_finish_is_reported(tmp_path: Path, report: str | None, outcome: str) -> None:
    code, out, summary = run_summary(tmp_path, report, outcome)
    assert code == 0
    assert "did not finish" in out and "did not finish" in summary


def test_an_empty_results_list_means_every_finding_is_accepted(tmp_path: Path) -> None:
    code, out, summary = run_summary(tmp_path, json.dumps({"SchemaVersion": 2, "Results": []}))
    assert code == 0
    assert "every HIGH or CRITICAL finding with no fix is accepted" in out
    assert "::warning" not in out
    assert "Every HIGH or CRITICAL finding with no fix is accepted" in summary


def test_a_finding_not_accepted_is_a_warning_and_a_row(tmp_path: Path) -> None:
    low = {**FINDING, "VulnerabilityID": "CVE-2026-0002", "Severity": "LOW"}
    twin = {**FINDING, "PkgName": "libexample-bin"}
    code, out, summary = run_summary(tmp_path, _report(FINDING, low, twin))
    assert code == 0
    assert out.count("::warning") == 1
    assert "CVE-2026-0001 (HIGH) in libexample-bin libexample1 1.0-1 has no fix (affected)" in out
    assert "1 finding(s) with no fix are not accepted" in summary
    assert "| Vulnerability | Severity | Packages | Installed version | Status |" in summary
    assert "| CVE-2026-0001 | HIGH | libexample-bin libexample1 | 1.0-1 | affected |" in summary
    assert "CVE-2026-0002" not in out + summary


def test_values_from_the_report_are_escaped(tmp_path: Path) -> None:
    odd = {**FINDING, "PkgName": "lib%0Aname|pipe", "InstalledVersion": "1.0\nline\\two", "Status": "50%\r"}
    code, out, summary = run_summary(tmp_path, _report(odd))
    assert code == 0
    warnings = [line for line in out.splitlines() if line.startswith("::warning")]
    assert len(warnings) == 1, out
    assert "lib%250Aname|pipe 1.0%0Aline\\two has no fix (50%25%0D)" in warnings[0]
    rows = [line for line in summary.splitlines() if line.startswith("| CVE-2026-0001")]
    assert rows == ["| CVE-2026-0001 | HIGH | lib%0Aname\\|pipe | 1.0 line\\\\two | 50%  |"], summary


def test_a_missing_status_reads_unknown(tmp_path: Path) -> None:
    finding = {k: v for k, v in FINDING.items() if k != "Status"}
    _code, out, _summary = run_summary(tmp_path, _report(finding))
    assert "has no fix (unknown)" in out
