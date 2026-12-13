"""T-086 second fresh verifier (`/test run`, 2026-12-13, after fix 2ff5e5c): other ways a holdout run could write
inside the repo.

Each case builds a fake repo in `tmp_path`, makes it the cwd and points the guard at it (`repo_roots` patched,
or `roots=` passed). Nothing is written into the real repo: every `--out` here is under `tmp_path`, and the
only case that uses the real default `--out` expects a refusal, with a client that raises if touched and a row
whose case id exists nowhere, so even a missed refusal stops before any write. Nothing under
evals/data/calibration/ or evals/data/*/test/ is read. No LLM calls.
"""

import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))


class TrapClient:
    """A client that fails the test if the script touches it at all."""

    def __init__(self):
        self.touched: list[str] = []

    def __getattr__(self, name):
        self.touched.append(name)
        raise AssertionError(f"the LLM client was used ({name}) before or despite the holdout guard")


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """A fake repo (with a subdirectory) as the guard's repo and the cwd; a holdout label file outside it."""
    from evals.calibrate import calibrate_judge

    repo = tmp_path / "repo"
    (repo / "sub" / "deeper").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    held = outside / "holdout.jsonl"
    held.write_text('{"item_id": "h1", "case_id": "no-such-case", "answer": "a", "human": {}}\n')
    monkeypatch.setattr(calibrate_judge, "repo_roots", lambda repo_=None: [repo.resolve()])
    monkeypatch.chdir(repo)

    def no_client(*a, **k):
        raise AssertionError("an LLM client was built")

    monkeypatch.setattr("tutor.llm.LLMClient", no_client)
    return {"repo": repo, "outside": outside, "held": held, "tmp": tmp_path}


def _refused(argv, capsys) -> None:
    from evals.calibrate import calibrate_judge

    client = TrapClient()
    rc = calibrate_judge.main(argv, client=client)
    assert rc == 2, f"holdout run was not refused: {argv}"
    assert client.touched == []
    assert "refused" in capsys.readouterr().err


def _files_under(p: Path) -> list[Path]:
    return [x for x in p.rglob("*") if x.is_file()]


# ------------------------------------------------------------------ symlinks

def test_symlink_out_outside_the_repo_that_points_into_it_is_refused(fake, capsys):
    link = fake["outside"] / "looks-outside"
    link.symlink_to(fake["repo"] / "sub", target_is_directory=True)
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", str(link / "cal")], capsys)
    assert _files_under(fake["repo"]) == []


def test_symlink_out_parent_that_points_into_the_repo_with_a_missing_tail_is_refused(fake, capsys):
    link = fake["outside"] / "into-repo"
    link.symlink_to(fake["repo"], target_is_directory=True)
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", str(link / "not" / "yet" / "made")], capsys)


def test_symlink_inside_the_repo_pointing_out_is_judged_where_the_write_lands_outside(fake):
    """The reverse: a link in the repo to an outside folder. The bytes land outside, so the guard lets it run."""
    from evals.calibrate.calibrate_judge import holdout_refusal

    link = fake["repo"] / "to-outside"
    link.symlink_to(fake["outside"], target_is_directory=True)
    out = (link / "cal").expanduser().resolve()
    assert out.is_relative_to(fake["outside"].resolve())
    assert holdout_refusal(fake["held"].resolve(), out) is None


def test_symlinked_set_inside_the_repo_pointing_at_an_outside_holdout_is_still_the_holdout(fake, capsys):
    link = fake["repo"] / "sub" / "labels.jsonl"
    link.symlink_to(fake["held"])
    _refused(["agent_answer", "--set", str(link), "--out", str(fake["repo"] / "res")], capsys)


def test_symlinked_set_outside_pointing_into_the_repo_is_not_the_holdout(fake):
    from evals.calibrate.calibrate_judge import holdout_refusal

    real = fake["repo"] / "labels.jsonl"
    real.write_text("")
    link = fake["outside"] / "labels.jsonl"
    link.symlink_to(real)
    assert holdout_refusal(link.resolve(), (fake["repo"] / "res").resolve()) is None


# ------------------------------------------------------------------ `..` segments

def test_dotdot_out_that_climbs_out_and_back_into_the_repo_is_refused(fake, capsys):
    out = fake["outside"] / ".." / "repo" / "sub" / "cal"
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", str(out)], capsys)


def test_dotdot_out_through_a_missing_folder_back_into_the_repo_is_refused(fake, capsys):
    out = fake["outside"] / "missing" / ".." / ".." / "repo" / "cal"
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", str(out)], capsys)


def test_dotdot_out_that_leaves_the_repo_is_allowed(fake):
    from evals.calibrate.calibrate_judge import holdout_refusal

    out = (fake["repo"] / ".." / "outside" / "cal").expanduser().resolve()
    assert holdout_refusal(fake["held"].resolve(), out) is None


def test_dotdot_set_inside_the_repo_that_climbs_out_to_the_holdout_is_the_holdout(fake, capsys):
    s = fake["repo"] / "sub" / ".." / ".." / "outside" / "holdout.jsonl"
    _refused(["agent_answer", "--set", str(s), "--out", "res"], capsys)


# ------------------------------------------------------------------ relative paths from a subdirectory

