# Automated demo recorder

Drives the real application in a scripted browser and records the session, with
an on-screen caption bar explaining each step. Nothing is mocked — it runs
against the live FastAPI backend, the live LangGraph agent and the live
PostgreSQL database, so what you see is what the system actually does.

## What it produces

```
output/
├── aivoa-complaint-system-demo.webm     the recording
├── aivoa-complaint-system-demo.mp4      after running to-mp4.mjs
└── screenshots/                         ~20 stills at the key moments
```

## Running it

The full stack must be up first:

```bash
docker compose up -d
cd backend  && .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
cd frontend && npm run dev
```

Start from clean seed data, or the register will show whatever you were testing
with and the narration about "six complaints on file" will not match:

```bash
docker compose down -v && docker compose up -d
cd backend && .venv/Scripts/python.exe -m app.seed
```

Then:

```bash
cd tools/demo
npm install
npx playwright install chromium
node record-demo.mjs      # ~12 minutes, three real analysis runs
node to-mp4.mjs           # optional: WebM -> MP4
```

Point it somewhere else with `APP_URL=http://localhost:4173 node record-demo.mjs`.

## What it covers

| # | Chapter | Feature under test |
| --- | --- | --- |
| 1 | Orientation | Header stats, the form, the seeded register |
| 2 | Ingestion | EML parsing, split upload/analyse endpoints |
| 3 | The pipeline | Live SSE progress, the seven LangGraph nodes, parallel fan-out |
| 4 | Form population | Extracted fields, AI badges, per-field confidence |
| 4 | Provenance | Hover tooltip showing the source sentence |
| 5 | Human override | Badge clears on edit; the agent will not overwrite it |
| 6 | Risk assessment | ICH Q9 scoring, GMP impact, regulatory reportability |
| 7 | Completeness & duplicates | 21 CFR 211.198 check; the 93% duplicate match |
| 8 | Root cause & CAPA | Ranked 6M hypotheses, correction/corrective/preventive |
| 9 | Copilot | Grounded Q&A on the loaded complaint |
| 10 | Save | Persistence, complaint numbering, update-not-duplicate |
| 11 | Audit trail | Human vs AI attribution |
| 12 | Incomplete complaint | Refusal to invent a batch number; triage blocked |
| 13 | Validation guard | The addressee trap; surfaced validation warnings |

## Notes

- **No audio.** Everything is explained by the caption bar. This is a silent
  film by design.
- **Not a substitute for the submission video.** The assignment asks the
  candidate to demonstrate *and explain* the work in their own voice. Use this
  for teammates, for a reference recording, or as a supplement.
- Output is gitignored — video and stills are large binaries.
- Roughly 12 minutes, because three genuine analysis runs happen inside it and
  captions are paced for reading rather than skimming.
- If a selector breaks after a UI change, the run fails loudly with the element
  it could not find rather than recording a silent mess.
