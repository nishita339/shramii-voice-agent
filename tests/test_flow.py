import json
import pytest
from app.fixtures import BOOKED, CASES, CALLS
from app.flow import GRAPH, event, plan
from app.language import Details, ROOT, answer, extract

@pytest.fixture(autouse=True)
def local(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "rules")


@pytest.mark.parametrize("label,key,text,q,want", CASES)
def test_required(label, key, text, q, want):
    r = GRAPH.invoke(event("V05", key, text, q))
    assert r["action"] == want and r["human"] and r["path"][-1] == "handoff"
    assert r["roster"] == BOOKED and not r["released"]
    assert r["dnc"] == (want == "opt_out")
    assert (r["priority"] == "urgent") == (want == "urgent")
    if want == "unknown_faq":
        assert not r["source"] and "₹" not in str(r["transcript"])


def test_day():
    r = plan()
    assert r["roster"]["V05"] == ["Kabir", "16:00"]
    assert "V04" not in r["roster"]
    assert r["roster"]["W1"] == ["Asha", "11:00"]
    assert r["roster"]["W3"] == ["Kabir", "11:00"]
    assert len(set(map(tuple, r["roster"].values()))) == len(r["roster"]) == 11
    assert sum(x["human"] for x in r["logs"]) == 2
    assert r["logs"][6]["source"] == "F01"


def test_suppression():
    r = plan(["V01"])["logs"][0]
    assert not r["transcript"][0].startswith("Press") and r["action"] == "suppressed"


def test_safety_and_optout():
    r = GRAPH.invoke(event("V01", "1", "Burning smell. Don't call me."))
    assert r["priority"] == "urgent" and r["dnc"]


def test_unanswered_price():
    assert answer("How much will repair cost?")[0] is None
    assert answer("Inspection fee and repair estimate?")[0] is None
    assert answer("Inspection fee?")[0] == "F01"


def test_injected_failure():
    with pytest.raises(TimeoutError, match="Injected"):
        GRAPH.invoke(event("V01", "1", simulate_failure=True))


def test_samples():
    rows = (ROOT/"data/training.jsonl").read_text(encoding="utf8").splitlines()
    assert len(rows) == 10
    for line in rows:
        r = json.loads(line)
        assert extract(r["input"]) == Details.model_validate(r["output"]).model_dump()


def test_bad_extractor(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "invalid")
    assert GRAPH.invoke(event("V01", *CALLS[0]))["action"] == "extract_error"


def test_langchain_request_and_guard(monkeypatch):
    """Exercise actual LangChain serialization + parsing with a stub HTTP transport."""
    import httpx
    import langchain_openai
    original = langchain_openai.ChatOpenAI

    def respond(req):
        payload = json.loads(req.content)
        fmt = payload["response_format"]
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"]
        assert payload["messages"][-1]["content"] == "AC leaks, near Park, 9 am"
        data = {"problem":"AC leaks", "landmark":"invented gate", "slot":"11:00"}
        return httpx.Response(200, json={
            "id":"chatcmpl-test", "object":"chat.completion", "created":1, "model":"test",
            "choices":[{"index":0,"finish_reason":"stop",
                        "message":{"role":"assistant","content":json.dumps(data)}}]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setenv("EXTRACTOR", "openai")
        monkeypatch.setattr(langchain_openai, "ChatOpenAI",
            lambda **kw: original(api_key="mock", http_client=http, **kw))
        assert extract("AC leaks, near Park, 9 am") == {"problem":"AC leaks", "landmark":None, "slot":None}
