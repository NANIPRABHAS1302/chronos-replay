from fastapi.testclient import TestClient

from chronos_replay.demo import seed_demo_run
from chronos_replay.server import create_app


def test_run_endpoints_fork_and_diff(tmp_path):
    db_path = tmp_path / "api.db"
    run_id = seed_demo_run(db_path)
    client = TestClient(create_app(db_path))

    runs = client.get("/api/runs")
    assert runs.status_code == 200
    assert runs.json()[0]["run_id"] == run_id

    detail = client.get(f"/api/runs/{run_id}")
    assert detail.status_code == 200
    assert len(detail.json()["steps"]) == 5

    fork = client.post(
        f"/api/runs/{run_id}/fork",
        json={"step_index": 2, "patched_output": {"source_status": "fresh", "value": 1}},
    )
    assert fork.status_code == 200
    fork_id = fork.json()["fork_run_id"]

    diff = client.get(f"/api/diff/{run_id}/{fork_id}")
    assert diff.status_code == 200
    assert diff.json()["diffs"][2]["changed"] is True
    assert diff.json()["diffs"][2]["after"] == {"source_status": "fresh", "value": 1}


def test_api_maps_missing_runs_and_invalid_step(tmp_path):
    client = TestClient(create_app(tmp_path / "errors.db"))

    assert client.get("/api/runs/missing").status_code == 404
    assert client.get("/api/diff/missing/also-missing").status_code == 404

    run_id = seed_demo_run(tmp_path / "errors.db")
    invalid_step = client.post(
        f"/api/runs/{run_id}/fork",
        json={"step_index": 100, "patched_output": {}},
    )
    assert invalid_step.status_code == 400


def test_static_ui_is_served_locally(tmp_path):
    client = TestClient(create_app(tmp_path / "static.db"))

    assert client.get("/").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
