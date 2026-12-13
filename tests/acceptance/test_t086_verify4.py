"""T-086 fourth fresh verifier (`/test run`, 2026-12-13, after fix 1e4037f, "fail closed").

Fail-closed must not become fail-always: ordinary (non-holdout) calibration runs, and a correctly configured
holdout run, must still go ahead. These run the real `repo_roots()` against the real checkout.

The one end-to-end run writes a synthetic two-row set to a gitignored scratch folder inside the repo and lets the
script write its result to the real default `--out` (gitignored `evals/results/calibration/`); both are removed
afterwards. The fake judge client makes no network call. Nothing under evals/data/calibration/ or
evals/data/*/test/ is read: the set is built here from two dev agent case ids.
"""

import json
import os
import shutil
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))

from evals.calibrate.calibrate_judge import holdout_refusal, repo_roots, where  # noqa: E402

DEFAULT_OUT = REPO / "evals" / "results" / "calibration"
HUMAN = {"themes": None, "findings": True, "prose": True}   # no gaps in the answer, so no themes grade


def _case_insensitive(p: Path) -> bool:
    return Path(str(p).swapcase()).exists()


@pytest.fixture
def inside_set():
    """A synthetic label file inside the repo (gitignored scratch folder), and cleanup of any result written to
    the default --out."""
    results = REPO / "evals" / "results"
    results_existed = results.exists()
    scratch = results / f"_t086v4_{uuid.uuid4().hex[:8]}"
    scratch.mkdir(parents=True)
    path = scratch / "set.jsonl"
    rows = [{"item_id": f"v4-{i}", "case_id": cid, "answer": {"answer": "Your weakest area is graphs.", "gaps": []},
             "human": HUMAN}
            for i, cid in enumerate(["agent-dev-009", "agent-dev-010"])]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    out_existed = DEFAULT_OUT.exists()
    before = set(DEFAULT_OUT.glob("*")) if out_existed else set()
    yield path
    shutil.rmtree(scratch, ignore_errors=True)
    if DEFAULT_OUT.exists():
        for f in set(DEFAULT_OUT.glob("*")) - before:
            f.unlink()
        if not out_existed:
            shutil.rmtree(DEFAULT_OUT, ignore_errors=True)
    if not results_existed and results.exists() and not any(results.iterdir()):
        results.rmdir()


def _run(argv, capsys):
    from _agent_suite import FakeJudgeClient

    from evals.calibrate import calibrate_judge

    client = FakeJudgeClient()
    before = set(DEFAULT_OUT.glob("*")) if DEFAULT_OUT.exists() else set()
    rc = calibrate_judge.main(argv, client=client)
    err = capsys.readouterr().err
    new = (set(DEFAULT_OUT.glob("*")) if DEFAULT_OUT.exists() else set()) - before
    return rc, client, err, new


# --- item 2: ordinary runs are not blocked ---------------------------------------------------------------------

def test_non_holdout_run_with_set_inside_repo_and_default_out_proceeds(inside_set, capsys):
    rc, client, err, new = _run(["agent_answer", "--set", str(inside_set)], capsys)
    assert rc == 0, err
    assert "refused" not in err
    assert len(client.calls) == 2
    (res,) = new
    assert res.parent == DEFAULT_OUT.resolve() or res.parent == DEFAULT_OUT
    assert json.loads(res.read_text())["n_items"] == 2


def test_non_holdout_run_with_a_relative_set_from_the_repo_cwd_proceeds(inside_set, capsys, monkeypatch):
    monkeypatch.chdir(REPO)
    rc, client, err, new = _run(["agent_answer", "--set", str(inside_set.relative_to(REPO))], capsys)
    assert rc == 0, err
    assert len(client.calls) == 2 and len(new) == 1


def test_non_holdout_run_with_a_case_variant_spelling_of_an_inside_set_proceeds(inside_set, capsys):
    if not _case_insensitive(REPO):
        pytest.skip("this volume is case-sensitive")
    variant = Path(str(inside_set).swapcase())
    rc, client, err, new = _run(["agent_answer", "--set", str(variant)], capsys)
    assert rc == 0, err
    assert len(new) == 1


def test_no_set_is_never_guarded_even_with_inside_out_and_inside_logs():
    assert holdout_refusal(None, DEFAULT_OUT, logs=REPO / "logs") is None


