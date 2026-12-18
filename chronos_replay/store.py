from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import RunRecord, StepRecord

DEFAULT_DB_PATH = Path("chronos.db")


class RunStore:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'running',
                    parent_run_id TEXT,
                    forked_from_step INTEGER,
                    created_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'step',
                    input_json TEXT,
                    output_json TEXT,
                    error TEXT,
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    tokens_in INTEGER NOT NULL DEFAULT 0,
                    tokens_out INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE,
                    UNIQUE (run_id, step_index)
                );
                """
            )

    def create_run(self, run: RunRecord) -> RunRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    run_id, name, status, parent_run_id, forked_from_step, created_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.name,
                    run.status,
                    run.parent_run_id,
                    run.forked_from_step,
                    run.created_at,
                    json.dumps(run.metadata),
                ),
            )
        return run

    def update_run_status(self, run_id: str, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE runs SET status = ? WHERE run_id = ?",
                (status, run_id),
            )

    def append_step(self, step: StepRecord) -> StepRecord:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO steps (
                    run_id, step_index, name, kind, input_json, output_json,
                    error, latency_ms, tokens_in, tokens_out, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    step.run_id,
                    step.step_index,
                    step.name,
                    step.kind,
                    json.dumps(step.input_data),
                    json.dumps(step.output_data),
                    step.error,
                    step.latency_ms,
                    step.tokens_in,
                    step.tokens_out,
                    step.created_at,
                ),
            )
            step.id = cur.lastrowid
        return step

    def list_runs(self) -> list[RunRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        return [self._row_to_run(r) for r in rows]

    def get_run(self, run_id: str) -> RunRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        return self._row_to_run(row) if row else None

    def get_steps(self, run_id: str) -> list[StepRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM steps WHERE run_id = ? ORDER BY step_index ASC",
                (run_id,),
            ).fetchall()
        return [self._row_to_step(r) for r in rows]

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> RunRecord:
        return RunRecord(
            run_id=row["run_id"],
            name=row["name"],
            status=row["status"],
            parent_run_id=row["parent_run_id"],
            forked_from_step=row["forked_from_step"],
            created_at=row["created_at"],
            metadata=json.loads(row["metadata_json"] or "{}"),
        )

    @staticmethod
    def _row_to_step(row: sqlite3.Row) -> StepRecord:
        return StepRecord(
            id=row["id"],
            run_id=row["run_id"],
            step_index=row["step_index"],
            name=row["name"],
            kind=row["kind"],
            input_data=json.loads(row["input_json"]) if row["input_json"] is not None else None,
            output_data=json.loads(row["output_json"]) if row["output_json"] is not None else None,
            error=row["error"],
            latency_ms=row["latency_ms"],
            tokens_in=row["tokens_in"],
            tokens_out=row["tokens_out"],
            created_at=row["created_at"],
        )
