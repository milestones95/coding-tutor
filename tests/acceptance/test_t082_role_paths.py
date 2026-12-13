"""T-082 acceptance: subagent roles and the path check (D-117 (6), rule 11, `docs/eval-upgrade-plan.md`
"Running with subagents"). Tester-owned (`/test write T-082`, 2026-12-13).

The script is tested as a black box: each test builds a throwaway git repo in `tmp_path`, commits a base,
makes changes, then runs the script there. The agent files get static checks. Done when (3), one dry run
per role, is a `/test run` step and is logged in the tracker, not tested here.

Contract for `scripts/check_role_paths.py` (what these tests hold the builder to):

1. **Invocation.** `python scripts/check_role_paths.py <role> <base-ref>`, run with the working directory
   inside the git repo being checked. It checks the repo of the working directory, not the repo the script
   lives in. Standard library only. `<role>` is `tester` or `builder`; `<base-ref>` is anything git
   resolves to a commit (a branch name or a SHA).
2. **What counts as changed.** Every path in `git diff --name-only <base-ref>` (committed since the base,
   staged and unstaged edits alike), plus untracked files that are not git-ignored. A deletion counts. A
   rename counts as both paths: the old one (removed) and the new one (added), so moving a file out of an
   area the role may not touch is a violation.
3. **Allowed paths** (prefixes on directory boundaries, relative to the repo root; `src/` does not allow
   `srcx/`):
   - tester: `tests/contract/`, `tests/acceptance/`, `evals/data/`, `evals/graders/`, `evals/fixtures/`,
     `evals/generate/`, `evals/calibrate/`, `prompts/judges/`, `prompts/generators/`, and the file
     `docs/tracker.md`.
   - builder: `src/`, `tests/unit/`, `prompts/` except `prompts/judges/` and `prompts/generators/`, and
     the file `docs/tracker.md`.
   - Either role: anything under `evals/data/calibration/` is a violation (labels are the human's), even
     though the tester may otherwise write `evals/data/`.
   - Anything else (for example `README.md`) is outside both roles and is a violation.
4. **Exit codes.** 0 when every changed path is allowed, including when nothing changed. 1 on a
   violation. 2 on a usage error: unknown role, wrong number of arguments, or a base ref git can't
   resolve.
5. **Output.** On a violation, every offending path is printed on its own line (stdout or stderr) and
   paths that are allowed are not listed as offending: no changed, allowed path appears in the output.
   On a usage error the message names the problem (for an unknown role, the role it was given).

Contract for `.claude/agents/tester.md` and `.claude/agents/builder.md`: each is a Claude Code agent file
(front matter with `name` and `description`); it tells the subagent to read `CLAUDE.md` and its command
file (`.claude/commands/test.md` / `build.md`) and follow them for the one task it is given (named as
`T-0nn` or a real task ID); it lists the role's paths above and names `evals/data/calibration/` as off
limits. The builder file also forbids the sealed split (`evals/data/*/test/`) and setting ✅.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_role_paths.py"
AGENTS = REPO / ".claude" / "agents"

TESTER_AREAS = [
    "tests/contract/test_x.py",
    "tests/acceptance/test_x.py",
    "evals/data/agent/dev/cases.jsonl",
    "evals/graders/g.py",
    "evals/fixtures/f.py",
    "evals/generate/gen.py",
    "evals/calibrate/agreement.py",
    "prompts/judges/agent_answer/v9.md",
    "prompts/generators/g/v1.md",
]
BUILDER_AREAS = [
    "src/tutor/x.py",
    "tests/unit/test_x.py",
    "prompts/agent/v9.md",
]
CALIBRATION = "evals/data/calibration/agent_answer/v9.jsonl"

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}
for _var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
    GIT_ENV.pop(_var, None)


# --- helpers -------------------------------------------------------------------------------------


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=repo, env=GIT_ENV, capture_output=True, text=True, check=True,
    )
    return out.stdout


def write(repo: Path, rel: str, text: str = "x\n") -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def commit_all(repo: Path, msg: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", msg)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo whose base commit has one file in every area, tagged by the branch `base`."""
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    for rel in [*TESTER_AREAS, *BUILDER_AREAS, CALIBRATION, "docs/tracker.md", "README.md"]:
        write(r, rel, "base\n")
    write(r, ".gitignore", "ignored/\n")
    commit_all(r, "base")
    git(r, "branch", "base")
    return r


