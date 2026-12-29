"""T-090 fresh verification (`/test run`, a tester who wrote neither T-090's tests nor its build).
Tester-owned. No LLM calls (scripted fake adapter only). Reads git history, prompts and decisions.

Adds the checks the T-090 set does not make:
- the builder's commits (a5120c0, 82e66bc on top of 2ff5e5c) touch only builder paths (rule 11), judged by
  `scripts/check_role_paths.py`'s own role table;
- rule 7: the `final_answer` tool at agent-v1 … v5 is byte-identical to the tool generated here from
  747146a's `src/tutor/agent/answer.py` (independently of the builder's snapshot in `tests/unit/data/`), and
  agent-v6 offers the why fields;
- the loop picks the tool from the agent prompt version it actually loaded: from `tutor.toml` (v5), from an
  env override (v5 or v6) and from a settings copy with the version swapped;
- a v5 run still sends the pre-T-090 tool and parses a reply without the why fields;
- agent-v6 says null over guessing, only from retrieved session text, never code; prose v3 never code and only
  the claims; D-108: `write_prose` takes only the question and the claims;
- D-118 exists once, follows D-117, and states the rule-7 gating reason.
"""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from _agent_harness import final, make_world, sql

REPO = Path(__file__).resolve().parents[2]
PRE_T090 = "747146a"
BUILD_BASE = "2ff5e5c"
BUILD_TIP = "82e66bc"
WHY = ("what_was_done", "what_was_needed", "breaks_on")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True, text=True).stdout