def test_inside_set_is_never_guarded_with_inside_out_and_inside_logs(tmp_path):
    """The own-client path: the default logs folder is inside the repo; that must not block a non-holdout run."""
    s = REPO / "evals" / "data" / "agent" / "dev" / "cases.jsonl"     # any file inside the repo, never opened
    assert holdout_refusal(s, DEFAULT_OUT, logs=REPO / "logs") is None


def test_inside_set_under_an_unsearchable_repo_folder_still_counts_as_inside(tmp_path):
    """Fail-closed would treat an unplaceable set as the holdout; a set whose spelling is plainly inside a root is
    decided before the disk is touched, so a locked folder in the repo doesn't block a non-holdout run."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    repo = (tmp_path / "repo").resolve()
    locked = repo / "locked"
    locked.mkdir(parents=True)
    os.chmod(locked, 0)
    try:
        assert where(locked / "set.jsonl", [repo]) == "inside"
        assert holdout_refusal(locked / "set.jsonl", repo / "out", logs=repo / "logs", roots=[repo]) is None
    finally:
        os.chmod(locked, 0o755)


# --- item 2: a correctly configured holdout run is not blocked either -----------------------------------------

def test_real_roots_are_all_stat_able_so_ordinary_paths_are_never_unknown(tmp_path):
    roots = repo_roots()
    for r in roots:
        os.stat(r)
    for p in (DEFAULT_OUT, REPO / "logs", REPO / "not" / "yet" / "made"):
        assert where(p, roots) == "inside"
    for p in (tmp_path / "cal", tmp_path / "not" / "yet" / "made", Path.home() / "t086-v4-nonexistent" / "out"):
        assert where(p, roots) == "outside"


def test_holdout_with_out_and_logs_outside_the_repo_is_allowed(tmp_path):
    held = tmp_path / "holdout" / "v2.jsonl"
    held.parent.mkdir()
    held.write_text("{}\n")
    assert holdout_refusal(held, tmp_path / "cal-out", logs=tmp_path / "logs") is None
    assert holdout_refusal(held, tmp_path / "cal-out") is None                # injected client: no logs check


def test_holdout_with_a_set_not_yet_created_outside_the_repo_and_outside_out_is_allowed(tmp_path):
    assert holdout_refusal(tmp_path / "missing" / "v2.jsonl", tmp_path / "out", logs=tmp_path / "logs") is None


def test_holdout_with_out_inside_the_repo_is_still_refused(tmp_path):
    held = tmp_path / "v2.jsonl"
    held.write_text("{}\n")
    msg = holdout_refusal(held, DEFAULT_OUT, logs=tmp_path / "logs")
    assert msg and "refused" in msg and str(DEFAULT_OUT) in msg
    msg = holdout_refusal(held, tmp_path / "out", logs=REPO / "logs")
    assert msg and "refused" in msg


# --- item 2: fail closed on every path through holdout_refusal and main ---------------------------------------

def test_repo_roots_failure_refuses_a_holdout_but_not_a_non_holdout(tmp_path, monkeypatch):
    from evals.calibrate import calibrate_judge

    def boom(repo=None):
        raise PermissionError("no")

    monkeypatch.setattr(calibrate_judge, "repo_roots", boom)
    held = tmp_path / "v2.jsonl"
    msg = calibrate_judge.holdout_refusal(held, tmp_path / "out", logs=tmp_path / "logs")
    assert msg and msg.startswith("refused")
    assert calibrate_judge.holdout_refusal(None, DEFAULT_OUT) is None


def test_unresolvable_out_in_main_exits_2_before_any_client_use(monkeypatch, capsys):
    from evals.calibrate import calibrate_judge

    real = Path.resolve

    def bad(self, strict=False):
        if self.name == "t086v4-unresolvable":
            raise RuntimeError("symlink loop")
        return real(self, strict)

    monkeypatch.setattr(Path, "resolve", bad)

    class Trap:
        def __getattr__(self, name):
            raise AssertionError("client touched")

    rc = calibrate_judge.main(["agent_answer", "--out", "/tmp/t086v4-unresolvable"], client=Trap())
    assert rc == 2
    assert "refused" in capsys.readouterr().err
