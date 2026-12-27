"""Only run against a disposable mock database."""
import os
import pytest
import psycopg
from app.store import simulate, connect, TOMORROW, mongo, flush
from app.fixtures import CALLS
pytestmark = pytest.mark.skipif(os.getenv("TEST_DB") != "1", reason="Set TEST_DB=1 on a demo DB")


def test_databases():
    r = simulate()
    assert len(r["schedule"]) == 11 and sum(x["dispatch"] for x in r["schedule"]) == 9
    assert len(r["handoffs"]) == 2 and r["sample"]["details"]["slot"] == "09:00"
    with connect() as db:
        rows = db.execute("SELECT * FROM call_responses WHERE event_id LIKE %s", (r["run"]+"%",)).fetchall()
        assert len(rows) == 18 and {None, "7"} <= {x["keypress"] for x in rows}
        assert not db.execute("SELECT * FROM outbox").fetchall()
        day = db.execute(TOMORROW).fetchone()["day"]
        with pytest.raises(psycopg.errors.UniqueViolation) as exc:
            with db.transaction():
                db.execute("INSERT INTO schedule VALUES(%s,'Asha','09:00','V04',true,'collision')", (day,))
        assert exc.value.diag.constraint_name == "schedule_pkey"
    flush()
    with mongo() as c:
        assert c.repair.calls.count_documents({"run": r["run"]}) == 22


def test_opt_out_persists():
    calls = list(CALLS)
    calls[0] = ("1", "Do not call me again", "")
    try:
        assert simulate(calls)["logs"][0]["action"] == "opt_out"
        assert simulate()["logs"][0]["action"] == "suppressed"
    finally:
        with connect() as db:
            db.execute("UPDATE customers SET do_not_call=false WHERE id='V01'")
        simulate()