@pytest.fixture(scope="module")
def old_tool(tmp_path_factory):
    """FINAL_ANSWER as 747146a defined it, built from that commit's source (only answer.py and loop.py in src/
    changed since, so its imports resolve to the same code)."""
    changed = set(_git("diff", "--name-only", PRE_T090, "HEAD", "--", "src/").split())
    # runner.py: T-088's builder item added the why_fields grader to graders_for (bdad293); answer.py imports
    # nothing from it, so the old FINAL_ANSWER still resolves to the same code.
    assert changed <= {"src/tutor/agent/answer.py", "src/tutor/agent/loop.py", "src/tutor/evals/runner.py"}, changed
    path = tmp_path_factory.mktemp("old") / "answer_747146a.py"
    path.write_text(_git("show", f"{PRE_T090}:src/tutor/agent/answer.py"))
    spec = importlib.util.spec_from_file_location("answer_747146a", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FINAL_ANSWER


# ---------------------------------------------------------------------------------------------- rule 11

def test_the_builders_commits_touch_only_builder_paths():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import check_role_paths as crp
    finally:
        sys.path.pop(0)
    assert _git("rev-parse", f"{BUILD_TIP}^^").strip().startswith(BUILD_BASE)
    paths = _git("diff", "--name-only", "--no-renames", BUILD_BASE, BUILD_TIP).split()
    assert paths
    assert crp.violations(crp.ROLES["builder"], paths) == []
    assert not [p for p in paths if p.startswith(("tests/contract/", "tests/acceptance/", "evals/"))]


# ---------------------------------------------------------------------------------------------- rule 7

@pytest.mark.parametrize("version", ["v1", "v2", "v3", "v4", "v5"])
def test_pre_v6_tool_is_byte_identical_to_747146a(old_tool, version):
    from tutor.agent.answer import final_answer_tool

    tool = final_answer_tool(version)
    assert tool.model_dump_json() == old_tool.model_dump_json()
    assert json.dumps(tool.parameters) == json.dumps(old_tool.parameters)    # key order too


@pytest.mark.parametrize("version", ["v6", "v7"])
def test_v6_on_offers_the_why_fields(old_tool, version):
    from tutor.agent.answer import final_answer_tool

    tool = final_answer_tool(version)
    props = tool.parameters["$defs"]["Theme"]["properties"]
    assert set(WHY) <= set(props)
    assert (tool.name, tool.description) == (old_tool.name, old_tool.description)


def _tool_sent(world, step=1):
    (tool,) = [t for t in world.sent(step)["tools"] if t.name == "final_answer"]
    return tool


def test_default_pin_from_tutor_toml_sends_the_old_tool(tmp_path, old_tool):
    w = make_world(tmp_path, [sql("SELECT 1"), final()])
    assert w.settings.prompts["agent"] == "v5"
    r = w.run()
    assert r.stop_reason == "answered"
    assert _tool_sent(w, 1).model_dump_json() == old_tool.model_dump_json()
    assert _tool_sent(w, 2).model_dump_json() == old_tool.model_dump_json()
    assert all(getattr(t, k, None) is None for g in r.answer.gaps for t in g.themes for k in WHY)


@pytest.mark.parametrize("version,has_why", [("v5", False), ("v6", True)])
def test_env_override_picks_the_tool_of_the_loaded_version(tmp_path, old_tool, version, has_why):
    w = make_world(tmp_path, [sql("SELECT 1"), final()], TUTOR__PROMPTS__AGENT=version)
    r = w.run()
    assert f"agent-{version}" in json.dumps(w.events(r)[0])
    tool = _tool_sent(w)
    assert (tool.model_dump_json() != old_tool.model_dump_json()) is has_why
    assert (set(WHY) <= set(tool.parameters["$defs"]["Theme"]["properties"])) is has_why


def test_settings_copy_override_picks_the_tool_of_the_loaded_version(tmp_path, old_tool):
    w = make_world(tmp_path, [sql("SELECT 1"), final()])
    w.settings = w.settings.model_copy(update={"prompts": {**w.settings.prompts, "agent": "v6"}})
    w.run()
    assert set(WHY) <= set(_tool_sent(w).parameters["$defs"]["Theme"]["properties"])


# ---------------------------------------------------------------------------------------------- pins

def test_pins_unchanged_in_tutor_toml_text():
    text = (REPO / "tutor.toml").read_text()
    assert re.search(r'^agent\s*=\s*"v5"', text, re.M)
    assert re.search(r'^agent_prose\s*=\s*"v2"', text, re.M)
    assert _git("diff", BUILD_BASE, BUILD_TIP, "--", "tutor.toml", "src/tutor/evals/") == ""


# ---------------------------------------------------------------------------------------------- prompts

def _body(rel: str) -> str:
    return (REPO / rel).read_text().split("---", 2)[2]


def test_agent_v6_says_null_over_guessing_from_retrieved_text_and_never_code():
    body = re.sub(r"\s+", " ", _body("prompts/agent/v6.md"))
    assert "null rather than guessing" in body
    assert "only from that text, as it was retrieved in this run" in body
    assert "never code" in body
    assert "```" not in body


def test_prose_v3_never_code_only_claims_and_null_left_out():
    body = re.sub(r"\s+", " ", _body("prompts/agent_prose/v3.md"))
    assert "Use only the claims" in body
    assert "never write code" in body
    assert "rather than guessing" in body
    assert "```" not in body
    assert "run_sql" not in body and "SELECT" not in body


def test_d108_writer_takes_only_question_and_claims():
    import inspect

    from tutor.agent.prose import write_prose
    from tutor.prompts import load_prompt

    params = inspect.signature(write_prose).parameters
    data_params = [n for n, p in params.items() if p.kind is not p.KEYWORD_ONLY]
    assert data_params == ["question", "claims"]
    assert set(load_prompt("agent_prose", "v3").variables) == {"question", "claims"}


# ---------------------------------------------------------------------------------------------- D-118

def test_d118_is_recorded_once_after_d117_with_the_gating_reason():
    text = (REPO / "docs" / "decisions.md").read_text()
    ids = re.findall(r"^## (D-\d+)", text, re.M)
    assert ids.count("D-118") == 1
    assert ids.index("D-118") == ids.index("D-117") + 1
    d118 = text.split("## D-118", 1)[1].split("\n## ", 1)[0]
    assert "Rule 7" in d118 and "agent-v6" in d118 and "byte-identical" in d118
