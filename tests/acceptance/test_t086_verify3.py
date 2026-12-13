"""T-086 third fresh verifier (`/test run`, 2026-12-13, after fix 8215d04): the filesystem-identity fallback in
`inside_repo`, checked for Unicode normalisation, trailing slashes, an `--out` that is a file, macOS firmlinks,
worktree vs main-checkout spellings, and permission errors while walking ancestors (must refuse, not crash).

Synthetic repos live in `tmp_path`. Where the real repo path is needed, only `inside_repo` / `holdout_refusal`
are called, never a write. Nothing under evals/data/calibration/ or evals/data/*/test/ is read. No LLM calls.
"""

import os
import sys
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from evals.calibrate.calibrate_judge import holdout_refusal, inside_repo, repo_roots  # noqa: E402


def _case_insensitive(p: Path) -> bool:
    return Path(str(p).swapcase()).exists()


def _variant(path: Path, root: Path) -> Path:
    """`path` with the root's last component spelled in the other case (same folder on a case-insensitive FS)."""
    alt = root.parent / root.name.swapcase()
    return alt / path.relative_to(root)


@pytest.fixture
def repo(tmp_path):
    r = (tmp_path / "CaféRepo").resolve()
    (r / "sub").mkdir(parents=True)
    return r


@pytest.fixture
def locked(tmp_path):
    """A folder with no permissions at all; restored after the test so tmp_path can be cleaned up."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    d = tmp_path / "locked"
    d.mkdir()
    os.chmod(d, 0)
    yield d
    os.chmod(d, 0o755)


# --- Unicode normalisation (APFS is normalisation-insensitive) -----------------------------------------------

def test_nfd_spelling_of_repo_root_is_inside(repo):
    nfd = Path(unicodedata.normalize("NFD", str(repo)))
    assert str(nfd) != str(repo)
    if not nfd.exists():
        pytest.skip("this filesystem is normalisation-sensitive")
    assert inside_repo(nfd / "new" / "out", [repo])
    assert holdout_refusal(Path("/nonexistent-holdout/x.jsonl"), nfd / "new", roots=[repo])


# --- trailing slash, file as --out ---------------------------------------------------------------------------

def test_trailing_slash_is_inside(repo):
    assert inside_repo(Path(str(repo) + "/"), [repo])
    assert inside_repo(Path(str(repo / "sub") + "/"), [repo])
    if _case_insensitive(repo):
        assert inside_repo(Path(str(_variant(repo / "sub", repo)) + "/"), [repo])


def test_out_that_is_a_file_inside_is_inside(repo):
    f = repo / "sub" / "results.json"
    f.write_text("{}")
    assert inside_repo(f, [repo])
    if _case_insensitive(repo):
        assert inside_repo(_variant(f, repo), [repo])
        assert inside_repo(_variant(f, repo) / "beyond", [repo])   # a path "under" a file: still the repo's


# --- the real repo: firmlinks and worktree / main-checkout spellings (guard only, no write) -------------------

def test_firmlink_spelling_of_real_repo_is_refused():
    fl = Path("/System/Volumes/Data") / str(REPO).lstrip("/")
    if not fl.exists():
        pytest.skip("no /System/Volumes/Data firmlink on this machine")
    assert inside_repo(fl / "evals" / "results" / "never-created")
    assert holdout_refusal(Path("/nonexistent-holdout/x.jsonl"), fl / "evals" / "results")


def test_case_variants_of_every_root_are_refused():
    for root in repo_roots():
        if not _case_insensitive(root):
            pytest.skip("case-sensitive volume")
        alt = Path(str(root).upper())
        assert inside_repo(alt / "never-created" / "x"), root
        assert holdout_refusal(Path("/nonexistent-holdout/x.jsonl"), alt / "never-created"), root


# --- permission errors while walking ancestors: refuse, never crash or allow ---------------------------------

def test_unsearchable_folder_outside_is_refused_not_raised(repo, locked):
    """An `--out` under a folder the user can't search can't be judged, so the guard must refuse (fail closed)
    with its message, not raise PermissionError."""
    out = locked / "x" / "y"
    try:
        r = holdout_refusal(Path("/nonexistent-holdout/x.jsonl"), out, roots=[repo])
    except PermissionError as e:
        pytest.fail(f"guard raised instead of refusing: {e!r}")
    assert r, "an --out the guard can't inspect was allowed"


def test_unsearchable_parent_of_case_variant_root_is_refused_not_raised(tmp_path, repo):
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    if not _case_insensitive(repo):
        pytest.skip("case-sensitive volume")
    par = tmp_path / "par"
    r2 = par / "r2"
    r2.mkdir(parents=True)
    os.chmod(par, 0o600)      # readable, not searchable: stat of anything below it fails
    try:
        r = holdout_refusal(Path("/nonexistent-holdout/x.jsonl"), par / "R2" / "x", roots=[r2])
    except PermissionError as e:
        pytest.fail(f"guard raised instead of refusing: {e!r}")
    finally:
        os.chmod(par, 0o755)
    assert r


def test_main_refuses_unsearchable_out_with_exit_2(tmp_path, repo, locked, monkeypatch):
    """Through the CLI: exit 2 (a refusal), not a traceback; no client built, nothing written."""
    from evals.calibrate import calibrate_judge

    held = tmp_path / "holdout.jsonl"
    held.write_text('{"item_id": "h1", "case_id": "no-such-case", "answer": "a", "human": {}}\n')
    monkeypatch.setattr(calibrate_judge, "repo_roots", lambda repo_=None: [repo])
    monkeypatch.chdir(repo)

    def no_client(*a, **k):
        raise AssertionError("an LLM client was built")

    monkeypatch.setattr("tutor.llm.LLMClient", no_client)
    try:
        rc = calibrate_judge.main(["timeline", "--set", str(held), "--out", str(locked / "out")])
    except PermissionError as e:
        pytest.fail(f"main crashed instead of refusing: {e!r}")
    assert rc == 2
    assert list(repo.rglob("*.json")) == []
