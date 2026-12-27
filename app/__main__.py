import argparse
import json
from dotenv import load_dotenv
load_dotenv()
from .flow import GRAPH, MENU, ASK, event, trials, plan
from .fixtures import CALLS
from .store import simulate, flush

parser = argparse.ArgumentParser(description="Repair Desk | synthetic calls only")
parser.add_argument("mode", choices=["call", "cases", "preview", "run", "flush"])
parser.add_argument("--save", action="store_true", help="For call: replay the day with this V05 input in the mock DB")
args = parser.parse_args()
if args.mode == "call":
    print("V05 | Neha | 11:00 with Kabir | Mock data only")
    print(MENU)
    key = input("Key (blank = no answer) > ").strip() or None
    text = q = ""
    if key in ("1", "3"):
        print(ASK)
        text = input("Reply > ").strip()
        q = input("Optional FAQ question > ").strip()
    if args.save:
        calls = list(CALLS)
        calls[4] = (key, text, q)
        result = simulate(calls)["logs"][4]
    else:
        result = GRAPH.invoke(event("V05", key, text, q))
        result.pop("roster")
elif args.mode == "flush":
    flush()
    result = "Outbox replayed."
elif args.mode == "cases":
    result = trials()
elif args.mode == "preview":
    result = plan()
else:
    output = simulate()
    result = {k:output[k] for k in ["day", "run", "schedule", "handoffs"]}
print(json.dumps(result, indent=2, ensure_ascii=False))
