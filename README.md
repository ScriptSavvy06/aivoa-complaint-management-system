# AI-Powered Customer Complaint Management System

Customer Complaint module of a pharmaceutical Quality Management System, for a
site manufacturing both **API** (Active Pharmaceutical Ingredients) and **FDF**
(Finished Dosage Forms).

A QA reviewer drops in a complaint email, letter or PDF. A LangGraph agent
extracts the structured fields, validates them, checks the record for
completeness, searches the existing complaint file for duplicates, classifies
the risk, proposes root cause hypotheses and a CAPA plan, and writes the
management summary — streaming its progress to the UI as it goes.

Built for the AIVOA.AI Round 1 AI Product Engineer assignment.

---

## Demo

**[▶ Download the 11-minute walkthrough (MP4, 33 MB)](https://github.com/keshavmittal09/aivoa-complaint-management-system/releases/download/v1.0/aivoa-complaint-system-demo.mp4)**

Every implemented feature, demonstrated one at a time. It was recorded by
driving the real application with Playwright — nothing is mocked, and three
genuine LangGraph runs happen inside it against the live Groq models and a live
database. There is no audio; each step is explained by an on-screen caption.

The recorder is in [`tools/demo/`](tools/demo/) and is re-runnable, so the
walkthrough can be regenerated whenever the UI changes.

---

## Table of contents

- [Demo](#demo)

- [Stack](#stack)
- [Quick start](#quick-start)
- [What it does](#what-it-does)
- [Architecture](#architecture)
- [The LangGraph pipeline](#the-langgraph-pipeline)
- [Design decisions worth explaining](#design-decisions-worth-explaining)
- [Sample documents](#sample-documents)
- [API reference](#api-reference)
- [Tests](#tests)
- [Project layout](#project-layout)

---

## Stack

Every item below is a requirement of the brief.

| Layer | Choice |
| --- | --- |
| Frontend | React 18 + **Redux Toolkit** (Vite) |
| Backend | Python + **FastAPI** |
| AI agent framework | **LangGraph** |
| LLMs | **Groq** — `llama-3.1-8b-instant` (extraction, completeness, summary) and `llama-3.3-70b-versatile` (risk, root cause, CAPA, copilot) |
| Database | **PostgreSQL** via SQLAlchemy (MySQL supported by swapping the URL) |
| Font | **Google Inter** |

### A note on `gemma2-9b-it`

The brief specifies `gemma2-9b-it` for the fast tier. **Groq has decommissioned
that model** — the API now returns:

```
400 model_decommissioned: The model `gemma2-9b-it` has been decommissioned
and is no longer supported.
```

The fast tier therefore runs on **`llama-3.1-8b-instant`**, Groq's documented
successor and the same class of model: small, fast, instruction-tuned. The heavy
tier is `llama-3.3-70b-versatile` exactly as the brief specifies.

Rather than just editing a string, `services/llm.py` treats provider
retirement as a runtime condition. A `model_decommissioned` response is caught,
the dead model is recorded so the discovery is paid for once per process, the
call is retried on `GROQ_MODEL_FALLBACK`, and the substitution is logged at
`ERROR` so an operator knows the configuration needs updating. The reviewer's
intake completes either way.

Set `GROQ_MODEL_FAST=gemma2-9b-it` in `.env` if Groq ever reinstates it.

---

## Quick start

Prerequisites: Python 3.10+, Node 18+, Docker (or any PostgreSQL/MySQL server),
and a free Groq API key from <https://console.groq.com/keys>.

### 1. Database

```bash
docker compose up -d
```

Starts PostgreSQL 16 on **host port 5433**. Port 5433 rather than 5432 is
deliberate — many machines already run a local PostgreSQL, and a silent bind
clash on 5432 is unpleasant to debug.

Already have a database? Skip this and point `DATABASE_URL` at it. Any
SQLAlchemy-supported PostgreSQL or MySQL URL works:

```
postgresql+psycopg://user:pass@host:5432/aivoa_qms
mysql+pymysql://user:pass@host:3306/aivoa_qms
```

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

cp .env.example .env            # then add your GROQ_API_KEY
python -m app.seed              # load six historical complaints
python sample_data/make_pdf_samples.py   # generate the demo PDFs

uvicorn app.main:app --reload --port 8000
```

Tables are created automatically on first boot. Interactive API docs at
<http://127.0.0.1:8000/docs>.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to the backend, so there is no
API base URL to configure and no CORS preflight on the SSE stream.

### 4. Try it

Switch the assistant to **Upload document**, drop in
`backend/sample_data/complaint_email_metformin.eml`, and press
**Extract & Assess with AI**.

That sample is the interesting one: it reports the same defect on the same batch
(`MF-2426-088`) as seeded complaint `CMP-2026-0003`, filed by a different
customer — so duplicate detection fires at ~94%, and the risk assessment sees
the recurrence and takes it into account.

---

## What it does

### Core workflow

1. **Ingest** — drag & drop a PDF, DOCX, TXT or EML (≤10 MB), or paste the
   complaint text directly. Text is extracted and returned immediately, before
   any LLM call, so the reviewer gets fast confirmation that the file was read.
2. **Extract** — `llama-3.1-8b-instant` pulls the form fields out of the document under
   a strict JSON contract, with a per-field confidence score and a verbatim
   quote of the source text it used.
3. **Validate** — dates are parsed day-first, quantities split into number and
   unit, categorical values snapped onto the controlled vocabulary, and
   cross-field rules applied (expiry after manufacture, no future complaint
   dates).
4. **Populate** — the form fills in live. Every AI-supplied value carries an
   **AI** badge with its confidence; hovering shows the exact sentence it came
   from. The badge disappears the moment a human edits the field.
5. **Assess** — completeness, duplicates, risk, root cause, CAPA and summary,
   with the progress bar driven by real LangGraph node completions.
6. **Save** — the complaint and its assessment are written to PostgreSQL with a
   full audit trail.

### AI features

All six suggested bonus features are implemented, plus three more.

| Feature | How it works |
| --- | --- |
| **AI field extraction** | 8B model under a strict JSON contract with per-field confidence and source evidence |
| **Complaint Completeness Checker** | Deterministic check against 21 CFR 211.198(b) mandatory fields, plus an LLM judgement on whether the narrative is investigable |
| **Duplicate Complaint Detection** | Deterministic weighted scoring over batch, product, customer, defect type, narrative similarity and recency — no LLM |
| **AI Risk Classification** | ICH Q9 framing: level, 0–100 score, severity of harm, probability, detectability, patient safety and GMP impact |
| **Root Cause Recommendation** | 3–4 ranked hypotheses in 6M (Ishikawa) categories, each naming the record that would confirm or rule it out |
| **CAPA Recommendation** | Correction / corrective / preventive split with an effectiveness check |
| **Complaint Summary** | Management summary for the complaint file and quality review |
| **Regulatory reportability** *(extra)* | Field Alert Report assessment under 21 CFR 314.81(b)(1)(ii), with a stated rationale |
| **AI Copilot chat** *(extra)* | Grounded Q&A over the current complaint, its assessment and the source document |
| **Audit trail** *(extra)* | Append-only log attributing every value to a human or to the model that produced it |

---

## Architecture

```
                                       ┌──────────────────────────────┐
  React + Redux Toolkit                │  FastAPI                     │
  ┌────────────────────────┐           │                              │
  │ ComplaintForm          │◀──apply───│  /api/intake/document        │
  │ IntakeAssistant        │──upload──▶│    → pypdf / python-docx     │
  │ RiskAssessment         │           │                              │
  │ CopilotChat            │──POST────▶│  /api/intake/analyze  (SSE)  │
  │ ComplaintRegister      │◀──stream──│    → LangGraph pipeline      │
  └────────────────────────┘           │                              │
        store/                         │  /api/complaints/*           │
        ├── complaintSlice             │  /api/copilot                │
        ├── intakeSlice                │  /api/vocabularies           │
        ├── copilotSlice               └──────────────┬───────────────┘
        └── uiSlice                                   │
                                        ┌─────────────┴──────────────┐
                                        │  PostgreSQL (SQLAlchemy)   │
                                        │  complaints · assessments  │
                                        │  chat_messages · audit_logs│
                                        └────────────────────────────┘
```

### Redux state

| Slice | Owns |
| --- | --- |
| `complaintSlice` | The form, which fields the AI filled, which the human touched, the register, stats, vocabularies |
| `intakeSlice` | Source document, streaming progress, the assessment payload |
| `copilotSlice` | Chat transcript |
| `uiSlice` | Toasts |

The `touched` / `aiFilled` split in `complaintSlice` is what lets the agent fill
blanks without ever overwriting something a human typed — the rule is enforced
in the reducer *and* again server-side in the `normalize` node.

---

## The LangGraph pipeline

```
                        ┌──────────────┐
      START ───────────▶│   extract    │  llama-3.1-8b-instant
                        └──────┬───────┘
                               │  nothing extractable → END
                        ┌──────▼───────┐
                        │  normalize   │  no LLM — pure validation
                        └──────┬───────┘
                   ┌───────────┴───────────┐   ← fan-out, concurrent
        ┌──────────▼────────┐   ┌──────────▼────────┐
        │ check_completeness│   │  scan_duplicates  │  no LLM — SQL + rapidfuzz
        └──────────┬────────┘   └──────────┬────────┘
                   └───────────┬───────────┘   ← fan-in
                        ┌──────▼───────┐
                        │ assess_risk  │  llama-3.3-70b · sees duplicate history
                        └──────┬───────┘
                        ┌──────▼───────┐
                        │   rca_capa   │  llama-3.3-70b · sees the risk verdict
                        └──────┬───────┘
                        ┌──────▼───────┐
                        │  summarize   │  llama-3.1-8b-instant
                        └──────┬───────┘
                              END
```

Why a graph rather than a sequence of function calls:

- **`check_completeness` and `scan_duplicates` are independent**, so LangGraph
  runs them in one superstep. The user waits for the slower of the two, not for
  both.
- **`assess_risk` sits after duplicate detection on purpose.** One scratched
  carton is Minor; the fourth complaint on the same batch this month is a
  systemic failure. Recurrence is fed into the risk prompt as an aggravating
  factor.
- **Two conditional edges cut cost.** A failed extraction routes straight to
  `END`, and input that yielded neither a product name nor a description (a
  blank page, an out-of-office reply) skips the four analysis calls entirely.
- **Errors are captured into state, not raised.** If the CAPA call fails, the
  reviewer still gets the extraction, the risk assessment and the duplicates,
  with an explicit note about what was unavailable.

### Streaming

`/api/intake/analyze` returns `text/event-stream`. The backend drives
`intake_graph.stream(..., stream_mode="values")` and turns each new entry in
`state["log"]` into a progress event. The progress bar is therefore a real
reflection of which nodes have finished, not a timer.

`EventSource` cannot issue a POST, so the client reads the stream off `fetch`
directly and buffers on `\n\n` boundaries — a network chunk can land mid-event.

---

## Design decisions worth explaining

**Controlled vocabularies, not free text.** `backend/app/domain.py` defines the
complaint sources, types, severities and priorities. The same lists are injected
into the extraction prompt, served to the frontend at `/api/vocabularies` to
populate the dropdowns, and enforced on the way into the database. A value the
model invents is dropped and flagged rather than stored — a complaint filed
under a category nobody trends on is invisible in the periodic quality review,
which is exactly what EU GMP Chapter 8 requires the site to produce.

**Null over a guess.** Every prompt repeats the instruction, and the normaliser
enforces it. A blank batch number gets filled in by a human; a confidently wrong
one gets trended, investigated and reported.

**Deterministic where determinism is correct.** Duplicate detection is SQL plus
weighted `rapidfuzz` scoring, not a similarity prompt. A QA reviewer needs to
see *"same batch number, same defect, filed 4 days apart"*, and needs the same
input to produce the same answer every time.

**Hard rules outrank the model.** The completeness node lets the LLM judge
narrative quality, but `ready_for_investigation` is `AND`-ed with the
deterministic mandatory-field check — the model cannot declare a record ready
while a field required by 21 CFR 211.198 is blank. Likewise, when the risk score
and risk level contradict each other, the band wins, because the label is what a
human acts on.

**Model routing.** The 8B model handles the high-volume structured work;
`llama-3.3-70b-versatile` is reserved for judgement calls and the copilot.
Running the 70B for field extraction would be slower and no more accurate. A
full run takes ~16 s, and the response records which model produced each step.

**Business invariants belong in code, not in prompts.** A complaint letter is
addressed *to* the manufacturer, so the 8B model reliably returned our own name
as the complainant on formal letters. Three rounds of prompt wording did not fix
it — the addressee is genuinely the most prominent organisation on the page. The
site can never be its own customer, so `normalize.py` enforces that: a name
matching the configured `site_organisation` is cleared, the reviewer is told
exactly why, and the completeness check pulls their attention to the empty
field. Legal suffixes and industry words (Ltd, GmbH, Pharma, Healthcare) are
stripped before comparison, or every company in the industry partially matches
every other.

**Provenance is a first-class field.** The extractor returns a verbatim quote
for every value it fills. That quote is the `title` on the AI badge, so a
reviewer can check any field against the source without reopening the document.

**No DELETE endpoint.** A complaint file is a regulated record. Status changes
supersede records; nothing is removed, and every write lands in `audit_logs`
with the actor — human or model — that made it.

---

## Sample documents

In `backend/sample_data/`. Written as real documents, with the batch number
buried in a paragraph rather than sitting on its own tidy line.

| File | Scenario | What it demonstrates |
| --- | --- | --- |
| `complaint_email_metformin.eml` | Foreign particles, batch `MF-2426-088` | **Duplicate detection at ~94%** against seeded `CMP-2026-0003`, and risk escalation on recurrence |
| `complaint_letter_levetiracetam_critical.pdf` | Glass particulate, paediatric patient exposed | **Critical** risk, `regulatory_reportable: true`, recall consideration |
| `complaint_letter_losartan_api.pdf` | Unidentified impurity peak in an API lot | API-side complaint, cross-contamination root causes, cleaning validation |
| `complaint_form_amoxicillin_api.txt` | Water content OOS, loose drum liners | Structured form layout; container closure vs transit hypotheses |
| `complaint_email_incomplete.eml` | Vague email, no batch number or dates | **Completeness checker** flagging missing mandatory fields and generating customer follow-up questions |

Regenerate the PDFs with `python sample_data/make_pdf_samples.py`.

---

## API reference

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Status and whether the Groq key is configured |
| `GET` | `/api/vocabularies` | Controlled vocabularies that drive the dropdowns |
| `POST` | `/api/intake/document` | Upload a file, get plain text back |
| `POST` | `/api/intake/analyze` | Run the agent, **SSE** progress stream |
| `GET` | `/api/intake/pipeline` | Stage list for the UI checklist |
| `POST` | `/api/complaints` | Create a complaint (+ its assessment) |
| `GET` | `/api/complaints` | List, with search / status / severity filters |
| `GET` | `/api/complaints/stats` | Dashboard counters |
| `POST` | `/api/complaints/check-duplicates` | Live duplicate lookup while typing |
| `GET` | `/api/complaints/{id}` | Single complaint with its latest assessment |
| `PATCH` | `/api/complaints/{id}` | Update; writes a field-level diff to the audit trail |
| `GET` | `/api/complaints/{id}/audit` | Audit trail |
| `POST` | `/api/complaints/{id}/assessment` | Attach a re-assessment |
| `POST` | `/api/copilot` | Ask the copilot about a complaint |
| `GET` | `/api/copilot/history/{id}` | Stored chat transcript |

---

## Tests

```bash
cd backend
.venv/Scripts/python.exe -m pytest tests -q
```

51 tests covering the parts where a plausible model output would otherwise
become a wrong value in a regulated record:

- `test_normalize.py` — day-first date parsing, quantity splitting, vocabulary
  coercion, the rule that an out-of-vocabulary value is dropped rather than
  forced onto the nearest real category, and the own-organisation guard
  (including that it does not over-match unrelated companies).
- `test_llm_json.py` — the JSON extractor, against the exact shapes small
  instruct models emit: code fences, surrounding prose, nested objects, braces
  inside strings, escaped quotes.
- `test_dedupe.py` — duplicate scoring against an in-memory SQLite database,
  including batch numbers written with different separators.

---

## Project layout

```
aivoa-complaint-system/
├── docker-compose.yml            PostgreSQL 16 on host port 5433
├── backend/
│   ├── app/
│   │   ├── main.py               FastAPI app, CORS, vocabularies
│   │   ├── config.py             Settings from .env
│   │   ├── database.py           Engine / session / Base
│   │   ├── domain.py             Controlled vocabularies + mandatory fields
│   │   ├── models.py             Complaint, AIAssessment, ChatMessage, AuditLog
│   │   ├── schemas.py            Pydantic contracts
│   │   ├── seed.py               Six historical complaints
│   │   ├── agent/
│   │   │   ├── graph.py          LangGraph topology
│   │   │   ├── nodes.py          Node implementations
│   │   │   ├── state.py          Shared state + reducers
│   │   │   └── prompts.py        Prompt contracts
│   │   ├── routers/              complaints · intake · copilot
│   │   └── services/             llm · document · normalize · dedupe
│   ├── sample_data/              Demo complaint documents
│   └── tests/
└── frontend/
    └── src/
        ├── api/client.js         REST + SSE reader
        ├── store/                Redux Toolkit slices
        └── components/           Form · IntakeAssistant · RiskAssessment ·
                                  CopilotChat · Register · Toasts
```

---

## Known limitations

- **No authentication.** A real QMS needs authenticated users and electronic
  signatures under 21 CFR Part 11. The audit trail records an actor, but that
  actor is currently a fixed placeholder.
- **No OCR.** Scanned image PDFs return a clear "paste the text instead"
  message. The brief states production-grade OCR is not required.
- **Duplicate detection scales to thousands, not millions.** Candidates are
  narrowed in SQL, then scored in Python. Beyond that, the narrative similarity
  component should move to a vector index.
- **`create_all` instead of migrations.** Fine for a demonstration; a versioned
  schema in a GxP system would need Alembic.