def check(repo: Path, *args: str) -> subprocess.CompletedProcess:
    # Python itself exits 2 on a missing script file, which would pass the usage-error tests by accident.
    assert SCRIPT.is_file(), "scripts/check_role_paths.py is missing"
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=repo, env=GIT_ENV, capture_output=True, text=True, timeout=60,
    )


def output_lines(res: subprocess.CompletedProcess) -> list[str]:
    return [ln.strip() for ln in (res.stdout + "\n" + res.stderr).splitlines() if ln.strip()]


def assert_offending(res: subprocess.CompletedProcess, paths: list[str]) -> None:
    lines = output_lines(res)
    for p in paths:
        assert any(p in ln for ln in lines), f"offending path not printed: {p}\n{lines}"


def assert_not_listed(res: subprocess.CompletedProcess, paths: list[str]) -> None:
    text = res.stdout + res.stderr
    for p in paths:
        assert p not in text, f"allowed path listed as offending: {p}"


# --- the script exists -------------------------------------------------------------------------


def test_the_script_exists():
    assert SCRIPT.is_file(), "scripts/check_role_paths.py is missing"


# --- clean diffs pass --------------------------------------------------------------------------


def test_clean_builder_diff_passes(repo):
    for rel in BUILDER_AREAS:
        write(repo, rel, "changed\n")
    write(repo, "src/tutor/new_module.py")
    write(repo, "docs/tracker.md", "log line\n")
    commit_all(repo, "builder work")
    res = check(repo, "builder", "base")
    assert res.returncode == 0, output_lines(res)


def test_clean_tester_diff_passes(repo):
    for rel in TESTER_AREAS:
        write(repo, rel, "changed\n")
    write(repo, "tests/acceptance/test_new.py")
    write(repo, "docs/tracker.md", "log line\n")
    commit_all(repo, "tester work")
    res = check(repo, "tester", "base")
    assert res.returncode == 0, output_lines(res)


@pytest.mark.parametrize("role", ["tester", "builder"])
def test_no_changes_passes(repo, role):
    res = check(repo, role, "base")
    assert res.returncode == 0, output_lines(res)


def test_base_ref_may_be_a_sha(repo):
    sha = git(repo, "rev-parse", "base").strip()
    write(repo, "src/tutor/y.py")
    commit_all(repo, "builder work")
    assert check(repo, "builder", sha).returncode == 0
    write(repo, "evals/graders/h.py")
    commit_all(repo, "builder strays")
    res = check(repo, "builder", sha)
    assert res.returncode == 1
    assert_offending(res, ["evals/graders/h.py"])


def test_git_ignored_files_do_not_count(repo):
    write(repo, "ignored/scratch.txt")
    assert check(repo, "builder", "base").returncode == 0


# --- builder touching tester paths fails -------------------------------------------------------


@pytest.mark.parametrize("rel", TESTER_AREAS)
def test_builder_touching_a_tester_area_fails(repo, rel):
    write(repo, "src/tutor/ok.py")
    write(repo, rel, "builder edit\n")
    commit_all(repo, "builder strays")
    res = check(repo, "builder", "base")
    assert res.returncode == 1, output_lines(res)
    assert_offending(res, [rel])
    assert_not_listed(res, ["src/tutor/ok.py"])


def test_builder_adding_a_new_tester_file_fails(repo):
    write(repo, "prompts/judges/agent_answer/v10.md")
    commit_all(repo, "builder adds a judge prompt")
    res = check(repo, "builder", "base")
    assert res.returncode == 1
    assert_offending(res, ["prompts/judges/agent_answer/v10.md"])


# --- tester touching builder paths fails -------------------------------------------------------


