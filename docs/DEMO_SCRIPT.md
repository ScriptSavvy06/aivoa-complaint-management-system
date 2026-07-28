# Demo video scripts

The brief asks for **two videos**. Video 1 is the product working. Video 2 is
the code walkthrough. Keep each to 5–10 minutes.

Before recording, in three terminals:

```bash
docker compose up -d
cd backend  && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev
```

Confirm the header shows **Groq · llama-3.1-8b-instant** in green. If it shows
"GROQ_API_KEY not set", the AI calls will fail on camera.

Have an answer ready for "why not gemma2-9b-it, which we specified?" — Groq
decommissioned it. Raise it yourself rather than waiting to be asked; the
handling is in `services/llm.py` and it reads as diligence, not deviation.

Reset to a clean state before each take:

```bash
docker compose down -v && docker compose up -d
cd backend && python -m app.seed
```

---

## Video 1 — Working demonstration (~7 min)

### 0:00 · What this is (45 s)

> "This is the Customer Complaint module of a pharmaceutical Quality Management
> System, for a site that makes both APIs and finished dosage forms.
>
> When a customer reports a defect, a QA person has to open a complaint record.
> Under 21 CFR 211.198 that record has to carry the product, the strength, the
> lot number, the complainant and the nature of the complaint — and it has to be
> classified for risk quickly, because if the product is already in the market
> the site may have a Field Alert Report obligation within three working days.
>
> Today someone reads the email and retypes all of it. That is the job I've
> automated."

Point at the header: complaints on file, open, critical, reportable.

### 0:45 · The duplicate scenario (2 min 30 s)

Scroll to the **Complaint Register**. Point out `CMP-2026-0003` — Metformin,
batch `MF-2426-088`, foreign matter, under investigation.

> "Keep that batch number in mind."

Upload `backend/sample_data/complaint_email_metformin.eml`. Note the toast:
*"Read complaint_email_metformin.eml (1,961 characters)"*.

> "That came back instantly — the file is parsed before any model is called, so
> I know it was read before I spend a second waiting."

Press **Extract & Assess with AI**. Narrate the stage checklist as it fills:

> "That progress bar is driven by the LangGraph nodes themselves, not a timer.
> Extract, then validate — that step has no model in it at all. Then completeness
> and duplicate detection light up together, because they don't depend on each
> other and the graph runs them concurrently. Then risk, then root cause and
> CAPA, then the summary."

When the form populates:

> "Every field the AI filled has an AI badge with its confidence."

Hover one badge to show the source quote.

> "That tooltip is the exact sentence from the email that the value came from. A
> reviewer can verify any field without reopening the document."

Click into **Customer Name**, type a character.

> "The badge is gone. Once a human touches a field it is theirs, and if I re-run
> the analysis the agent will not overwrite it."

### 3:15 · Risk assessment (1 min 30 s)

Scroll to **AI Copilot Risk Assessment**, **Risk Assessment** tab.

Point at the score, then patient safety impact, GMP systems implicated, and the
regulatory reportability panel.

> "It's assessed as not reportable — no patient was exposed and the stock was
> withdrawn — and it says why. Compare that with the Levetiracetam sample later,
> where a child was exposed and this panel goes red."

Read one or two immediate actions.

### 4:45 · Completeness and duplicates (1 min 15 s)

**Completeness & Duplicates** tab.

> "Completeness is scored deterministically against the mandatory fields from
> 21 CFR 211.198(b). The narrative judgement on top of it is the model's."

Then the duplicate card:

> "This is the interesting one. It has found `CMP-2026-0003` at 94% — same batch,
> same product, same defect type, filed within 30 days, and 72% narrative
> similarity. Two different customers reporting the same lot.
>
> That is not a model call. It's a SQL query and weighted fuzzy scoring, so it's
> explainable and it gives the same answer every time. And it runs *before* the
> risk node — the risk assessment is told about the recurrence, because the
> second complaint on a lot means something different from the first."

### 6:00 · Root cause, CAPA, copilot (1 min)

**Root Cause & CAPA** tab — read the top hypothesis and its "Verify by" line.

> "Every hypothesis names the record that confirms or rules it out. And CAPA is
> split properly — correction contains the affected stock, corrective action
> removes the cause, preventive action stops it happening on another line."

Ask the copilot: *"Is this reportable to the regulator?"*

### 7:00 · Save (30 s)

Press **Save Complaint** → note the complaint number. In the register, click
**Audit trail**.

> "The record was created, and separately the trail attributes the pre-filled
> fields to `langgraph.intake_agent` rather than to me. In a GxP system you have
> to be able to show what a human authored versus what they accepted from a
> machine."

**Optional 45 s:** run `complaint_email_incomplete.eml` to show the completeness
checker flagging missing mandatory fields and generating follow-up questions,
and `complaint_letter_levetiracetam_critical.pdf` for a Critical + reportable
verdict.

---

## Video 2 — Code walkthrough (~8 min)

Follow one request end to end. Resist the temptation to tour the repo.

### 0:00 · The request (30 s)

> "I'll follow a single upload from the browser to the database."

### 0:30 · Frontend (2 min)

`frontend/src/components/IntakeAssistant.jsx` — the dropzone dispatches
`uploadDocument`.

`frontend/src/store/intakeSlice.js` — `runAnalysis`:

> "Before it calls the backend it collects `prefilled` — the fields the reviewer
> already typed, taken from the `touched` map. That's how the agent knows what
> not to overwrite."

`frontend/src/api/client.js` — `streamAnalysis`:

> "`EventSource` can't do a POST and I need to send a JSON body, so I read the
> stream off `fetch`. The buffering matters: a network chunk can land in the
> middle of an event, so I only consume up to the last complete `\n\n` and keep
> the remainder."

