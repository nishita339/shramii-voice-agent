# Repair Desk · Shramii Voice AI Agent

**Nishita Singh** · Python 3.12 · LangGraph · LangChain · PostgreSQL · MongoDB

A text simulation for tomorrow’s repair visits. All customers and prices are fictional. Nothing dials a phone. The example starts with ten bookings, three technicians and four pre-approved waitlist customers. The reference run produces **9 dispatchable visits, 2 holds and 1 open window**.

[Three-minute demo](docs/Nishita_Singh_Qwen_Demo.mp4) · [Flow diagram](docs/flow.pdf) · [One-page integration design](docs/integration.pdf) · [Eight cases](results/cases.md) · [10 JSONL pairs](data/training.jsonl)

| Evidence | Result |
|---|---|
| [Ollama run](results/ollama.json) | 8/8 scenarios matched. Qwen extracted English, Hindi and Hinglish details. |
| [Baseline run](results/run.json) | 18/18 automated tests passed, including PostgreSQL and MongoDB checks. |
| [Successful LangSmith trace](https://aws.smith.langchain.com/public/fb164e40-76df-44fe-81d7-ed5e5d1d0e6e/r) | Qwen confirmation with a valid slot and landmark. |
| [Failed LangSmith trace](https://aws.smith.langchain.com/public/c2b078ba-bf97-4078-9a3b-f901180b0dad/r) | Deliberate timeout at the detail node before inference. |

Neha asks to move a visit from 11:00 to 16:00. The model extracts “City Hospital ke paas” from her Hinglish reply. The scheduler checks Kabir’s availability before releasing the original time. The FAQ confirms the ₹249 inspection fee. The agent leaves the final repair price to a human.

The captioned MP4 is an edited walkthrough of recorded results, including a stored Hindi document from the baseline. Download the video if GitHub displays a file preview instead of a player.

## Run on Ubuntu or WSL2

Use a clean directory with Python 3.12, venv and Docker Compose v2. For WSL, start Docker Desktop with integration for your Ubuntu distribution. All commands run from the repository root. Keep the demo databases separate from other data.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
python -m pytest -q
python -m app call
```

Use key 3 and type `Cooler leaks, near Lake Gate, 4 pm`. Press Enter to skip the FAQ. Try `फ्रिज ठंडा नहीं करता, मंदिर के पास, सुबह 11 बजे` with key 1. For no answer, press Enter at the keypad prompt. The single-call preview and the following two commands need no database or API key.

```bash
python -m app preview
python -m app cases
```

### Reproduce the Qwen run

Ollama must be running locally at 127.0.0.1:11434. The tested model is Qwen 2.5 7B Instruct Q4_K_M. Skip the pull if it already appears in `ollama list`. The model download is approximately 4.7 GB.

```bash
ollama pull qwen2.5:7b-instruct-q4_K_M
python -m app.verify_ollama
EXTRACTOR=ollama LANGSMITH_TRACING=false python -m app call
```

For the interactive example choose 3, then enter `Mere cooler se paani leak ho raha hai, City Hospital ke paas, 4 pm` followed by `What is the inspection fee?`. Expect V05 to move to Kabir at 16:00 with F01 as the FAQ source. Outputs can vary by model version.

LangChain’s ChatOpenAI adapter calls Ollama's local OpenAI-compatible endpoint. The client uses a local placeholder as the key. No paid API credential is required for this path. The model extracts fields and verifies a retrieved answer. Python checks the literal evidence, consent, capacity and dispatch decision. Setting LANGSMITH_TRACING=true exports trace data, even during local inference.

### Full simulation with storage

```bash
docker compose up -d --wait
EXTRACTOR=rules TEST_DB=1 python -m pytest -q
# With Ollama running
EXTRACTOR=ollama LANGSMITH_TRACING=false python -m app.demo
# For a baseline walkthrough use python -m app.demo
```

Use Enter for next, b for back and q to quit. A wide UTF-8 terminal works best. The walkthrough reads both databases. For machine-readable output run `python -m app run`. Use `python -m app call --save` to replace the V05 input and replay the batch. A saved opt-out persists for that synthetic customer. Use a fresh demo database for a clean baseline. The integration tests change the mock data, including resetting the V01 test flag. Never run them on real bookings.

Each full run recomputes the same fictional day from the fixture, replaces that date’s schedule transactionally and appends uniquely identified audit events. It processes ten planned calls and eight isolated case probes. Probe IDs contain `:probe:` and their MongoDB kind is `probe`. Probes never update real-day contact flags. Preview commands intentionally have no side effects.

### Extraction modes and RAG

- `EXTRACTOR=rules` is the deterministic, key-free baseline used for results/run.json and regression tests. It uses LangChain runnables, a Pydantic parser, lexical retrieval and a source-tagged response template. It makes no hosted model calls.
- For the optional **hosted model**, set `EXTRACTOR=openai`, `OPENAI_API_KEY` and a compatible `OPENAI_MODEL` in .env. Run `python -m app call` first, then the full demo. A LangChain ChatPromptTemplate feeds ChatOpenAI.with_structured_output with a strict schema. The problem and landmark must appear in the input, and the slot must match an exact recognized time. Model errors hold the booking. API use may cost money. The automated test uses an HTTP stub, not live credentials.
- [FAQ and prices](data/faq.json) has four source records. The retriever ranks normalized aliases by token Jaccard similarity, requires at least 0.8 and rejects extra unsupported terms. In model mode a second prompt asks for an exact supported quote. A changed quote or retrieval miss goes to a person. In rules mode the response template quotes the retrieved passage directly. Try `What is the inspection fee?` (F01, ₹249) versus `How much will the repair cost?` (no quote). This deliberately favors precision over coverage.
- The rules parser handles common Hindi, English and Hinglish phrases in the examples. Use commas between the problem, landmark and time. It can miss paraphrases. Each simulated call supports one keypad turn, one detail reply and an optional question. The JSONL samples use input/output pairs. No model was fine-tuned.

## How a decision is made

```mermaid
flowchart TD
  A[Calling] -->|1 or 3| B[Detail and FAQ]
  A -->|Other outcome or override| C[Decision]
  B --> C
  C -->|Needs review| D[Human queue]
  C -->|Resolved| E[Finish]
```

[app/flow.py](app/flow.py) defines a typed graph state, two conditional routes and a human handoff node. Urgency and do-not-call override ordinary processing. A human case is a durable record with a reason and priority. No staff notification service or interactive staff resume is implemented. Human cases hold capacity and prevent dispatch. Opt-out stops calls without cancelling a visit. A suppressed contact has no new call event.

- Times are 09:00, 11:00, 14:00 and 16:00 IST. Each technician can serve one visit per window. The date is tomorrow in Asia/Kolkata. This demo considers only same-day moves, with no travel or skill constraints. A different preferred time on key 1 is interpreted as a move request.
- Existing reservations count from the start. The decision node prefers the original technician, tries others, and frees the old time only after a successful move. A cancellation also releases a time. Unclear input never implies consent. A full slot gets a nonbinding alternative when available.
- After existing visits, the planner scans the waitlist in order for exact, pre-approved matches to released slots. It skips incompatible entries without losing their place. Newly vacant capacity that was never booked is left open. The batch is deterministic, not a global route optimizer.

## Data and proof

PostgreSQL keeps customer consent, visits, technicians, ordered waitlist entries, call outcomes and the current schedule. Foreign keys, transactions and SQL joins suit these relationships. A day-scoped advisory lock serializes demo rewrites. A primary key on (day, tech, slot) protects against concurrent double booking. UNIQUE(day, visit) also prevents one visit occupying two windows. A cancellation has a visit row but no schedule row. Filter dispatch=true for the field team.

MongoDB stores evolving transcripts, nested details, source references, routing paths and decision history. PostgreSQL also stores pending JSON temporarily in the outbox. If MongoDB is down, SQL commits first. Restore MongoDB and run `python -m app flush`. Upsert by event ID makes replay safe. In production, run the outbox worker independently and keep network calls outside the scheduling lock. See [integration design](docs/integration.pdf) for proposed APIs, webhooks and failure policy.

```bash
docker compose exec -T postgres psql -U repair -d repair -c '\d schedule'
docker compose exec -T postgres psql -U repair -d repair < app/schedule.sql
docker compose exec -T mongo mongosh repair --quiet --eval 'db.calls.findOne({kind:"day",visit:"V02"})'
docker compose exec -T mongo mongosh repair --quiet --eval 'db.calls.find({kind:"day",human:true},{visit:1,reason:1,priority:1,_id:0}).toArray()'
docker compose stop
```

[Schema](app/schema.sql) · [Tomorrow’s SQL](app/schedule.sql) · [All human cases](app/handoffs.js). Add the run ID to a MongoDB filter to isolate one replay. [Reference results](results/run.json) include one saved call and the exact day-level handoffs.

## Two LangSmith traces

Create a LangSmith API key in your account. Set LANGSMITH_TRACING=true, LANGSMITH_API_KEY and LANGSMITH_PROJECT in .env. Use the endpoint for your workspace if it differs from the default. Keep keys out of Git. Use synthetic data only.

```bash
EXTRACTOR=ollama python -m app.traces
```

This runs a confirmation and an intentionally injected extractor timeout, waits for upload and verifies both remote statuses. The timeout is a controlled failure inside the detail node. It bypasses the normal exception-to-handoff path only during this drill. A successfully handled invalid key is not a failed trace. To generate **public, read-only links** for a fresh pair of synthetic runs, use the following command only if sharing is permitted in your workspace.

```bash
EXTRACTOR=ollama python -m app.traces --share
```

The public traces above were generated with synthetic inputs. The files [local success](results/local-success.json) and [local failure](results/local-failure.json) are offline diagnostics from `python -m app.diagnostics`. They do not replace the hosted links.

## Verification and limitations

The reference tests ran with Python 3.12, PostgreSQL 16.2 and MongoDB 7.0.14 on local servers. [Test log](results/tests.txt). Docker Compose is provided for repeatable setup. Local Qwen inference needs Ollama. Hosted tracing needs a LangSmith account. The pinned SDK emits deprecation warnings for read_run and share_run. Migrate these calls before upgrading to a version that removes them. No production integration, speech recognition, outbound calling or human staffing is claimed. AI coding assistance was used to develop the prototype and test materials.
