"""The prose writer: the question and the claims → the text the user reads (architecture §17.9; D-108).

The agent's loop decides every fact and sends it as claims. This is a separate, fresh model call that turns
those claims into a short answer. Its only inputs are the question and a `Claims` object, so it cannot
mention anything the claims don't hold: no query rows, no one-off sessions, no system prompt. That boundary is
the function's signature, and a contract test plants a sentinel where only the loop can see it to prove it.
"""

from tutor.agent.answer import Claims, ProseOutput
from tutor.config import Settings
from tutor.llm import LLMClient, ModelRef
from tutor.llm.client import LLMResult
from tutor.prompts import load_prompt

FIELD = "agent_prose"     # picks the model (llm.fields.agent_prose) and names the call in the log
PROMPT = "agent_prose"


def write_prose(question: str, claims: Claims, *, client: LLMClient, settings: Settings, run_id: str,
                model: ModelRef | None = None) -> LLMResult[ProseOutput]:
    """One structured call through the client wrapper (rule 5): logged, priced, retried by the client's rule.
    `model` None → `llm.fields.agent_prose`, else `llm.default` (the loop passes the agent's model when no
    writer model is configured, so `--model` and the model comparison move both)."""
    prompt = load_prompt(PROMPT, settings.prompts[PROMPT])
    return client.structured(field=FIELD, prompt=prompt,
                             variables={"question": question, "claims": claims.model_dump_json(indent=2)},
                             output=ProseOutput, run_id=run_id, model=model)
