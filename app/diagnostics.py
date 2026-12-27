"""Save local diagnostics for the same scenarios used by app.traces."""
import json
from langchain_core.tracers.context import collect_runs
from .flow import GRAPH, event
from .language import ROOT


def capture(failed):
    steps = []
    sample = event("V01", "1", "AC leaks, near City Park, 9 am", simulate_failure=failed)
    with collect_runs() as collector:
        try:
            for update in GRAPH.stream(sample, stream_mode="updates"):
                steps.extend(update.keys())
        except TimeoutError as e:
            if not failed or "Injected" not in str(e):
                raise
    root = next(run for run in collector.traced_runs if run.name == "LangGraph")
    assert bool(root.error) == failed
    return {"origin": "local LangChain collector, no hosted URL",
            "run_id": str(root.id), "start": root.start_time.isoformat(), "end": root.end_time.isoformat(),
            "completed_nodes": steps, "input": sample, "error": root.error.split("Traceback")[0].strip() if root.error else None,
            "action": (root.outputs or {}).get("action")}


if __name__ == "__main__":
    for failed, name in [(False, "success"), (True, "failure")]:
        (ROOT / f"results/local-{name}.json").write_text(json.dumps(capture(failed),indent=2)+"\n")