def test_relative_out_from_a_subdirectory_is_resolved_against_the_cwd_and_refused(fake, capsys, monkeypatch):
    monkeypatch.chdir(fake["repo"] / "sub" / "deeper")
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", "cal"], capsys)
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", "../../x"], capsys)


def test_relative_set_from_a_subdirectory_is_the_holdout_and_a_relative_out_is_refused(fake, capsys, monkeypatch):
    monkeypatch.chdir(fake["repo"] / "sub" / "deeper")
    _refused(["agent_answer", "--set", "../../../outside/holdout.jsonl", "--out", "."], capsys)


def test_relative_out_from_a_subdirectory_that_leaves_the_repo_is_allowed(fake, monkeypatch):
    from evals.calibrate.calibrate_judge import holdout_refusal

    monkeypatch.chdir(fake["repo"] / "sub" / "deeper")
    out = Path("../../../outside/cal").expanduser().resolve()
    assert holdout_refusal(Path("../../../outside/holdout.jsonl").resolve(), out) is None


# ------------------------------------------------------------------ environment variables (never expanded)

def test_env_var_in_out_is_a_literal_folder_under_the_cwd_and_refused(fake, capsys, monkeypatch):
    monkeypatch.setenv("T086_OUTSIDE", str(fake["outside"]))
    for out in ("$T086_OUTSIDE/cal", "${T086_OUTSIDE}/cal", "$HOME/cal", "%T086_OUTSIDE%/cal"):
        _refused(["agent_answer", "--set", str(fake["held"]), "--out", out], capsys)
    assert _files_under(fake["repo"]) == []


def test_tilde_user_form_in_out_is_judged_where_it_is_written(fake, monkeypatch):
    """`~user` expands too (expanduser); the guard must judge the expanded path, which is where the write lands."""
    from evals.calibrate.calibrate_judge import holdout_refusal

    monkeypatch.setenv("HOME", str(fake["repo"]))
    out = Path("~/cal").expanduser().resolve()
    assert out.is_relative_to(fake["repo"].resolve())
    assert holdout_refusal(fake["held"].resolve(), out) is not None


def test_home_pointing_into_the_repo_makes_a_tilde_out_refused_end_to_end(fake, capsys, monkeypatch):
    monkeypatch.setenv("HOME", str(fake["repo"] / "sub"))
    _refused(["agent_answer", "--set", str(fake["held"]), "--out", "~/cal"], capsys)


# ------------------------------------------------------------------ default --out with an outside --set

def test_default_out_with_an_outside_set_is_refused_against_the_real_repo(tmp_path, capsys, monkeypatch):
    """No fake roots: the default --out is <real repo>/evals/results/calibration, inside the real repo."""
    from evals.calibrate import calibrate_judge

    held = tmp_path / "holdout.jsonl"
    held.write_text('{"item_id": "h1", "case_id": "no-such-case", "answer": "a", "human": {}}\n')
    monkeypatch.chdir(tmp_path)
    for judge in ("agent_answer", "timeline", "failure_explanation"):
        client = TrapClient()
        assert calibrate_judge.main([judge, "--set", str(held)], client=client) == 2
        assert client.touched == []
        assert "--out" in capsys.readouterr().err


# ------------------------------------------------------------------ no LLM work before the guard, any judge

def test_other_judges_refuse_a_holdout_before_settings_or_a_client(fake, capsys, monkeypatch):
    def no_settings(*a, **k):
        raise AssertionError("settings were loaded before the guard")

    monkeypatch.setattr("tutor.config.load_settings", no_settings)
    for judge in ("timeline", "failure_explanation", "agent_answer"):
        _refused([judge, "--set", str(fake["held"]), "--out", str(fake["repo"] / "r")], capsys)


# ------------------------------------------------------------------ case-insensitive filesystems (macOS default)

def _case_insensitive(p: Path) -> bool:
    alt = p.parent / p.name.swapcase()
    return alt != p and alt.exists() and os.path.samefile(alt, p)


def test_case_variant_of_the_repo_path_is_refused_on_a_case_insensitive_filesystem(tmp_path, capsys, monkeypatch):
    """On a case-insensitive volume (APFS's default), `<…>/REPO/cal` is the same folder as `<…>/repo/cal`. The guard
    compares path strings, so the write must be judged by the folder it lands in, not by its spelling."""
    from evals.calibrate import calibrate_judge

    repo = tmp_path / "repo"
    repo.mkdir()
    if not _case_insensitive(repo):
        pytest.skip("case-sensitive filesystem: a case variant is a different folder")
    held = tmp_path / "outside" / "holdout.jsonl"
    held.parent.mkdir()
    held.write_text('{"item_id": "h1", "case_id": "no-such-case", "answer": "a", "human": {}}\n')
    monkeypatch.setattr(calibrate_judge, "repo_roots", lambda repo_=None: [repo.resolve()])
    monkeypatch.chdir(tmp_path)
    variant = tmp_path / "REPO" / "cal"
    assert os.path.samefile(variant.parent, repo)
    assert calibrate_judge.holdout_refusal(held.resolve(), variant.resolve()) is not None, (
        f"{variant} is the repo folder {repo} spelled in another case; a write there lands inside the repo")
