"""T-057 contract: the Part 2 fixture is frozen (CLAUDE.md rule 10; architecture §17.7, §17.8).

Every Part 2 expected answer is computed from `progress.db`. If the file, or anything that builds it,
changed without a written reason, every expectation would move with it and no eval would notice. So:
- the committed files match `evals/fixtures/manifest.json`, and
- rebuilding from the committed inputs reproduces the committed `progress.db` byte for byte, so the
  file in the repo is exactly what the script makes (no hand edits).
"""

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
FIX = REPO / "evals" / "fixtures"
MANIFEST = json.loads((FIX / "manifest.json").read_text())["files"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_the_manifest_covers_the_fixture_and_every_input():
    assert set(MANIFEST) == {"build_fixture.py", "fixture.json", "texts.json", "themes.json", "progress.db"}


def test_every_committed_file_matches_its_frozen_hash():
    for name, want in MANIFEST.items():
        assert _sha(FIX / name) == want, f"{name} changed: a fixture change needs a written reason (rule 10)"


def test_a_rebuild_reproduces_the_committed_fixture(tmp_path):
    from evals.fixtures.build_fixture import build
    from tutor.config import load_settings

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                                  "TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    build(tmp_path / "progress.db", settings=settings)
    assert _sha(tmp_path / "progress.db") == MANIFEST["progress.db"], "the committed progress.db isn't what the script builds"


def test_the_configured_fixture_path_is_the_frozen_file():
    from tutor.config import load_settings

    assert Path(load_settings().paths.fixture_db).resolve() == (FIX / "progress.db").resolve()
