"""scripts/check-docs-governance.py: no docs/ or wiki/ folder, Markdown only where CLAUDE.md allows it, working links.

The guides, the criteria catalog page and the decision records moved to the HCW documentation site on 2026-12-21 (owner
decisions 2026-12-20 and 2026-12-21; CLAUDE.md "Documentation model"). This test runs the gate on the repository itself,
so the `test` job enforces it, and proves on a small made-up tree that it fails for each thing it is meant to catch.
"""

from __future__ import annotations

import runpy
import subprocess
import sys
from pathlib import Path

from ..conftest import ROOT

SCRIPT = ROOT / "scripts" / "check-docs-governance.py"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def _tree(tmp_path: Path) -> Path:
    tree = tmp_path / "repo"
    (tree / "infrastructure").mkdir(parents=True)
    (tree / "api").mkdir()
    (tree / "api" / "openapi.yaml").write_text("openapi: 3.1.0\n", "utf-8")
    readme = "# x\n[changes](CHANGELOG.md) [infra](infrastructure/README.md) [api](api/openapi.yaml)\n"
    (tree / "README.md").write_text(readme, "utf-8")
    changelog = "# changes\n[site](https://docs.hybridcloudworks.com/) [top](#changes) [log](UPSTREAM.md#entries)\n"
    (tree / "CHANGELOG.md").write_text(changelog, "utf-8")
    (tree / "UPSTREAM.md").write_text("# upstream\n", "utf-8")
    (tree / "infrastructure" / "README.md").write_text("[up](../README.md)\n", "utf-8")
    return tree


def test_the_repository_itself_passes():
    result = _run()
    assert result.returncode == 0, result.stderr
    assert not (ROOT / "docs").exists(), "this repository has no docs/ folder"


def test_a_clean_tree_passes(tmp_path):
    result = _run("--root", str(_tree(tmp_path)))
    assert result.returncode == 0, result.stderr


def test_any_file_under_docs_is_refused_and_the_message_names_the_site(tmp_path):
    tree = _tree(tmp_path)
    site = runpy.run_path(str(SCRIPT))["DOCS_SITE"]
    for stray in ("docs/operations/runbook.md", "docs/adr/ADR-0004-new.md", "docs/api/openapi.yaml", "Docs/x.md"):
        path = tree / stray
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")
        bad = _run("--root", str(tree))
        assert bad.returncode == 1 and stray in bad.stderr, stray
        assert site in bad.stderr
        path.unlink()


def test_a_wiki_folder_anywhere_is_refused(tmp_path):
    tree = _tree(tmp_path)
    for stray in ("wiki/Home.md", "infrastructure/wiki/page.txt", ".github/wiki/x.json"):
        path = tree / stray
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")
        bad = _run("--root", str(tree))
        assert bad.returncode == 1 and stray in bad.stderr and "no wiki" in bad.stderr, stray
        path.unlink()


def test_markdown_outside_the_allowed_list_is_refused(tmp_path):
    tree = _tree(tmp_path)
    for stray in ("guide.md", "src/notes.md", ".github/docs/runbook.md", "api/README.md", "web/README"):
        path = tree / stray
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# stray\n", encoding="utf-8")
        bad = _run("--root", str(tree))
        assert bad.returncode == 1 and stray in bad.stderr, stray
        path.unlink()


def test_a_relative_link_to_a_missing_file_is_refused(tmp_path):
    tree = _tree(tmp_path)
    (tree / "README.md").write_text("[moved](docs/whats-new-upstream.md#current-upstream-state)\n", encoding="utf-8")
    bad = _run("--root", str(tree))
    assert bad.returncode == 1 and "docs/whats-new-upstream.md" in bad.stderr
    (tree / "README.md").write_text("# x\n", encoding="utf-8")
    (tree / "infrastructure" / "README.md").write_text("[gone](../nope.md)\n", encoding="utf-8")
    bad = _run("--root", str(tree))
    assert bad.returncode == 1 and "nope.md" in bad.stderr


def test_root_without_a_folder_is_refused():
    bad = _run("--root")
    assert bad.returncode == 2 and "--root needs a folder" in bad.stderr
