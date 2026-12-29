"""The grader interface (architecture §8.4). Tester-owned.

Every grader takes a case and the predictor's output and returns `Grade`s, so the runner treats
all metrics the same way. Deterministic graders and LLM judges are separate classes.
"""

from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel


class Grade(BaseModel):
    metric: str              # e.g. 'algorithm_overlap'
    value: float             # 0..1; a rubric score (answer judge v3, D-117 (3)) keeps its level, 0..3
    detail: str | None = None


class GradeContext(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    trajectory_path: Path | None = None   # agent suite
    client: Any = None                    # llm_judge graders only
    session: Any = None                   # the case's Session, for judges that read the timeline (D-062)
    findings: dict | None = None          # agent suite: finding id → {case_id, kind, source, text} (D-101)
    # answer judge v3 (T-088): the sessions the agent got back in tool results, when there is no trajectory to read
    # them from (a calibration item carries them, labelling guide §6); None means "read the trajectory"
    retrieved_session_ids: list[str] | None = None


class Grader(Protocol):
    name: str
    version: str
    kind: Literal["deterministic", "llm_judge", "trajectory"]

    def grade(self, case: Any, output: dict, ctx: GradeContext) -> list[Grade]: ...
