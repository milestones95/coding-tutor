"""Builder's unit tests for the prose writer's wiring (T-073): which model it uses, and the claims it is sent."""
import json

from _agent_harness import final, make_world, sql


def test_with_no_writer_model_configured_the_writer_uses_the_agents_model(tmp_path):
    from tutor.llm import ModelRef

    w = make_world(tmp_path, [sql("SELECT 1"), final()])
    r = w.run(model=ModelRef.parse("openai:gpt-5.5"))
    (prose,) = [e for e in w.events(r) if e["type"] == "prose"]
    assert (prose["provider"], prose["model"], w.fake.calls[0]["model"]) == ("openai", "gpt-5.5", "gpt-5.5")


def test_a_configured_writer_model_wins_over_the_agents(tmp_path):
    w = make_world(tmp_path, [sql("SELECT 1"), final()], TUTOR__LLM__FIELDS__AGENT_PROSE="openai:gpt-writer")
    (tmp_path / "pricing.toml").write_text((tmp_path / "pricing.toml").read_text()
                                           + '\n[models."openai:gpt-writer"]\ninput_per_mtok = 1.0\n'
                                             'output_per_mtok = 2.0\nas_of = "2026-12-04"\n')
    r = w.run()
    (prose,) = [e for e in w.events(r) if e["type"] == "prose"]
    assert (prose["model"], w.fake.calls[0]["model"]) == ("gpt-writer", "gpt-writer")


def test_the_writer_is_sent_the_claims_as_json(tmp_path):
    w = make_world(tmp_path, [sql("SELECT 1"), final(lookback_days=21)])
    w.run("How am I doing?")
    sent = w.fake.calls[0]["messages"][0].content
    claims = json.loads(sent.split("Claims (JSON):\n", 1)[1].split("\n\nReply with JSON", 1)[0])
    assert claims["lookback_days"] == 21 and "answer" not in claims
