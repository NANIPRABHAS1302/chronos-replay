from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StepRecord(BaseModel):
    id: int | None = None
    run_id: str
    step_index: int
    name: str
    kind: str = "step"  # tool | llm | retriever | guardrail | step
    input_data: Any = None
    output_data: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    created_at: str = Field(default_factory=utc_now_iso)


class RunRecord(BaseModel):
    run_id: str
    name: str
    status: str = "completed"  # running | completed | failed
    parent_run_id: str | None = None
    forked_from_step: int | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = Field(default_factory=dict)


class StepDiff(BaseModel):
    step_index: int
    name: str
    changed: bool
    before: Any = None
    after: Any = None


class ForkDiffResponse(BaseModel):
    base_run_id: str
    fork_run_id: str
    forked_from_step: int | None
    diffs: list[StepDiff]


class ForkRequest(BaseModel):
    step_index: int = Field(ge=0)
    patched_output: Any
    handlers: dict[str, str] | None = None
