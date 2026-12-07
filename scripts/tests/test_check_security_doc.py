# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""scripts/check_security_doc.py: the real document passes, and each way a
"cannot" can go untested fails it."""

from pathlib import Path

import check_security_doc as doc


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "SECURITY.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_real_threat_model_passes() -> None:
    assert doc.check(doc.DEFAULT) == []


def test_a_cannot_that_names_no_test_fails(tmp_path: Path) -> None:
    path = write(tmp_path, "# Model\n\n- An attacker cannot do the thing.\n")
    (problem,) = doc.check(path)
    assert problem.line == 3 and "names no test" in problem.message


def test_a_test_that_does_not_exist_fails(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "- It cannot replay. `api/tests/test_agents_api.py::test_nothing_of_the_kind`\n",
    )
    (problem,) = doc.check(path)
    assert "defines no test_nothing_of_the_kind" in problem.message


def test_a_file_that_does_not_exist_fails(tmp_path: Path) -> None:
    path = write(tmp_path, "- It cannot. `cli/internal/nowhere_test.go::TestNothing`\n")
    (problem,) = doc.check(path)
    assert "does not exist" in problem.message


def test_a_go_test_and_a_python_test_both_resolve(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "- It cannot listen. `cli/cmd/culprit/listen_test.go::TestNothingInTheBinaryListens`\n"
        "- It cannot replay. `api/tests/test_agents_api.py::test_a_replayed_request_is_refused`\n",
    )
    assert doc.check(path) == []


def test_a_multi_line_item_is_one_block_and_a_new_item_is_another(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "- It cannot listen,\n"
        "  as tested by `cli/cmd/culprit/listen_test.go::TestNothingInTheBinaryListens`\n"
        "- And it cannot fly.\n",
    )
    (problem,) = doc.check(path)
    assert problem.line == 3


def test_code_fences_are_not_claims(tmp_path: Path) -> None:
    path = write(tmp_path, "```\nyou cannot see this\n```\n")
    assert doc.check(path) == []


# F44-089: every claim row in a numbered section is held, whatever its verb,
# and a named test that is skipped or marked to fail does not hold one.


def _root(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "repo"
    for relative, source in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return root


def test_a_claim_row_without_cannot_that_names_no_test_fails(tmp_path: Path) -> None:
    path = write(tmp_path, "## 1. A threat\n\n- Values are shown only as shapes.\n")
    (problem,) = doc.check(path)
    assert problem.line == 3 and "claim names no test" in problem.message


def test_a_row_outside_the_numbered_sections_is_not_a_claim(tmp_path: Path) -> None:
    path = write(tmp_path, "## What this model does not cover\n\n- The host the agent runs on.\n")
    assert doc.check(path) == []


def test_a_paragraph_in_a_numbered_section_is_not_a_claim_row(tmp_path: Path) -> None:
    path = write(tmp_path, "## 2. A threat\n\nThey **can**: run any probe they hold.\n")
    assert doc.check(path) == []


def test_a_named_test_that_is_skipped_or_marked_to_fail_fails(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {
            "api/tests/test_a.py": (
                "import pytest\n\n\n"
                "@pytest.mark.skip(reason='later')\n"
                "def test_decorated_skip():\n    pass\n\n\n"
                "@pytest.mark.skipif(True, reason='never')\n"
                "def test_decorated_skipif():\n    pass\n\n\n"
                "@pytest.mark.xfail\n"
                "async def test_decorated_xfail():\n    pass\n\n\n"
                "def test_skipped_inside():\n    if True:\n        pytest.skip('no')\n\n\n"
                "def test_xfailed_inside():\n    pytest.xfail('no')\n\n\n"
                "def test_held():\n    assert True\n"
            ),
            "api/tests/test_module.py": (
                "import pytest\n\npytestmark = pytest.mark.skip\n\n\n"
                "def test_in_a_skipped_module():\n    pass\n"
            ),
            "cli/a_test.go": (
                "package a\n\nimport \"testing\"\n\n"
                "func TestSkipped(t *testing.T) {\n\tt.Skip(\"later\")\n}\n\n"
                "func TestSkippedf(t *testing.T) {\n\tif true {\n\t\tt.Skipf(\"%d\", 1)\n\t}\n}\n\n"
                "func TestHeld(t *testing.T) {\n\tt.Log(\"held\")\n}\n"
            ),
        },
    )
    skipped = [
        "api/tests/test_a.py::test_decorated_skip",
        "api/tests/test_a.py::test_decorated_skipif",
        "api/tests/test_a.py::test_decorated_xfail",
        "api/tests/test_a.py::test_skipped_inside",
        "api/tests/test_a.py::test_xfailed_inside",
        "api/tests/test_module.py::test_in_a_skipped_module",
        "cli/a_test.go::TestSkipped",
        "cli/a_test.go::TestSkippedf",
    ]
    rows = "".join(f"- It cannot {n}. `{ref}`\n" for n, ref in enumerate(skipped))
    held = "- It cannot. `api/tests/test_a.py::test_held`, `cli/a_test.go::TestHeld`\n"
    path = write(tmp_path, "## 1. A threat\n\n" + rows + held)
    problems = doc.check(path, root)
    assert sorted(p.line for p in problems) == list(range(3, 3 + len(skipped))), problems
    for problem in problems:
        assert "is skipped or marked to fail" in problem.message, problem.message
