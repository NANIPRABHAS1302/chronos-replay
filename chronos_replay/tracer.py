from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from functools import wraps
from typing import Any, Callable, Iterator

from .models import RunRecord, StepRecord
from .store import RunStore


class Tracer:
    def __init__(self, store: RunStore, run_id: str, name: str = "agent-run", metadata: dict[str, Any] | None = None) -> None:
        self.store = store
        self.run_id = run_id
        self.name = name
        self.metadata = metadata or {}
        self._step_counter = 0

    @classmethod
    def start(
        cls,
        store: RunStore,
        name: str = "agent-run",
        run_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "Tracer":
        rid = run_id or f"run_{uuid.uuid4().hex[:10]}"
        tracer = cls(store=store, run_id=rid, name=name, metadata=metadata)
        store.create_run(
            RunRecord(
                run_id=rid,
                name=name,
                status="running",
                metadata=tracer.metadata,
            )
        )
        return tracer

    def record_step(
        self,
        name: str,
        kind: str = "step",
        input_data: Any = None,
        output_data: Any = None,
        error: str | None = None,
        latency_ms: float = 0.0,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> StepRecord:
        step = StepRecord(
            run_id=self.run_id,
            step_index=self._step_counter,
            name=name,
            kind=kind,
            input_data=input_data,
            output_data=output_data,
            error=error,
            latency_ms=round(latency_ms, 2),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        self._step_counter += 1
        return self.store.append_step(step)

    @contextmanager
    def step(self, name: str, kind: str = "step", input_data: Any = None, tokens_in: int = 0, tokens_out: int = 0) -> Iterator[dict[str, Any]]:
        ctx: dict[str, Any] = {"output": None, "error": None, "tokens_in": tokens_in, "tokens_out": tokens_out}
        start = time.perf_counter()
        try:
            yield ctx
        except Exception as exc:
            ctx["error"] = f"{type(exc).__name__}: {exc}"
            latency_ms = (time.perf_counter() - start) * 1000.0
            self.record_step(
                name=name,
                kind=kind,
                input_data=input_data,
                output_data=ctx["output"],
                error=ctx["error"],
                latency_ms=latency_ms,
                tokens_in=ctx["tokens_in"],
                tokens_out=ctx["tokens_out"],
            )
            raise
        else:
            latency_ms = (time.perf_counter() - start) * 1000.0
            self.record_step(
                name=name,
                kind=kind,
                input_data=input_data,
                output_data=ctx["output"],
                error=None,
                latency_ms=latency_ms,
                tokens_in=ctx["tokens_in"],
                tokens_out=ctx["tokens_out"],
            )

    def finish(self, status: str = "completed") -> None:
        self.store.update_run_status(self.run_id, status)


def trace_step(tracer: Tracer, name: str | None = None, kind: str = "tool") -> Callable:
    def decorator(fn: Callable) -> Callable:
        step_name = name or fn.__name__

        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with tracer.step(step_name, kind=kind, input_data={"args": args, "kwargs": kwargs}) as ctx:
                result = fn(*args, **kwargs)
                ctx["output"] = result
                return result

        return wrapper

    return decorator
