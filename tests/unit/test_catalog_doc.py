"""The criteria catalog page: scripts/check-catalog.py generates it, the same way every time.

Until 2026-12-21 the page was docs/rules/catalog.md here and CI compared it with a fresh generation. It now lives on
the HCW documentation site (the website repository's docs/addons/cloud-assessor/criteria-catalog.md), so what is
checked here is that the generator runs on the installed engine, writes to stdout or to --out, and is deterministic:
the page on the site can then be refreshed from any clone with `make rules-doc` and differ only where the catalog did.
"""

from __future__ import annotations

import importlib.util

from ..conftest import ROOT

SPEC = importlib.util.spec_from_file_location("check_catalog", ROOT / "scripts" / "check-catalog.py")
check_catalog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_catalog)


def test_the_page_is_generated_the_same_way_twice(tmp_path):
    first, second = tmp_path / "one.md", tmp_path / "two.md"
    assert check_catalog.main(["--doc", "--out", str(first)]) == 0
    assert check_catalog.main(["--doc", "--out", str(second)]) == 0
    text = first.read_text(encoding="utf-8")
    assert text == second.read_text(encoding="utf-8")
    assert text.startswith("# Criteria catalog\n") and text.endswith("\n")
    assert "do not edit by hand" in text and "make rules-doc" in text
    assert "docs/rules/catalog.md" not in text


def test_stdout_and_out_write_the_same_page(tmp_path, capsys):
    out = tmp_path / "page.md"
    assert check_catalog.main(["--doc"]) == 0
    printed = capsys.readouterr().out
    assert check_catalog.main(["--doc", "--out", str(out)]) == 0
    assert printed == out.read_text(encoding="utf-8")


def test_out_without_a_file_name_is_refused(capsys):
    assert check_catalog.main(["--doc", "--out"]) == 2
    assert "--out needs a file name" in capsys.readouterr().err


def test_without_doc_the_script_validates():
    assert check_catalog.main([]) == 0


def test_make_rules_doc_writes_into_the_website_clone_beside_this_one():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    target = "--doc --out ../HCW-HybridCloudWorks/docs/addons/cloud-assessor/criteria-catalog.md"
    assert f"uv run python scripts/check-catalog.py {target}" in makefile
