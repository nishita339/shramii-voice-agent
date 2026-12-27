"""One graph invocation per call. The roster includes unconfirmed reservations."""
import re
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .fixtures import TECHS, WAIT, BOOKED, CALLS, CASES, SLOTS
from .language import extract, answer

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = ("What is the appliance problem, a nearby landmark and your preferred time? "
       "Choose 9 am, 11 am, 2 pm or 4 pm. You can reply in Hindi or English.")


class State(TypedDict, total=False):
    visit: str
    key: str | None
    reply: str
    question: str
    roster: dict
    suppressed: bool
    transcript: list
    details: dict
    source: str | None
    action: str
    reason: str
    human: bool
    priority: str
    dnc: bool
    path: list
    released: list
    simulate_failure: bool


def outcome(action, reason, human=True):
    return {"action": action, "reason": reason, "human": human}


def calling(s):
    log = []
    update = dict(transcript=log, path=["calling"], dnc=False, human=False, details={},
                  source=None, released=[], priority="normal")
    if s.get("suppressed"):
        return {**update, "dnc": True, **outcome("suppressed", "Do-not-call flag already set.")}
    key = s["key"]
    raw = " ".join([key or "", s["reply"], s["question"]]).casefold().replace("’", "'")
    log.extend([MENU, "Customer: " + (key if key is not None else "[no answer]")])
    dnc = bool(re.search(r"do not call|don't call|stop calling|never call|कॉल मत|फोन मत|फ़ोन मत|फोन न करें|call mat", raw))
    update["dnc"] = dnc
    if key in ("1", "3"):
        log.append(("Confirmation selected. " if key == "1" else "Let's check another time. ") + ASK)
    for value in (s["reply"], s["question"]):
        if value:
            log.append("Customer: " + value)
    if re.search(r"burning|sparks?|smoke|fire\b|जलने|धुआ|चिंगारी|jalne|jal raha", raw):
        update.update(outcome("urgent", "Urgent safety report. Stop using the appliance. Escalating now."))
        update["priority"] = "urgent"
    elif dnc:
        update.update(outcome("opt_out", "Calls stopped. A person must review the booking without calling."))
    elif re.search(r"not be home|won't be home|not at home|can't be home|not available|घर पर नहीं|ghar par nahi|nahi rah", raw):
        update.update(outcome("unavailable", "Availability withdrawn. Hold for a new date."))
    elif key is None:
        update.update(outcome("no_answer", "No answer. Hold the visit for manual follow-up."))
    elif key == "2":
        update.update(outcome("cancelled", "Visit cancelled. Your time is released.", False))
    elif key not in ("1", "3"):
        update.update(outcome("invalid_key", "Invalid key. Please use 1, 2 or 3. Booking held."))
    return update


def detail(s):
    if s.get("simulate_failure"):
        raise TimeoutError("Injected extractor timeout for the failed-trace drill")
    log = list(s["transcript"])
    change = dict(path=s["path"] + ["detail"], transcript=log)
    text, question = s["reply"], s["question"]
    if not question and ("?" in text or re.search(r"how much|कितना|what is|can i pay", text, re.I)):
        question, text = text, ""
    if question:
        source, response = answer(question)
        log.append(response)
        change["source"] = source
        if not source:
            change.update(outcome("unknown_faq", "No verified FAQ answer. Human review required."))
            return change
    try:
        change["details"] = extract(text)
    except Exception as err:
        change.update(outcome("extract_error", f"Extraction failed ({type(err).__name__}). Booking held."))
    return change


def decision(s):
    vid = s["visit"]
    roster = dict(s["roster"])
    result = dict(path=s["path"] + ["decision"], roster=roster)
    if s.get("action"):
        if s["action"] == "cancelled":
            result["released"] = roster.pop(vid)
        return result
    d = s["details"]
    missing = [k for k in ("problem", "landmark", "slot") if not d.get(k)]
    if missing:
        return {**result, **outcome("unclear", "Please clarify " + ", ".join(missing) + ". Visit held.")}
    old, target = roster[vid], d["slot"]
    if old[1] == target:
        if s["key"] == "3":
            return {**result, **outcome("unchanged", "Same slot requested for a move. Please clarify.")}
        return {**result, **outcome("confirmed", f"Confirmed for {target}. All details received.", False)}
    # Prefer the original technician. Never free a slot until a replacement exists.
    for tech in dict.fromkeys([old[0], *TECHS]):
        if [tech, target] not in roster.values():
            roster[vid] = [tech, target]
            return {**result, "released": old, **outcome("rescheduled", f"Moved to {target} with {tech}. Slot available.", False)}
    alternatives = [t for t in SLOTS if t != old[1] and any([p, t] not in roster.values() for p in TECHS)]
    offer = " Options to verify: " + ", ".join(alternatives) if alternatives else ""
    return {**result, **outcome("slot_full", f"{target} full. Original reservation held." + offer)}


def handoff(s):
    return {"path": s["path"] + ["handoff"],
            "transcript": s["transcript"] + [s["reason"], "Queued for human review. No dispatch."]}


def finish(s):
    return {"path": s["path"] + ["finish"], "transcript": s["transcript"] + [s["reason"]]}


def build():
    g = StateGraph(State)
    for fn in (calling, detail, decision, handoff, finish):
        g.add_node(fn.__name__, fn)
    g.add_edge(START, "calling")
    g.add_conditional_edges("calling", lambda s: "decision" if s.get("action") else "detail",
                            ["detail", "decision"])
    g.add_edge("detail", "decision")
    g.add_conditional_edges("decision", lambda s: "handoff" if s["human"] else "finish",
                            ["handoff", "finish"])
    g.add_edge("handoff", END)
    g.add_edge("finish", END)
    return g.compile()


GRAPH = build()


def event(visit, key, reply="", question="", roster=None, **extra):
    return dict(visit=visit, key=key, reply=reply, question=question,
                roster=BOOKED if roster is None else roster, **extra)


def trials():
    return [dict(title=name, expected=want, **GRAPH.invoke(event("V05", k, text, q)))
            for name, k, text, q, want in CASES]


def plan(suppressed=(), calls=CALLS):
    roster, logs, released = dict(BOOKED), [], []
    for vid, (key, text, q) in zip(BOOKED, calls, strict=True):
        state = GRAPH.invoke(event(vid, key, text, q, roster, suppressed=vid in suppressed))
        roster = state.pop("roster")
        if state["released"]:
            released.append(state["released"])
        logs.append(state)
    # Process moved/cancelled windows after existing bookings have first choice.
    decisions = []
    for w, pref in WAIT.items():
        match = next((pair for pair in released if pair[1] == pref and pair not in roster.values()), None)
        if match:
            roster[w] = match
            released.remove(match)
        decisions.append(dict(visit=w, human=False, action="promoted" if match else "waiting",
                              reason=f"First eligible for released {pref}." if match else f"No released {pref} left."))
    return {"roster": roster, "logs": logs, "wait": decisions}
