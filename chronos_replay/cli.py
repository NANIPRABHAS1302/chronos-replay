from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

import uvicorn

from .demo import seed_demo_run
from .replay import ReplayEngine
from .server import create_app
from .store import DEFAULT_DB_PATH, RunStore


def _add_database_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"SQLite database path (default: {DEFAULT_DB_PATH})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="chronos", description="Trace and replay agent runs.")
    commands = parser.add_subparsers(dest="command", required=True)

    demo_parser = commands.add_parser("demo", help="Seed the deterministic demo run.")
    _add_database_argument(demo_parser)

    list_parser = commands.add_parser("list", help="List recorded runs.")
    _add_database_argument(list_parser)

    replay_parser = commands.add_parser("replay", help="Fork and replay a run from a step.")
    replay_parser.add_argument("run_id", help="Run to fork.")
    replay_parser.add_argument("--step", type=int, required=True, help="Zero-based step index.")
    replay_parser.add_argument(
        "--patch-json",
        required=True,
        help="JSON value to use as the selected step's patched output.",
    )
    _add_database_argument(replay_parser)

    ui_parser = commands.add_parser("ui", help="Start the local web UI.")
    ui_parser.add_argument("--host", default="127.0.0.1", help="Bind address.")
    ui_parser.add_argument("--port", type=int, default=8000, help="Bind port.")
    _add_database_argument(ui_parser)

    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "demo":
        run_id = seed_demo_run(args.db)
        print(f"Demo run ready: {run_id} (database: {args.db})")
    elif args.command == "list":
        runs = RunStore(args.db).list_runs()
        print(json.dumps([run.model_dump(mode="json") for run in runs], indent=2))
    elif args.command == "replay":
        try:
            patched_output = json.loads(args.patch_json)
        except json.JSONDecodeError as exc:
            parser.error(f"--patch-json must be valid JSON: {exc}")
        result = ReplayEngine(RunStore(args.db)).fork_and_replay(
            run_id=args.run_id,
            step_index=args.step,
            patched_output=patched_output,
        )
        print(result.model_dump_json(indent=2))
    elif args.command == "ui":
        uvicorn.run(create_app(args.db), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
