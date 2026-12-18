from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .models import ForkDiffResponse, ForkRequest, RunRecord, StepRecord
from .replay import ReplayEngine
from .store import DEFAULT_DB_PATH, RunStore


def create_app(db_path: str | Path = DEFAULT_DB_PATH) -> FastAPI:
    store = RunStore(db_path)
    engine = ReplayEngine(store)
    static_dir = Path(__file__).parent / "static"

    app = FastAPI(title="Chronos Replay", version="0.1.0")
    app.state.store = store
    app.state.replay_engine = engine
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/api/runs", response_model=list[RunRecord])
    def list_runs() -> list[RunRecord]:
        return store.list_runs()

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return {"run": run, "steps": store.get_steps(run_id)}

    @app.post("/api/runs/{run_id}/fork", response_model=ForkDiffResponse)
    def fork_run(run_id: str, request: ForkRequest) -> ForkDiffResponse:
        try:
            return engine.fork_and_replay(
                run_id=run_id,
                step_index=request.step_index,
                patched_output=request.patched_output,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except IndexError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get(
        "/api/diff/{base_run_id}/{fork_run_id}",
        response_model=ForkDiffResponse,
    )
    def diff_runs(base_run_id: str, fork_run_id: str) -> ForkDiffResponse:
        try:
            return engine.diff_runs(base_run_id, fork_run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return app
