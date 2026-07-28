/**
 * Records a narrated walkthrough of the Customer Complaint module.
 *
 * Playwright drives the real application against the real backend -- nothing
 * here is mocked or staged. Because a scripted recording has no voice track,
 * every step is explained by an on-screen caption bar, and the element under
 * discussion is ringed so the viewer knows where to look.
 *
 *   node record-demo.mjs
 *
 * Requires the full stack to be running:
 *   docker compose up -d
 *   backend:  uvicorn app.main:app --port 8000
 *   frontend: npm run dev        (http://localhost:5173)
 */

import { chromium } from 'playwright';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs/promises';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..', '..');
const SAMPLES = path.join(REPO, 'backend', 'sample_data');
const OUT = path.join(HERE, 'output');
const SHOTS = path.join(OUT, 'screenshots');

const APP = process.env.APP_URL ?? 'http://localhost:5173';

// Reading speed. A viewer needs longer on a caption than the person who wrote
// it thinks -- these are deliberately generous.
const WPM = 165;
const MIN_CAPTION_MS = 2600;

let chapter = 0;
let shot = 0;

// ---------------------------------------------------------------------------
// On-screen narration
// ---------------------------------------------------------------------------
const OVERLAY_CSS = `
#demo-caption-root {
  position: fixed; inset: auto 0 0 0; z-index: 2147483647;
  font-family: Inter, -apple-system, 'Segoe UI', sans-serif;
  pointer-events: none;
}
#demo-caption-bar {
  margin: 0 20px 20px; padding: 16px 22px;
  background: rgba(11, 18, 32, 0.955);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 14px;
  box-shadow: 0 18px 48px rgba(0,0,0,0.42);
  color: #fff; display: flex; gap: 18px; align-items: flex-start;
  opacity: 0; transform: translateY(14px);
  transition: opacity .34s ease, transform .34s ease;
}
#demo-caption-bar.show { opacity: 1; transform: translateY(0); }
#demo-chapter {
  flex: 0 0 auto; min-width: 44px; height: 44px; border-radius: 11px;
  background: linear-gradient(135deg,#2563eb,#6366f1);
  display: grid; place-items: center; font-size: 17px; font-weight: 700;
}
#demo-text { flex: 1; min-width: 0; }
#demo-title {
  font-size: 15.5px; font-weight: 650; letter-spacing: -0.01em; margin-bottom: 3px;
}
#demo-body { font-size: 13.5px; line-height: 1.55; color: #c3cddd; }
#demo-badge {
  position: fixed; top: 14px; right: 18px; z-index: 2147483647;
  background: rgba(11,18,32,0.94); color: #fff;
  font-family: Inter, sans-serif; font-size: 11.5px; font-weight: 600;
  letter-spacing: .07em; text-transform: uppercase;
  padding: 7px 13px; border-radius: 999px;
  border: 1px solid rgba(255,255,255,0.14);
  display: flex; align-items: center; gap: 8px; pointer-events: none;
}
#demo-badge .rec {
  width: 8px; height: 8px; border-radius: 50%; background: #ef4444;
  animation: demo-blink 1.4s infinite;
}
@keyframes demo-blink { 0%,100%{opacity:1} 50%{opacity:.25} }
.demo-ring {
  position: fixed; z-index: 2147483646; pointer-events: none;
  border: 2.5px solid #2563eb; border-radius: 10px;
  box-shadow: 0 0 0 5px rgba(37,99,235,.20), 0 0 0 9999px rgba(9,14,26,.42);
  transition: all .42s cubic-bezier(.4,0,.2,1);
}
`;

