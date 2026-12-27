"""PostgreSQL owns dispatch. An outbox bridges the independent MongoDB write."""
import os
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pymongo import MongoClient
from .fixtures import BOOKED, CUSTOMERS, WAIT, TECHS
from .flow import plan, trials
from .language import ROOT

SCHEMA = (ROOT / "app/schema.sql").read_text()
QUERY = (ROOT / "app/schedule.sql").read_text()
TOMORROW = "SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date + 1 AS day"


def connect():
    return psycopg.connect(os.environ.get("PG_URL", "postgresql://repair:localdemo@127.0.0.1:55432/repair"),
                           row_factory=dict_row, connect_timeout=4)


def mongo():
    return MongoClient(os.environ.get("MONGO_URL", "mongodb://127.0.0.1:57017"),
                       serverSelectionTimeoutMS=4000, timeoutMS=6000)


def write_batch(db, day, batch, run, cases):
    for tech in TECHS:
        db.execute("INSERT INTO technicians VALUES (%s) ON CONFLICT DO NOTHING", (tech,))
    for vid, name in CUSTOMERS.items():
        db.execute("INSERT INTO customers(id,name) VALUES(%s,%s) ON CONFLICT DO NOTHING", (vid, name))
    db.execute("DELETE FROM schedule WHERE day=%s", (day,))
    for row in batch["logs"] + batch["wait"]:
        vid = row["visit"]
        original = BOOKED.get(vid, [None, None])
        db.execute("""INSERT INTO visits VALUES(%s,%s,%s,%s,%s,%s)
                       ON CONFLICT(day,id) DO UPDATE SET status=excluded.status""",
                   (day, vid, vid, *original, row["action"]))
        if vid in WAIT:
            db.execute("""INSERT INTO waiting_list VALUES(%s,%s,%s,%s,%s)
                        ON CONFLICT(day,visit) DO UPDATE SET status=excluded.status""",
                       (day, vid, list(WAIT).index(vid)+1, WAIT[vid], row["action"]))
        if row.get("dnc"):
            db.execute("UPDATE customers SET do_not_call=true WHERE id=%s", (vid,))
        if vid in batch["roster"]:
            db.execute("INSERT INTO schedule VALUES(%s,%s,%s,%s,%s,%s)",
                       (day, *batch["roster"][vid], vid, not row["human"], row["reason"]))
    # Fixture probes are clearly labelled and cannot alter dispatch or contact preferences.
    for i, row in enumerate(batch["logs"] + batch["wait"] + cases):
        kind = "probe" if "expected" in row else "day"
        uid = f"{run}:{kind}:{i}"
        if "key" in row and row["action"] != "suppressed":
            db.execute("INSERT INTO call_responses VALUES(%s,%s,%s,%s,%s,%s,now())",
                       (uid, day, row["visit"], row["key"], row["action"], row["reason"]))
        doc = {k: v for k, v in row.items() if k != "roster"}
        doc.update(_id=uid, run=run, day=str(day), kind=kind)
        db.execute("INSERT INTO outbox VALUES(%s,%s)", (uid, Jsonb(doc)))


def flush():
    with connect() as db, mongo() as client:
        calls = client.repair.calls
        calls.create_index([("run", 1), ("kind", 1), ("human", 1)])
        for row in db.execute("SELECT * FROM outbox FOR UPDATE SKIP LOCKED").fetchall():
            calls.replace_one({"_id": row["event_id"]}, row["payload"], upsert=True)
            db.execute("DELETE FROM outbox WHERE event_id=%s", (row["event_id"],))


def report(run):
    with connect() as db, mongo() as client:
        schedule = db.execute(QUERY).fetchall()
        calls = client.repair.calls
        filt = {"run": run, "kind": "day"}
        sample = calls.find_one({**filt, "visit": "V02"})
        handoffs = list(calls.find({**filt, "human": True}, {"_id": 0, "visit": 1, "action": 1,
                                                            "reason": 1, "priority": 1}))
        return dict(schedule=schedule, sample=sample, handoffs=handoffs, query=QUERY, schema=SCHEMA)


def simulate(calls=None):
    run = str(uuid4())
    with connect() as db:
        db.execute(SCHEMA)
        day = db.execute(TOMORROW).fetchone()["day"]
        db.execute("SELECT pg_advisory_xact_lock(%s)", (day.toordinal(),))
        suppressed = {r["id"] for r in db.execute("SELECT id FROM customers WHERE do_not_call")}
        batch = plan(suppressed, **({"calls": calls} if calls is not None else {}))
        cases = trials()
        write_batch(db, day, batch, run, cases)
    flush()
    return {**batch, **report(run), "cases": cases, "run": run, "day": str(day)}
