# Chronos Replay

Chronos Replay is a lightweight trace store and deterministic replay SDK for agent runs. It records steps in SQLite, forks a run from a selected step, and compares the original and replayed outputs.

## Quickstart

```bash
python -m pip install -e ".[dev]"
chronos demo
chronos list
chronos replay run_demo_incident_01 --step 2 --patch-json '{"source_status":"fresh","value":0.88}'
chronos ui --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` to inspect traces, patch a step output, fork/replay downstream steps, and compare runs. Use `--db PATH` with `demo`, `list`, `replay`, or `ui` to select a SQLite database.

## Architecture

- `Tracer` records run metadata and ordered step inputs, outputs, errors, and timing in `RunStore`.
- `ReplayEngine` copies the prefix, replaces the selected step output, and replays downstream steps using registered handlers or its deterministic offline fallback.
- `server` exposes run, fork, and diff APIs and serves the dependency-free browser UI; `chronos` provides demo, list, replay, and UI commands.
- SQLite is the local source of truth. The UI communicates only with the local FastAPI service; no external CDN or telemetry service is used.
