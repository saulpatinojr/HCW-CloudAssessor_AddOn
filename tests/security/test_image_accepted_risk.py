"""The lab image's accepted-risk register and the two Trivy passes in publish-images.yml, pinned as tests.

The image scan in publish-images.yml runs Trivy twice on the image it is about to publish:

  - the gate: HIGH and CRITICAL findings that have a fix available fail the run (`ignore-unfixed: true`,
    `exit-code: "1"`). It must never read the register, so an accepted-risk entry can never hide a finding that a
    base-image or package update would remove.
  - the register pass, after the gate: HIGH and CRITICAL findings with no fix that `.trivyignore.yaml` does not accept
    are listed as warnings and in the run summary. It never fails the run (`exit-code: "0"`).

`.trivyignore.yaml` must give every entry an id, a reason a stranger can check, an owner and an expiry date at most 180
days ahead, and must not hold an entry past its expiry: a stale decision turns this test red on every pull request
until someone re-reads the entry. The format follows the register HCW-CloudCrawler_App keeps for its own image. These
are static checks of the files; how Trivy and GitHub behave is recorded in VALIDATION.md."""

from __future__ import annotations

import re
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


# --- the workflow -------------------------------------------------------------------------------------------------


def _steps(text: str) -> list[str]:
    """The steps of the publish job, comment lines removed so a comment can never satisfy an assertion."""
    code = "\n".join(line for line in text.replace("\r\n", "\n").split("\n") if not line.lstrip().startswith("#"))
    body = code.split("\njobs:\n", 1)[1]
    jobs = dict(re.findall(r"(?ms)^  ([a-z-]+):\n(.*?)(?=^  [a-z-]+:\n|\Z)", body))
    return re.split(r"(?m)^ {6}- ", jobs[JOB])[1:]


def _one(steps: list[str], marker: str) -> tuple[int, str]:
    found = [(i, s) for i, s in enumerate(steps) if marker in s]
    assert len(found) == 1, f"expected one step holding {marker!r}, found {len(found)}"
    return found[0]


def workflow_problems(text: str) -> list[str]:
    """Every way the two passes depart from the rules above; empty when both hold."""
    try:
        steps = _steps(text)
        trivy = [(i, s) for i, s in enumerate(steps) if TRIVY_ACTION.search(s)]
        gate_index, gate = _one(steps, "Scan before publishing")
        register_index, register = _one(steps, "Register pass (")
        summary_index, summary = _one(steps, "Register pass summary")
    except (AssertionError, IndexError, KeyError) as exc:
        return [f"a step is missing or doubled ({exc})"]
    found: list[str] = []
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
    for forbidden in ("trivyignores", "ignorefile", "TRIVY_IGNOREFILE", "continue-on-error", "if:"):
        if forbidden in gate:
            found.append(f"the gate must not have {forbidden}")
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
        "id: register",
    ):
        if needle not in register:
            found.append(f"the register pass lost {needle}")
    if "ignore-unfixed: true" in register:
        found.append("the register pass must see the findings with no fix")
    for needle in ("steps.register.outcome", "::warning", "GITHUB_STEP_SUMMARY", ".trivyignore.yaml"):
        if needle not in summary:
            found.append(f"the register summary lost {needle}")
    if re.search(r"exit [1-9]", summary):
        found.append("the register summary must never fail the run")
    return found


def test_the_gate_and_the_register_pass_hold() -> None:
    assert workflow_problems(WORKFLOW.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('exit-code: "1", severity: "HIGH,CRITICAL", ignore-unfixed: true', 'exit-code: "0", severity: "HIGH"'),
        ("ignore-unfixed: true }", "ignore-unfixed: true, trivyignores: .trivyignore.yaml }"),
        ("trivyignores: .trivyignore.yaml", "trivyignores: .other.yaml"),
        ('exit-code: "0"', 'exit-code: "1"'),
        ("ignore-unfixed: false", "ignore-unfixed: true"),
        ("Register pass (", "Report ("),
        ("exit 0\n", "exit 1\n"),
    ],
)
def test_a_weakened_workflow_is_noticed(old: str, new: str) -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert old in text
    assert workflow_problems(text.replace(old, new, 1)), f"replacing {old!r} with {new!r} was not noticed"


def test_a_register_pass_moved_before_the_gate_is_noticed() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    gate_start = text.index("      - name: Scan before publishing")
    gate_end = text.index("\n      # The accepted-risk register.", gate_start) + 1
    gate = text[gate_start:gate_end]
    moved = text[:gate_start] + text[gate_end:]
    publishing = moved.index("      - name: Publishing is enabled")
    moved = moved[:publishing] + gate + moved[publishing:]
    assert workflow_problems(moved)