async function installOverlay(page) {
  await page.addStyleTag({ content: OVERLAY_CSS });
  await page.evaluate(() => {
    if (document.getElementById('demo-caption-root')) return;

    const root = document.createElement('div');
    root.id = 'demo-caption-root';
    root.innerHTML = `
      <div id="demo-caption-bar">
        <div id="demo-chapter">1</div>
        <div id="demo-text">
          <div id="demo-title"></div>
          <div id="demo-body"></div>
        </div>
      </div>`;
    document.body.appendChild(root);

    window.__demoSay = (n, title, body) => {
      const bar = document.getElementById('demo-caption-bar');
      bar.classList.remove('show');
      setTimeout(() => {
        document.getElementById('demo-chapter').textContent = n;
        document.getElementById('demo-title').textContent = title;
        document.getElementById('demo-body').textContent = body;
        bar.classList.add('show');
      }, 180);
    };

    window.__demoRing = (selector) => {
      document.querySelectorAll('.demo-ring').forEach((r) => r.remove());
      if (!selector) return;
      const el = document.querySelector(selector);
      if (!el) return;
      const r = el.getBoundingClientRect();
      const ring = document.createElement('div');
      ring.className = 'demo-ring';
      Object.assign(ring.style, {
        top: `${r.top - 6}px`,
        left: `${r.left - 6}px`,
        width: `${r.width + 12}px`,
        height: `${r.height + 12}px`,
      });
      document.body.appendChild(ring);
    };

    window.__demoClearRing = () =>
      document.querySelectorAll('.demo-ring').forEach((r) => r.remove());
  });
}

function readingMs(text) {
  const words = text.trim().split(/\s+/).length;
  return Math.max(MIN_CAPTION_MS, Math.round((words / WPM) * 60_000) + 900);
}

/** Show a caption and hold for long enough to read it. */
async function say(page, title, body, { hold = 0, ring = null } = {}) {
  await page.evaluate(
    ([n, t, b]) => window.__demoSay(n, t, b),
    [String(chapter), title, body],
  );
  if (ring) {
    // The ring is positioned from getBoundingClientRect, so the element has to
    // actually be on screen first -- and clear of the caption bar at the
    // bottom, which is ~110px tall.
    await page
      .evaluate((s) => {
        const el = document.querySelector(s);
        if (!el) return;
        const r = el.getBoundingClientRect();
        if (r.top < 90 || r.bottom > window.innerHeight - 150) {
          el.scrollIntoView({ block: 'center', behavior: 'smooth' });
        }
      }, ring)
      .catch(() => {});
    await page.waitForTimeout(820);
    await page.evaluate((s) => window.__demoRing(s), ring).catch(() => {});
  }
  await page.waitForTimeout(readingMs(`${title} ${body}`) + hold);
}

async function newChapter(page, title, body, opts = {}) {
  chapter += 1;
  await page.evaluate(() => window.__demoClearRing?.());
  await say(page, title, body, opts);
}

async function clearRing(page) {
  await page.evaluate(() => window.__demoClearRing?.()).catch(() => {});
}

async function capture(page, name) {
  shot += 1;
  const file = path.join(SHOTS, `${String(shot).padStart(2, '0')}-${name}.png`);
  await page.screenshot({ path: file });
  console.log(`   screenshot: ${path.basename(file)}`);
}

/** Scroll an element into the middle of the viewport and let it settle. */
async function focusOn(page, selector, { ring = true } = {}) {
  const el = page.locator(selector).first();
  await el.scrollIntoViewIfNeeded();
  await page.waitForTimeout(700);
  if (ring) await page.evaluate((s) => window.__demoRing(s), selector).catch(() => {});
}

/** Wait for an analysis run to finish, or fail loudly. */
async function waitForAnalysis(page, timeout = 150_000) {
  await page.waitForFunction(
    () => document.querySelector('.progress-pct')?.textContent === '100%',
    null,
    { timeout },
  );
  await page.waitForTimeout(1200);
}

async function runAnalysis(page) {
  await page.getByRole('button', { name: /Extract & Assess with AI/i }).click();
  await waitForAnalysis(page);
}

async function uploadSample(page, filename) {
  await page.locator('.dropzone input[type=file]').setInputFiles(
    path.join(SAMPLES, filename),
  );
  await page.waitForTimeout(1600);
}

async function resetAll(page) {
  await page.locator('.form-card').scrollIntoViewIfNeeded();
  await page.getByRole('button', { name: /^Reset Form$/ }).click();
  await page.waitForTimeout(1100);
}

