"""A live, synthetic check. No databases, API secrets or hosted traces needed."""
import os

os.environ.update(EXTRACTOR="ollama", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")

from .language import extract
from .flow import GRAPH, event, trials, plan


def check(ok, message):
    if not ok:
        raise SystemExit("Check failed: " + message)


def main():
    for text, slot, landmark in [
        ("AC leaks, near City Park, 9 am", "09:00", "City Park"),
        ("फ्रिज ठंडा नहीं करता, मंदिर के पास, सुबह 9 बजे", "09:00", "मंदिर"),
        ("Cooler se paani tapak raha hai, Lake Gate ke paas, 4 pm", "16:00", "Lake Gate"),
    ]:
        details = extract(text)
        print(details, flush=True)
        check(details["problem"] and landmark in (details["landmark"] or "")
              and details["slot"] == slot, text)
    case = event("V05", "3", "Mere cooler se paani leak ho raha hai, City Hospital ke paas, 4 pm",
                 "What is the inspection fee?")
    result = GRAPH.invoke(case)
    print(result["details"], result["reason"], result["source"], flush=True)
    check(result["action"] == "rescheduled" and result["source"] == "F01"
          and "City Hospital" in (result["details"].get("landmark") or "")
          and result["roster"]["V05"] == ["Kabir", "16:00"], "V05 reschedule")
    cases = trials()
    for row in cases:
        print(row["title"], row["action"], flush=True)
    check(len(cases) == 8 and all(x["action"] == x["expected"] for x in cases), "edge cases")
    day = plan()
    held = [x["visit"] for x in day["logs"] if x["human"]]
    slots = list(day["roster"].values())
    check(held == ["V06", "V09"] and len(slots) == len(set(map(tuple, slots))) == 11,
          "holds or conflicting slots")
    print("Passed: three languages, V05 reschedule, all eight scenarios and day schedule.")


if __name__ == "__main__":
    main()
