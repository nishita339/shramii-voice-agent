"""Two real graph runs. Public link creation requires the explicit --share switch."""
import argparse
import os
import time
from uuid import uuid4
from dotenv import load_dotenv

load_dotenv()
from langsmith import Client
from langchain_core.tracers.langchain import wait_for_all_tracers
from .flow import GRAPH, event


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--share", action="store_true", help="Create public links for these two synthetic runs")
    args = parser.parse_args()
    if not os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGSMITH_TRACING", "").lower() != "true":
        raise SystemExit("Set LANGSMITH_API_KEY and LANGSMITH_TRACING=true in .env first.")
    client = Client()
    for failed in (False, True):
        uid = uuid4()
        name = "Injected timeout" if failed else "Confirmed repair"
        sample = event("V01", "1", "AC leaks, near City Park, 9 am", simulate_failure=failed)
        try:
            result = GRAPH.invoke(sample, config={"run_id": uid, "run_name": name})
            if failed or result["action"] != "confirmed":
                raise RuntimeError("Unexpected trace result. Inspect the configuration.")
        except TimeoutError as err:
            if not failed or "Injected" not in str(err):
                raise
        wait_for_all_tracers()
        for attempt in range(8):
            try:
                run = client.read_run(uid)
                if run.end_time is not None:
                    break
            except Exception:
                if attempt == 7:
                    raise
            time.sleep(1)
        else:
            raise RuntimeError(f"Check run {uid} in LangSmith. Upload not verified.")
        if bool(run.error) != failed:
            raise RuntimeError("Remote trace status did not match expected result.")
        print(name, client.share_run(uid) if args.share else uid)


if __name__ == "__main__":
    main()