Back in the slice — each event is dispatched; on `result` it also dispatches
`applyExtraction`, which is the reducer that skips touched fields.

### 2:30 · API layer (1 min)

`backend/app/routers/intake.py`:

> "Two endpoints, not one. `/document` parses the file and returns immediately.
> `/analyze` runs the agent and streams. That split is why the user gets
> confirmation in 200 milliseconds instead of staring at a spinner."

Show `_stream_analysis`:

> "`stream_mode="values"` hands back the whole accumulated state after each
> superstep. New entries in `state["log"]` are exactly the nodes that just
> finished. And the progress is clamped to be monotonic, because the parallel
> branches finish in whichever order they finish."

### 3:30 · The graph (2 min)

`backend/app/agent/graph.py` — walk the ASCII diagram, then the two conditional
edges.

> "Two things I'd point out. The fan-out: completeness and duplicates have no
> dependency on each other, so LangGraph runs them in one superstep. And risk is
> deliberately downstream of duplicate detection, so recurrence can escalate it.
>
> The conditional edges are cost control. If extraction fails we go straight to
> END. If the input produced no product name and no description — an
> out-of-office reply, a blank page — we skip four LLM calls."

`state.py`:

> "`log`, `warnings` and `models_used` need reducers, because the two parallel
> nodes both write them and LangGraph rejects a concurrent write otherwise."

### 5:30 · Nodes and the safety layer (2 min)

`nodes.py` → `extract_fields`, then `normalize`.

> "`normalize` has no model in it. It's the layer that stands between the LLM and
> the database."

`services/normalize.py`:

> "Numeric dates are parsed day-first, because 03/06/2026 on an Indian or EU
> batch record is 3 June, and reading it as 6 March puts an expiry date in the
> wrong quarter.
>
> `coerce_enum` snaps values onto the controlled vocabulary — OOS, out-of-spec
> and Out of Specification all land on the one term the trending report groups
> by. And below the threshold it returns `None` rather than forcing a match. A
> blank field gets filled in by a human; a wrong category gets trended."

`services/llm.py` → `extract_json_object`:

> "gemma2 doesn't reliably honour Groq's JSON mode, so this degrades: native JSON
> mode, then brace-balanced extraction, then one repair round-trip. It tracks
> string state, because a description containing a brace breaks a naive slice."

`completeness_check`:

> "The LLM judges the narrative, but `ready_for_investigation` is AND-ed with the
> deterministic check. The model cannot declare a record ready while a field
> required by 21 CFR 211.198 is blank."

### 7:30 · Persistence and tests (1 min)

`routers/complaints.py`:

> "No DELETE endpoint — a complaint file is a regulated record. And the AI's
> contribution is audited separately from mine."

`pytest tests -q` → 51 passing.

> "These cover the places where a plausible model output becomes a wrong value in
> a regulated record. The vocabulary test actually caught a real bug — the fuzzy
> matcher was case-sensitive, so 'foreign matter' scored below threshold against
> 'Contamination - Foreign Matter' and was being dropped."

### 8:30 · Close (30 s)

> "If I took this further: authentication and Part 11 electronic signatures,
> Alembic migrations, a vector index for narrative similarity at scale, and a
> human-in-the-loop interrupt in the graph so low-confidence fields pause for
> review before the assessment runs."

---

## Questions you should be ready for

**Why LangGraph and not a sequence of function calls?**
Parallel supersteps for the independent checks, conditional edges for cost
control, per-node state with reducers, and a topology that's inspectable. The
graph is also where a human-in-the-loop interrupt would go.

**Why is duplicate detection not an LLM call?**
It has to be explainable and reproducible. A reviewer needs "same batch, same
defect, 4 days apart", and the same input must give the same answer. It's also
cheaper and faster, and it runs on every intake.

**Why two models?**
Extraction is high-volume and mechanical — `gemma2-9b-it` is fast and accurate
enough. Risk, root cause and CAPA are judgement calls needing a bigger context
window, so those go to `llama-3.3-70b-versatile`.

**The brief said gemma2-9b-it. Why aren't you using it?**
Groq decommissioned it — the API returns `model_decommissioned`. The fast tier
runs `llama-3.1-8b-instant`, Groq's documented successor and the same class of
model. `services/llm.py` catches the retirement at runtime, records the dead
model, retries on a fallback and logs it at ERROR, so an intake still completes
if a model is retired while the app is running.

**Where did the 8B model actually fail, and what did you do?**
Three places. It took the contact person as the customer, and the observation
date as the complaint date — both fixed by tightening the prompt contract. The
third it would not learn: on formal letters it returned *our own* company as the
complainant, because the addressee is the most prominent organisation on the
page. The site can never be its own customer, so that one is enforced in
`normalize.py` instead — the value is cleared, the reviewer is told why, and the
completeness check flags the empty field. Knowing which failures to fix with a
prompt and which to fix with code is the actual lesson there.

**What happens when the model hallucinates a complaint type?**
`coerce_enum` fuzzy-matches it against the controlled vocabulary. Below the
threshold the value is dropped, a warning is raised in the UI, and the reviewer
picks from the dropdown.

**How do you stop it overwriting what the reviewer typed?**
Twice. The `applyExtraction` reducer skips touched fields, and the `normalize`
node re-applies `prefilled` over the extraction server-side.

**What if a node fails mid-run?**
Nodes capture errors into `state["errors"]` instead of raising. A failed CAPA
call still leaves the reviewer the extraction, the risk assessment and the
duplicates, with an explicit note about what was unavailable.

**Where would you take it next?**
Part 11 signatures, Alembic, vector search for narrative similarity, a
human-in-the-loop interrupt for low-confidence fields, and trending across
complaints to feed the Annual Product Quality Review.
