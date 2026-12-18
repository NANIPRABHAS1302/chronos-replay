from __future__ import annotations

import uuid
from typing import Any, Callable

from .models import ForkDiffResponse, RunRecord, StepDiff, StepRecord
from .store import RunStore

StepHandler = Callable[[Any, dict[int, Any]], Any]


class ReplayEngine:
    def __init__(self, store: RunStore, handlers: dict[str, StepHandler] | None = None) -> None:
        self.store = store
        self.handlers: dict[str, StepHandler] = handlers or {}

    def register_handler(self, step_name: str, handler: StepHandler) -> None:
        self.handlers[step_name] = handler

    def fork_and_replay(
        self,
        run_id: str,
        step_index: int,
        patched_output: Any,
        fork_name: str | None = None,
    ) -> ForkDiffResponse:
        base_run = self.store.get_run(run_id)
        if base_run is None:
            raise KeyError(f"Run not found: {run_id}")

        steps = self.store.get_steps(run_id)
        if step_index < 0 or step_index >= len(steps):
            raise IndexError(f"step_index {step_index} out of range for run {run_id} (len={len(steps)})")

        fork_id = f"run_{uuid.uuid4().hex[:10]}"
        self.store.create_run(
            RunRecord(
                run_id=fork_id,
                name=fork_name or f"{base_run.name} (fork@{step_index})",
                status="running",
                parent_run_id=base_run.run_id,
                forked_from_step=step_index,
                metadata={**base_run.metadata, "forked_from": base_run.run_id, "patched_step": step_index},
            )
        )

        outputs_by_index: dict[int, Any] = {}
        fork_steps: list[StepRecord] = []

        for s in steps:
            if s.step_index < step_index:
                copied = StepRecord(
                    run_id=fork_id,
                    step_index=s.step_index,
                    name=s.name,
                    kind=s.kind,
                    input_data=s.input_data,
                    output_data=s.output_data,
                    error=s.error,
                    latency_ms=s.latency_ms,
                    tokens_in=s.tokens_in,
                    tokens_out=s.tokens_out,
                )
                self.store.append_step(copied)
                fork_steps.append(copied)
                outputs_by_index[s.step_index] = s.output_data
            elif s.step_index == step_index:
                patched = StepRecord(
                    run_id=fork_id,
                    step_index=s.step_index,
                    name=s.name,
                    kind=s.kind,
                    input_data=s.input_data,
                    output_data=patched_output,
                    error=None,
                    latency_ms=0.0,
                    tokens_in=s.tokens_in,
                    tokens_out=s.tokens_out,
                )
                self.store.append_step(patched)
                fork_steps.append(patched)
                outputs_by_index[s.step_index] = patched_output
            else:
                replayed_output, err = self._replay_downstream(s, outputs_by_index)
                replayed = StepRecord(
                    run_id=fork_id,
                    step_index=s.step_index,
                    name=s.name,
                    kind=s.kind,
                    input_data=s.input_data,
                    output_data=replayed_output,
                    error=err,
                    latency_ms=s.latency_ms,
                    tokens_in=s.tokens_in,
                    tokens_out=s.tokens_out,
                )
                self.store.append_step(replayed)
                fork_steps.append(replayed)
                outputs_by_index[s.step_index] = replayed_output

        has_error = any(fs.error for fs in fork_steps)
        self.store.update_run_status(fork_id, "failed" if has_error else "completed")
        return self.diff_runs(base_run.run_id, fork_id)

    def _replay_downstream(self, step: StepRecord, prior_outputs: dict[int, Any]) -> tuple[Any, str | None]:
        handler = self.handlers.get(step.name)
        if handler is not None:
            try:
                return handler(step.input_data, prior_outputs), None
            except Exception as exc:
                return step.output_data, f"{type(exc).__name__}: {exc}"

        # Deterministic offline fallback when no live handler is registered
        prev_out = prior_outputs.get(step.step_index - 1)
        if isinstance(step.output_data, dict) and isinstance(prev_out, dict):
            updated = dict(step.output_data)
            if "stale_cache" in updated:
                updated["stale_cache"] = False
            if "summary" in updated and "source_status" in prev_out:
                updated["summary"] = f"{updated['summary']} [replayed with {prev_out['source_status']}]"
            return updated, None
        return step.output_data, step.error

    def diff_runs(self, base_run_id: str, fork_run_id: str) -> ForkDiffResponse:
        base_run = self.store.get_run(base_run_id)
        fork_run = self.store.get_run(fork_run_id)
        if base_run is None or fork_run is None:
            raise KeyError("Both base_run_id and fork_run_id must exist")

        base_steps = {s.step_index: s for s in self.store.get_steps(base_run_id)}
        fork_steps = {s.step_index: s for s in self.store.get_steps(fork_run_id)}
        all_indices = sorted(set(base_steps) | set(fork_steps))

        diffs: list[StepDiff] = []
        for idx in all_indices:
            b = base_steps.get(idx)
            f = fork_steps.get(idx)
            b_out = b.output_data if b else None
            f_out = f.output_data if f else None
            name = (f or b).name  # type: ignore[union-attr]
            diffs.append(
                StepDiff(
                    step_index=idx,
                    name=name,
                    changed=(b_out != f_out) or ((b.error if b else None) != (f.error if f else None)),
                    before=b_out,
                    after=f_out,
                )
            )

        return ForkDiffResponse(
            base_run_id=base_run_id,
            fork_run_id=fork_run_id,
            forked_from_step=fork_run.forked_from_step,
            diffs=diffs,
        )