@pytest.mark.parametrize("rel", ["src/tutor/x.py", "src/tutor/brand_new.py"])
def test_tester_touching_src_fails(repo, rel):
    write(repo, "tests/acceptance/test_ok.py")
    write(repo, rel, "tester edit\n")
    commit_all(repo, "tester strays")
    res = check(repo, "tester", "base")
    assert res.returncode == 1, output_lines(res)
    assert_offending(res, [rel])
    assert_not_listed(res, ["tests/acceptance/test_ok.py"])


def test_tester_touching_an_inference_prompt_fails(repo):
    write(repo, "prompts/agent/v9.md", "tester edit\n")
    commit_all(repo, "tester edits the agent prompt")
    res = check(repo, "tester", "base")
    assert res.returncode == 1
    assert_offending(res, ["prompts/agent/v9.md"])


def test_tester_touching_unit_tests_fails(repo):
    write(repo, "tests/unit/test_x.py", "tester edit\n")
    commit_all(repo, "tester edits unit tests")
    res = check(repo, "tester", "base")
    assert res.returncode == 1
    assert_offending(res, ["tests/unit/test_x.py"])


# --- calibration labels are the human's --------------------------------------------------------


@pytest.mark.parametrize("role", ["tester", "builder"])
def test_either_role_editing_calibration_fails(repo, role):
    write(repo, CALIBRATION, "a grade\n")
    commit_all(repo, "edits labels")
    res = check(repo, role, "base")
    assert res.returncode == 1, output_lines(res)
    assert_offending(res, [CALIBRATION])


@pytest.mark.parametrize("role", ["tester", "builder"])
def test_either_role_adding_calibration_fails(repo, role):
    new = "evals/data/calibration/agent_answer/v99.jsonl"
    write(repo, new, "{}\n")
    commit_all(repo, "adds labels")
    res = check(repo, role, "base")
    assert res.returncode == 1
    assert_offending(res, [new])


def test_tester_may_write_other_evals_data_but_not_calibration(repo):
    write(repo, "evals/data/agent/dev/cases.jsonl", "changed\n")
    write(repo, CALIBRATION, "a grade\n")
    commit_all(repo, "mixed")
    res = check(repo, "tester", "base")
    assert res.returncode == 1
    assert_offending(res, [CALIBRATION])
    assert_not_listed(res, ["evals/data/agent/dev/cases.jsonl"])


# --- paths outside both roles, and prefix boundaries -------------------------------------------


@pytest.mark.parametrize("role", ["tester", "builder"])
def test_a_path_outside_both_roles_fails(repo, role):
    write(repo, "README.md", "changed\n")
    commit_all(repo, "edits readme")
    res = check(repo, role, "base")
    assert res.returncode == 1
    assert_offending(res, ["README.md"])


@pytest.mark.parametrize(
    "role,rel",
    [("builder", "srcx/tutor/x.py"), ("tester", "tests/acceptance_extra/x.py"), ("builder", "prompts/judges2/v1.md")],
)
def test_prefixes_match_on_directory_boundaries(repo, role, rel):
    write(repo, rel)
    commit_all(repo, "near-miss path")
    res = check(repo, role, "base")
    # prompts/judges2/ is an ordinary inference-prompt folder for the builder; the other two are outside.
    if rel.startswith("prompts/judges2/"):
        assert res.returncode == 0, output_lines(res)
    else:
        assert res.returncode == 1
        assert_offending(res, [rel])


# --- what counts as a change ---------------------------------------------------------------------


def test_uncommitted_edits_count(repo):
    write(repo, "evals/graders/g.py", "unstaged edit\n")
    res = check(repo, "builder", "base")
    assert res.returncode == 1
    assert_offending(res, ["evals/graders/g.py"])


def test_staged_edits_count(repo):
    write(repo, "tests/contract/test_x.py", "staged edit\n")
    git(repo, "add", "tests/contract/test_x.py")
    res = check(repo, "builder", "base")
    assert res.returncode == 1
    assert_offending(res, ["tests/contract/test_x.py"])


