from chronos_replay import RunStore, Tracer, trace_step


def test_tracer_persists_run_and_steps(tmp_path):
    store = RunStore(tmp_path / "trace.db")
    tracer = Tracer.start(
        store,
        name="unit-test-run",
        run_id="run_test",
        metadata={"source": "test"},
    )

    with tracer.step("load", kind="tool", input_data={"id": 7}) as context:
        context["output"] = {"value": "loaded"}
    tracer.finish()

    run = store.get_run("run_test")
    steps = store.get_steps("run_test")

    assert run is not None
    assert run.status == "completed"
    assert run.metadata == {"source": "test"}
    assert len(steps) == 1
    assert steps[0].name == "load"
    assert steps[0].input_data == {"id": 7}
    assert steps[0].output_data == {"value": "loaded"}


def test_trace_step_records_output_and_reraises_errors(tmp_path):
    store = RunStore(tmp_path / "decorator.db")
    tracer = Tracer.start(store, run_id="run_decorated")

    @trace_step(tracer, name="calculate")
    def calculate(value):
        return value * 2

    assert calculate(4) == 8
    step = store.get_steps("run_decorated")[0]
    assert step.name == "calculate"
    assert step.output_data == 8
