"""A terminal walkthrough. Every view is computed from the current batch and DB reads."""
import os
import json
from textwrap import wrap
from dotenv import load_dotenv
load_dotenv()
from .store import simulate
from .fixtures import BOOKED, CUSTOMERS, WAIT
from .language import ROOT


def views(r):
    def lines(*items):
        return "\n".join(items)
    def dialogue(row):
        return "\n\n".join("\n".join(wrap(t, width=85)) for t in row["transcript"])
    def case(i):
        x = r["cases"][i-1]
        text = x["reply"] or x["question"] or "(no speech)"
        key = x["key"] or "no answer"
        return lines(f"{i:02}   {x['title'].upper()}    /    {x['action']}",
                     f"     Key: {key}    {text}", "", *wrap(x["reason"], 86),
                     "     " + "  >  ".join(x["path"]))
    a = r["logs"]
    yield ("Repair Desk", "Ten visits are booked for tomorrow. Which ones can we dispatch?",
           lines("SHRAMII    /    VOICE AI AGENT", "", "Nishita Singh     |     Python + LangGraph     |     Text simulation",
                 "", f"Service day       {r['day']}   IST", f"Extraction        {os.getenv('EXTRACTOR','rules')}",
                 "Data              Synthetic customers only", "", "Calling    >    Detail    >    Decision    >    Finish or human review",
                 "", "PostgreSQL        reservations and call events", "MongoDB           transcripts, details and decisions"))
    yield ("Before the calls", "The three 09:00 reservations count against capacity from the start.",
           lines("VISIT   CUSTOMER       TECHNICIAN     TIME", "",
                 *(f"{v:8}{CUSTOMERS[v]:15}{t:15}{s}" for v,(t,s) in BOOKED.items()), "",
                 "Waitlist    " + "   /   ".join(f"{w} {s}" for w,s in WAIT.items())))
    yield ("01   Calling agent", "The caller records the keypad choice and asks for details on 1 or 3.", dialogue(a[0]))
    yield ("02   Detail agent", "Hindi text stays in Hindi. The time becomes a 24-hour slot.",
           lines("V02    /    " + a[1]["reply"], "", json.dumps(a[1]["details"], indent=2, ensure_ascii=False),
                 "", "Route    " + "  >  ".join(a[1]["path"]), "", a[1]["reason"]))
    yield ("A grounded answer", "Only a matching entry in the mock FAQ can supply a price.", dialogue(a[6]))
    yield ("03   Decision agent", "A move is accepted only after the new technician slot is available.",
           lines(*[f"{x['visit']}   {x['action']:<16} {x['reason']}" for x in a], "",
                 "Released    " + "   /   ".join(" ".join(x["released"]) for x in a if x["released"])))
    yield ("Filling the gaps", "The first eligible customer gets each released window. Others keep their place.",
           lines("QUEUE    WINDOW    OUTCOME      EXPLANATION", "",
                 *[f"{x['visit']:9}{WAIT[x['visit']]:10}{x['action']:13}{x['reason']}" for x in r["wait"]],
                 "", "New assignments", "", *[f"{v}    {CUSTOMERS[v]:10}    {t} at {s}" for v,(t,s) in r["roster"].items() if v in WAIT]))
    for i, title, caption in [
        (1, "Wrong input and silence", "Both attempts are recorded. Neither permits dispatch."),
        (3, "When confirmation changes", "A later refusal overrides key 1. Vague times never get rounded."),
        (5, "Capacity and safety", "A full slot keeps the original hold. A safety report gets urgent priority."),
        (7, "Pricing and consent", "An unknown repair price goes to a person. An opt-out blocks future calls.")]:
        yield (f"Cases {i} + {i+1}    /    {title}", caption, case(i) + "\n\n\n" + case(i+1))
    schema = r["schema"]
    yield ("PostgreSQL   /   Tables", "Customers, technicians, visits and the ordered waiting list are related by keys.",
           schema[:schema.index("CREATE TABLE IF NOT EXISTS call_responses")].replace("CREATE TABLE IF NOT EXISTS", "CREATE TABLE").strip())
    yield ("PostgreSQL   /   Constraints", "The primary key rejects a second booking for the same day, technician and time.",
           schema[schema.index("CREATE TABLE IF NOT EXISTS call_responses"):].strip())
    yield ("Tomorrow by technician", "The query reads tomorrow in India time and returns rows in technician order.", r["query"])
    yield ("PostgreSQL   /   Query result", "A hold protects a reservation. Only rows marked YES can be dispatched.",
           lines("TECHNICIAN    SLOT      VISIT    CUSTOMER     STATUS            DISPATCH", "",
                 *[f"{x['tech']:14}{x['slot']:10}{x['visit']:9}{x['name']:13}{x['status']:18}{'YES' if x['dispatch'] else 'HOLD'}" for x in r["schedule"]]))
    sample = r["sample"]
    doc = {k:sample[k] for k in ("visit","action","human","details","reason","path")}
    doc["transcript"] = [s for s in sample["transcript"] if s.startswith("Customer:")]
    yield ("MongoDB   /   Saved call", "This projection shows the customer turns, extracted fields and route for V02.",
           json.dumps(doc,ensure_ascii=False,indent=2).replace(json.dumps(doc["path"],indent=2).replace("\n","\n  "),json.dumps(doc["path"])))
    yield ("MongoDB   /   Human queue", "The day filter keeps the eight independent test probes out of the dispatch queue.",
           lines("db.calls.find(", '  {run: "' + r["run"] + '", kind: "day", human: true},',
                 "  {_id:0, visit:1, action:1, priority:1, reason:1}", ")", "",
                 *[f"{x['visit']}    {x['priority'].upper()}    {x['action']}\n{x['reason']}\n" for x in r["handoffs"]]))
    ready = sum(x["dispatch"] for x in r["schedule"])
    passed = sum(x["action"] == x["expected"] for x in r["cases"])
    yield ("Dispatch summary", "The scheduler separates ready visits, protected holds and open capacity.",
           lines(f"{ready:02}   ready to dispatch", f"{len(r['schedule'])-ready:02}   held for human review",
                 f"{12-len(r['schedule']):02}   open windows", "",
                 f"{passed} / 8   scenario outcomes match the expected actions", "",
                 "Reproduce    python -m app.demo", "Try a call   python -m app call",
                 "Run tests    python -m pytest -q", "", "Nishita Singh    /    Shramii internship assignment"))


if __name__ == "__main__":
    pages = list(views(simulate()))
    i = 0
    while 0 <= i < len(pages):
        title, caption, body = pages[i]
        print("\n" + "="*82 + f"\n{i+1:02}/{len(pages)}    {title}\n" + "="*82)
        print(body + "\n\n" + caption)
        key = input("Enter: next   b: back   q: quit > ").strip().lower()
        if key == "q":
            break
        i = max(0,i-1) if key == "b" else i+1