def test_untracked_files_count(repo):
    write(repo, "src/tutor/untracked.py")
    res = check(repo, "tester", "base")
    assert res.returncode == 1
    assert_offending(res, ["src/tutor/untracked.py"])


def test_deletions_count(repo):
    git(repo, "rm", "-q", "tests/acceptance/test_x.py")
    commit_all(repo, "builder deletes an acceptance test")
    res = check(repo, "builder", "base")
    assert res.returncode == 1
    assert_offending(res, ["tests/acceptance/test_x.py"])


def test_renames_count_both_paths(repo):
    # Moving a tester file into src/ adds an allowed path for the builder but removes a tester one.
    git(repo, "mv", "tests/contract/test_x.py", "src/tutor/moved.py")
    commit_all(repo, "builder moves a contract test")
    res = check(repo, "builder", "base")
    assert res.returncode == 1, output_lines(res)
    assert_offending(res, ["tests/contract/test_x.py"])


def test_all_offending_paths_are_printed(repo):
    bad = ["tests/acceptance/test_x.py", "evals/graders/g.py", CALIBRATION]
    for rel in bad:
        write(repo, rel, "builder edit\n")
    write(repo, "src/tutor/x.py", "fine\n")
    commit_all(repo, "several strays")
    res = check(repo, "builder", "base")
    assert res.returncode == 1
    assert_offending(res, bad)
    assert_not_listed(res, ["src/tutor/x.py"])


# --- usage errors ------------------------------------------------------------------------------


def test_unknown_role_is_a_usage_error(repo):
    res = check(repo, "pm", "base")
    assert res.returncode == 2, output_lines(res)
    assert "pm" in res.stdout + res.stderr


@pytest.mark.parametrize("args", [(), ("builder",), ("builder", "base", "extra")])
def test_wrong_argument_count_is_a_usage_error(repo, args):
    assert check(repo, *args).returncode == 2


def test_unresolvable_base_ref_is_a_usage_error(repo):
    assert check(repo, "builder", "no-such-ref").returncode == 2


# --- the agent files ---------------------------------------------------------------------------


def agent(name: str) -> str:
    path = AGENTS / f"{name}.md"
    assert path.is_file(), f".claude/agents/{name}.md is missing"
    return path.read_text()


@pytest.mark.parametrize("name", ["tester", "builder"])
def test_agent_file_is_a_claude_code_agent(name):
    text = agent(name)
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "front matter missing"
    assert re.search(rf"^name:\s*['\"]?{name}['\"]?\s*$", m.group(1), re.M)
    assert re.search(r"^description:\s*\S", m.group(1), re.M)


@pytest.mark.parametrize("name,command", [("tester", "test.md"), ("builder", "build.md")])
def test_agent_file_points_to_the_rules_and_its_command(name, command):
    text = agent(name)
    assert "CLAUDE.md" in text
    assert f".claude/commands/{command}" in text


@pytest.mark.parametrize("name", ["tester", "builder"])
def test_agent_file_works_on_one_named_task(name):
    assert re.search(r"T-0nn|T-\d{3}", agent(name)), "the file should name the one task it is given"


@pytest.mark.parametrize("name", ["tester", "builder"])
def test_agent_file_names_calibration_as_off_limits(name):
    assert "evals/data/calibration/" in agent(name)


def test_tester_file_lists_its_paths():
    text = agent("tester")
    for p in [
        "tests/contract/", "tests/acceptance/", "evals/data/", "evals/graders/", "evals/fixtures/",
        "evals/generate/", "evals/calibrate/", "prompts/judges/", "prompts/generators/", "docs/tracker.md",
    ]:
        assert p in text, p


def test_builder_file_lists_its_paths_and_limits():
    text = agent("builder")
    for p in ["src/", "tests/unit/", "prompts/", "prompts/judges/", "prompts/generators/", "docs/tracker.md"]:
        assert p in text, p
    assert re.search(r"evals/data/[^\s`]*test/", text), "the builder file should forbid the sealed test split"
    assert "✅" in text, "the builder file should say it never sets ✅"
