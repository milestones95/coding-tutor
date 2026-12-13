"""Unit tests for scripts/check_role_paths.py internals (T-082): rule matching, splitting and argument
handling. The black-box behaviour against real git repos is in tests/acceptance/test_t082_role_paths.py."""

import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[2] / "scripts" / "check_role_paths.py"
_spec = importlib.util.spec_from_file_location("check_role_paths", _PATH)
assert _spec and _spec.loader
crp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(crp)

TESTER = crp.ROLES["tester"]
BUILDER = crp.ROLES["builder"]


@pytest.mark.parametrize(
    "path,rule,expected",
    [
        ("src/a.py", "src/", True),
        ("srcx/a.py", "src/", False),
        ("src", "src/", False),
        ("docs/tracker.md", "docs/tracker.md", True),
        ("docs/tracker.md.bak", "docs/tracker.md", False),
        ("tutor.toml", "tutor.toml", True),
    ],
)
def test_matches_on_directory_boundary_or_exact_file(path, rule, expected):
    assert crp._matches(path, rule) is expected


def test_denied_wins_over_allowed():
    assert crp.is_allowed(TESTER, "evals/data/agent/dev/x.jsonl")
    assert not crp.is_allowed(TESTER, "evals/data/calibration/x.jsonl")
    assert crp.is_allowed(BUILDER, "prompts/agent/v1.md")
    assert not crp.is_allowed(BUILDER, "prompts/judges/a/v1.md")


@pytest.mark.parametrize(
    "path", ["evals/build/x.py", "evals/report/x.py", "evals/calibration.json", "docs/decisions.md"]
)
def test_tester_shared_and_extra_paths(path):
    assert crp.is_allowed(TESTER, path)


@pytest.mark.parametrize("path", ["tutor.toml", "prompts/manifest.json", "docs/decisions.md"])
def test_builder_shared_and_extra_paths(path):
    assert crp.is_allowed(BUILDER, path)


@pytest.mark.parametrize("path", ["CLAUDE.md", "docs/eval-plan.md", ".claude/agents/x.md", "scripts/x.py"])
def test_human_only_files_are_outside_both_roles(path):
    assert not crp.is_allowed(TESTER, path)
    assert not crp.is_allowed(BUILDER, path)


def test_violations_are_sorted_and_deduplicated():
    paths = ["src/a.py", "README.md", "evals/graders/g.py", "README.md"]
    assert crp.violations(BUILDER, paths) == ["README.md", "evals/graders/g.py"]


def test_split_z_drops_empty_entries_and_keeps_spaces():
    assert crp.split_z("a b.py\0src/x.py\0") == ["a b.py", "src/x.py"]
    assert crp.split_z("") == []


def test_main_usage_errors_exit_2_without_touching_git(capsys):
    assert crp.main([]) == 2
    assert crp.main(["pm", "base"]) == 2
    assert "'pm'" in capsys.readouterr().err


def test_main_reports_violations(monkeypatch, capsys):
    monkeypatch.setattr(crp, "changed_paths", lambda base: ["src/a.py", "evals/graders/g.py"])
    assert crp.main(["builder", "base"]) == 1
    out = capsys.readouterr().out
    assert "evals/graders/g.py" in out and "src/a.py" not in out


def test_main_passes_when_all_allowed(monkeypatch):
    monkeypatch.setattr(crp, "changed_paths", lambda base: ["src/a.py"])
    assert crp.main(["builder", "base"]) == 0
