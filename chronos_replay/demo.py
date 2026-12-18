from __future__ import annotations

from pathlib import Path

from .store import DEFAULT_DB_PATH, RunStore
from .tracer import Tracer


def seed_demo_run(db_path: str | Path = DEFAULT_DB_PATH) -> str:
    store = RunStore(db_path)
    run_id = "run_demo_incident_01"
    if store.get_run(run_id) is not None:
        return run_id

    tracer = Tracer.start(
        store=store,
        name="triage-agent-demo",
        run_id=run_id,
        metadata={"env": "local-demo", "model": "deterministic-fixture"},
    )

    tracer.record_step(
        name="parse_user_query",
        kind="step",
        input_data={"query": "Why did checkout p99 spike after deploy v2.4.1?"},
        output_data={"service": "checkout", "window": "15m", "version": "v2.4.1"},
        latency_ms=4.2,
        tokens_in=28,
        tokens_out=16,
    )
    tracer.record_step(
        name="retrieve_runbook",
        kind="retriever",
        input_data={"service": "checkout"},
        output_data={"doc": "runbook-db-pool.md", "confidence": 0.91},
        latency_ms=19.8,
        tokens_in=64,
        tokens_out=42,
    )
    tracer.record_step(
        name="fetch_metrics_tool",
        kind="tool",
        input_data={"metric": "db_pool_saturation", "window": "15m"},
        output_data={"source_status": "stale_cache", "value": 0.12, "warning": "cache age 42m"},
        error="StaleTelemetryWarning: cache age exceeded SLA",
        latency_ms=112.4,
        tokens_in=18,
        tokens_out=24,
    )
    tracer.record_step(
        name="synthesize_root_cause",
        kind="llm",
        input_data={"hypothesis": "connection_pool_exhaustion"},
        output_data={
            "stale_cache": True,
            "root_cause": "inconclusive (stale metrics)",
            "summary": "Unable to confirm DB pool saturation.",
        },
        latency_ms=340.5,
        tokens_in=410,
        tokens_out=125,
    )
    tracer.record_step(
        name="guardrail_gate",
        kind="guardrail",
        input_data={"action": "ABSTAIN"},
        output_data={"decision": "ABSTAIN", "escalate_to": "oncall-sre"},
        latency_ms=6.1,
        tokens_in=30,
        tokens_out=12,
    )

    tracer.finish("completed")
    return run_id