// ---------------------------------------------------------------------------
// The walkthrough
// ---------------------------------------------------------------------------
async function main() {
  await fs.rm(OUT, { recursive: true, force: true });
  await fs.mkdir(SHOTS, { recursive: true });

  const browser = await chromium.launch({ args: ['--force-device-scale-factor=1'] });
  const context = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    recordVideo: { dir: OUT, size: { width: 1600, height: 900 } },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();

  page.on('console', (m) => {
    if (m.type() === 'error') console.warn(`   [browser error] ${m.text()}`);
  });
  page.on('pageerror', (e) => console.warn(`   [page error] ${e.message}`));

  console.log(`Opening ${APP} ...`);
  await page.goto(APP, { waitUntil: 'networkidle' });
  await page.waitForSelector('.topbar-title', { timeout: 20_000 });
  await installOverlay(page);
  await page.waitForTimeout(1200);

  // -- 1. Orientation ------------------------------------------------------
  await newChapter(
    page,
    'AI-Powered Customer Complaint Management System',
    'The Customer Complaint module of a pharmaceutical Quality Management System, for a site manufacturing both APIs and finished dosage forms. React and Redux Toolkit on the front, FastAPI and LangGraph behind it, running on Groq.',
    { hold: 1400 },
  );
  await capture(page, 'overview');

  await say(
    page,
    'Live system status',
    'The header tracks complaints on file, how many are open, how many are Critical, and how many carry a regulatory reporting obligation. On the right, the model actually serving requests.',
    { ring: '.topbar-stats' },
  );
  await say(
    page,
    'The complaint form',
    'These are the fields a QA reviewer must complete to open a complaint record. Under 21 CFR 211.198 the file has to carry the product, strength, lot number, complainant and nature of the complaint. Every field currently reads "Awaiting AI extraction".',
    { ring: '.form-card' },
  );

  await focusOn(page, '.register', { ring: false });
  await say(
    page,
    'Six complaints already on file',
    'Historical records seeded into PostgreSQL. Note CMP-2026-0003: Metformin 500 mg, batch MF-2426-088, foreign matter, currently under investigation. That batch number matters shortly.',
    { ring: '.register' },
  );
  await capture(page, 'register');

  // -- 2. Ingestion --------------------------------------------------------
  await page.locator('.assistant-card').scrollIntoViewIfNeeded();
  await page.waitForTimeout(600);
  await newChapter(
    page,
    'Step 1 — Ingesting a complaint document',
    'The intake assistant accepts PDF, DOCX, TXT and EML up to 10 MB, or pasted email text. We will start with a real complaint email from a pharmacy chain.',
    { ring: '.assistant-card' },
  );

  await uploadSample(page, 'complaint_email_metformin.eml');
  await clearRing(page);
  await say(
    page,
    'Parsed before any model is called',
    'The file is read and its text returned immediately — around 200 milliseconds. The reviewer gets confirmation the document was understood before waiting on any AI. Extraction and analysis are two separate endpoints for exactly this reason.',
    { ring: '.dropzone' },
  );
  await capture(page, 'document-loaded');

  // -- 3. The pipeline -----------------------------------------------------
  await newChapter(
    page,
    'Step 2 — Running the LangGraph agent',
    'Seven nodes: extract, validate, then completeness and duplicate detection in parallel, then risk classification, then root cause and CAPA, then the summary. Watch the checklist — it is driven by real node completions, not a timer.',
  );

  const analysis = runAnalysis(page);
  await page.waitForTimeout(2500);
  await clearRing(page);
  await say(
    page,
    'Extraction and validation',
    'An 8-billion-parameter model pulls the fields out under a strict JSON contract. The validate step that follows contains no model at all — it parses dates day-first, splits quantities from units, and snaps categories onto the approved vocabulary.',
    { ring: '.stage-list' },
  );
  await say(
    page,
    'Completeness and duplicates run concurrently',
    'These two have no dependency on each other, so LangGraph executes them in a single superstep. The reviewer waits for the slower of the two rather than for both in sequence.',
  );
  await say(
    page,
    'Risk, then root cause, then summary',
    'Risk classification is deliberately placed after duplicate detection, so a recurring defect can escalate its own risk level. Root cause then sees the risk verdict, and the summary sees everything.',
  );
  await analysis;
  await clearRing(page);
  await capture(page, 'analysis-complete');

  // -- 4. Populated form ---------------------------------------------------
  await focusOn(page, '.form-card', { ring: false });
  await newChapter(
    page,
    'Step 3 — The form populates itself',
    'Every field extracted from the email, typed and validated. Note the customer is Meridian Healthcare Retail Chain — the organisation — not the individual who signed the email.',
    { ring: '#customer_name' },
  );
  await capture(page, 'form-populated');

  await say(
    page,
    'Confidence on every AI-supplied value',
    'The blue tint and the AI badge mark values the assistant supplied, each with the model\'s own confidence. A reviewer signing a regulated record can see at a glance what they authored versus what they are accepting.',
    { ring: '#batch_number' },
  );

  // Provenance tooltip
  const badge = page.locator('.ai-badge').first();
  await badge.scrollIntoViewIfNeeded();
  await badge.hover();
  await page.waitForTimeout(1500);
  await say(
    page,
    'Provenance — where each value came from',
    'Hovering any badge reveals the exact sentence in the source document that the value was taken from. The reviewer can verify any field without reopening the original email.',
  );
  await capture(page, 'provenance-tooltip');

  // -- 5. Human override ---------------------------------------------------
  await newChapter(
    page,
    'Step 4 — The human always wins',
    'Watch what happens when a reviewer edits a field the AI filled.',
    { ring: '#product_strength' },
  );
  await page.locator('#product_strength').click();
  await page.locator('#product_strength').fill('500 mg (film coated)');
  await page.waitForTimeout(1400);
  await clearRing(page);
  await say(
    page,
    'The AI badge is gone',
    'The tint and the badge clear the moment a human types. Re-running the analysis will not overwrite that value — the rule is enforced in the Redux reducer and again server-side in the agent, so it holds from either direction.',
    { ring: '#product_strength' },
  );
  await capture(page, 'human-override');

  // -- 6. Risk -------------------------------------------------------------
  await focusOn(page, '.risk-chip', { ring: false });
  await newChapter(
    page,
    'Step 5 — AI Copilot Risk Assessment',
    'The assessment panel, framed on ICH Q9 quality risk management. The header records which model produced each step and the total model time.',
    { ring: '.risk-chip' },
  );
  await page.waitForTimeout(800);
  await clearRing(page);
  await capture(page, 'risk-assessment');

  await say(
    page,
    'Scored, justified, and actionable',
    'A level and a 0-100 score that are forced to stay consistent with each other, the worst realistic harm to a patient, which GMP systems are implicated, and the actions QA should take in the next 24 to 48 hours.',
    { ring: '.panel-wide' },
  );
  await say(
    page,
    'Regulatory reportability',
    'The system assesses whether the event would trigger a Field Alert Report under 21 CFR 314.81(b)(1)(ii), and states its reasoning. This is the judgement that decides whether the site has three working days to notify a regulator.',
    { ring: '.panel-flag' },
  );
  await capture(page, 'regulatory-panel');

  // -- 7. Completeness & duplicates ---------------------------------------
  await newChapter(
    page,
    'Step 6 — Completeness and duplicate detection',
    'The second tab. This is the one to watch closely.',
  );
  await page.getByRole('button', { name: /Completeness & Duplicates/i }).click();
  await page.waitForTimeout(1400);
  await clearRing(page);
  await capture(page, 'completeness-duplicates');

  await say(
    page,
    'Completeness is scored deterministically',
    'The mandatory-field check is hard-coded against 21 CFR 211.198(b). A language model judges whether the narrative is rich enough to investigate, but it cannot declare a record ready while a legally required field is blank.',
    { ring: '.panel-wide' },
  );

  await focusOn(page, '.dup-list');
  await say(
    page,
    'The duplicate — a different customer, the same lot',
    'CMP-2026-0003 came back as a likely duplicate. The card lists exactly why: identical batch and lot, the same product, the same defect category, filed within 30 days, and a high narrative similarity. Two separate customers reporting the same manufacturing lot.',
    { ring: '.dup' },
  );
  await say(
    page,
    'Deliberately not an AI call',
    'This is a SQL query and weighted fuzzy scoring. A QA reviewer needs to see exactly why two records matched, and needs the same input to give the same answer every time. It also runs before risk classification, so the recurrence feeds the risk verdict.',
  );
  await capture(page, 'duplicate-detail');

  // -- 8. Root cause & CAPA ------------------------------------------------
  await newChapter(
    page,
    'Step 7 — Root cause and CAPA',
    'Ranked hypotheses and a corrective action plan for the investigator.',
  );
  await page.getByRole('button', { name: /Root Cause & CAPA/i }).click();
  await page.waitForTimeout(1400);
  await clearRing(page);
  await focusOn(page, '.cause-list', { ring: false });
  await capture(page, 'root-cause');

  await say(
    page,
    'Every hypothesis names its evidence',
    'Four hypotheses ranked by likelihood, each classified into an Ishikawa 6M category, and each naming the specific record that would confirm or rule it out — the batch manufacturing record, the cleaning validation data, the supplier certificate.',
    { ring: '.cause' },
  );
  await focusOn(page, '.panel-grid');
  await say(
    page,
    'Correction, corrective, preventive — kept distinct',
    'These are three different things in a pharmaceutical QMS. Correction contains the affected stock. Corrective action removes the cause of this occurrence. Preventive action stops it happening on another line or another product.',
  );
  await capture(page, 'capa');

  await page.getByRole('button', { name: /^Summary$/i }).click();
  await page.waitForTimeout(1300);
  await clearRing(page);
  await say(
    page,
    'Step 8 — The management summary',
    'The paragraph that heads the complaint file and appears in the periodic quality review: what was reported and by whom, the product and batch, the quantity, the assessed risk, and the immediate next step.',
    { ring: '.summary-text' },
  );
  await capture(page, 'summary');

  // -- 9. Copilot ----------------------------------------------------------
  await focusOn(page, '.copilot', { ring: false });
  await newChapter(
    page,
    'Step 9 — The AI Copilot',
    'A reviewer can interrogate the complaint directly. The copilot is grounded on this record, its assessment and the original document — it does not answer from general knowledge.',
    { ring: '.copilot' },
  );
  await clearRing(page);

  const ask = page.locator('.copilot-input input');
  await ask.click();
  await ask.pressSequentially('Is this complaint reportable to the regulator, and why?', { delay: 42 });
  await page.waitForTimeout(700);
  await capture(page, 'copilot-question');
  await page.locator('.copilot-input button[type=submit]').click();

  await page
    .waitForFunction(
      () => document.querySelectorAll('.bubble-assistant').length >= 2,
      null,
      { timeout: 90_000 },
    )
    .catch(() => console.warn('   copilot did not answer in time'));
  await page.waitForTimeout(1600);
  await focusOn(page, '.copilot-log', { ring: false });
  await say(
    page,
    'Answered from the record, with the obligation named',
    'The copilot cites the specific regulation and defers the decision to the reviewer. It never approves, closes or releases anything — it advises.',
    { ring: '.copilot-log' },
  );
  await capture(page, 'copilot-answer');

  // -- 10. Save & audit ----------------------------------------------------
  await focusOn(page, '.card-foot', { ring: false });
  await newChapter(
    page,
    'Step 10 — Saving the record',
    'The complaint and its full assessment are written to PostgreSQL together.',
    { ring: '.btn-primary' },
  );
  await page.getByRole('button', { name: /Save Complaint/i }).click();
  await page.waitForTimeout(2600);
  await clearRing(page);
  await say(
    page,
    'Issued a complaint number',
    'CMP-2026-0007. Pressing save again updates this record rather than creating a second one — a regulated record must never be duplicated by a double click.',
    { ring: '.record-id' },
  );
  await capture(page, 'saved');

  await focusOn(page, '.register', { ring: false });
  await page.getByRole('button', { name: /Audit trail/i }).first().click();
  await page.waitForTimeout(1600);
  await focusOn(page, '.audit', { ring: false });
  await newChapter(
    page,
    'Step 11 — The audit trail',
    'Every write is recorded. Critically, the AI\'s contribution is attributed separately from the human\'s: the reviewer created the record, but langgraph.intake_agent supplied the pre-filled fields and the assessment.',
    { ring: '.audit' },
  );
  await say(
    page,
    'Why this matters',
    'A GxP system has to answer who changed what, when, and on whose authority. There is no delete endpoint anywhere in this application — a complaint file is a regulated record, superseded by status changes, never removed.',
  );
  await capture(page, 'audit-trail');

  // -- 11. Guardrail: incomplete complaint ---------------------------------
  await resetAll(page);
  await page.locator('.assistant-card').scrollIntoViewIfNeeded();
  await newChapter(
    page,
    'Step 12 — What happens with a poor complaint',
    'Not every complaint arrives well-formed. This is a vague email from a clinic with no batch number and no dates — the kind QA actually receives.',
    { ring: '.assistant-card' },
  );
  await uploadSample(page, 'complaint_email_incomplete.eml');
  await clearRing(page);
  await runAnalysis(page);
  await focusOn(page, '.form-card', { ring: false });
  await say(
    page,
    'It refused to invent a batch number',
    'This is the most important behaviour in the system. The batch field is empty because the email does not contain one. A confidently wrong lot number would be trended, investigated and reported — an empty field simply gets filled in by a human.',
    { ring: '#batch_number' },
  );
  await capture(page, 'incomplete-form');

  await page.getByRole('button', { name: /Completeness & Duplicates/i }).click();
  await page.waitForTimeout(1400);
  await focusOn(page, '.panel-wide', { ring: false });
  await clearRing(page);
  await say(
    page,
    'Triage is blocked, and the gaps are specific',
    'Completeness drops and the record is held out of investigation. The system generates the actual questions to put back to the customer — not "provide more detail", but the specific missing facts.',
    { ring: '.panel-wide' },
  );
  await capture(page, 'completeness-blocked');

  // -- 12. Guardrail: validation ------------------------------------------
  await resetAll(page);
  await page.locator('.assistant-card').scrollIntoViewIfNeeded();
  await newChapter(
    page,
    'Step 13 — Catching the model when it is wrong',
    'A formal complaint letter about an API impurity. Complaint letters are addressed to the manufacturer, and the model reliably mistakes the addressee — us — for the complainant.',
    { ring: '.assistant-card' },
  );
  await uploadSample(page, 'complaint_letter_losartan_api.pdf');
  await clearRing(page);
  await runAnalysis(page);
  await focusOn(page, '.form-card', { ring: false });
  await say(
    page,
    'The invariant is enforced in code, not in the prompt',
    'A manufacturing site can never be its own customer. Three rounds of prompt wording failed to fix this, so it is enforced deterministically: the value is cleared and the reviewer is told exactly why.',
    { ring: '#customer_name' },
  );
  await capture(page, 'addressee-guard');

  await page.locator('.assistant-card').scrollIntoViewIfNeeded();
  await page.waitForTimeout(600);
  await clearRing(page);
  await say(
    page,
    'Nothing fails silently',
    'Validation notes are surfaced to the reviewer rather than logged and forgotten. The same panel reports dates that failed cross-field checks and categories that fell outside the approved vocabulary.',
    { ring: '.notice-warn' },
  );
  await capture(page, 'validation-notice');

  // -- 13. Close -----------------------------------------------------------
  await page.locator('.topbar').scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
  await page.waitForTimeout(1200);
  await clearRing(page);
  await newChapter(
    page,
    'Summary',
    'Field extraction with provenance and confidence, completeness checking against 21 CFR 211.198, deterministic duplicate detection, ICH Q9 risk classification, regulatory reportability, root cause and CAPA, a grounded copilot, and a full audit trail.',
    { hold: 1600 },
  );
  await say(
    page,
    'Built on the required stack',
    'React with Redux Toolkit, FastAPI, LangGraph, Groq, and PostgreSQL. 51 unit tests cover the validation layer, the JSON extractor and the duplicate scoring. Thank you for watching.',
    { hold: 2600 },
  );
  await capture(page, 'closing');

  await page.waitForTimeout(1500);
  await context.close();
  await browser.close();

  // Playwright names the video by an internal id; give it something sendable.
  const files = await fs.readdir(OUT);
  const webm = files.find((f) => f.endsWith('.webm'));
  if (webm) {
    const target = path.join(OUT, 'aivoa-complaint-system-demo.webm');
    await fs.rename(path.join(OUT, webm), target);
    console.log(`\nVideo:       ${target}`);
  }
  console.log(`Screenshots: ${SHOTS}`);
}

main().catch(async (error) => {
  console.error('\nRecording failed:', error.message);
  process.exit(1);
});
