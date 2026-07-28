# Test data

Two kinds of material here:

- **Sample files** in `backend/sample_data/` — drag these into the dropzone.
- **Paste-ready snippets** below — for the "Paste text / email" tab, when you
  want to test one specific behaviour fast without hunting for a file.

Every item lists what *should* happen, so a wrong result is obvious.

---

## Sample files

Drop into the assistant's **Upload document** dropzone.

| File | Format | Scenario | Expected |
| --- | --- | --- | --- |
| `complaint_email_metformin.eml` | EML | Black specks on Metformin tablets, batch `MF-2426-088` | **Duplicate ~93%** vs seeded `CMP-2026-0003`. Critical risk (recurrence escalates it). Customer = *Meridian Healthcare Retail Chain*, not the person who signed. |
| `complaint_letter_levetiracetam_critical.pdf` | PDF | Glass in a paediatric oral solution, **patient exposed** | **Critical / 95**. `regulatory_reportable: true` citing 21 CFR 314.81(b)(1)(ii). Type = **Particulate Matter** (liquid), not Physical Defect. |
| `complaint_form_cefpodoxime.docx` | DOCX | Blister foil separation, tablets intact | Batch/dates pulled from **table cells**, not prose. Type = **Packaging Defect** (pack failed, product fine). High risk. |
| `complaint_form_amoxicillin_api.txt` | TXT | Water content OOS on an API lot | `product_category: API`. Type = **Out of Specification (OOS)**. High risk, not reportable (never formulated). |
| `complaint_letter_losartan_api.pdf` | PDF | Unidentified impurity peak, addressed *to us* | **Customer Name blank** with an amber warning — the addressee trap. Type = Impurity / Degradation Product. |
| `complaint_email_incomplete.eml` | EML | Vague email, no batch number | Completeness **~62%**, blocked. Batch number **must stay empty** — no invented value. Follow-up questions generated. |

Regenerate any of these:

```bash
cd backend
python sample_data/make_pdf_samples.py    # the two PDFs
python sample_data/make_docx_sample.py    # the DOCX
```

---

## Paste-ready snippets

Switch the assistant to **Paste text / email** and paste one of these.

### 1. Fast smoke test

Shortest input that exercises the whole pipeline. Use this when you just want to
confirm the app is alive.

```
From: quality@sunrisepharmacy.co.uk
Date: Mon, 27 Jul 2026 09:14:00 +0100
Subject: Discoloured tablets - batch AZT-2605-133

We have found 40 tablets of Azithromycin Tablets IP 500 mg from batch
AZT-2605-133 that have turned a pale brown colour. Mfg 15/05/2026, expiry
14/05/2028. They came from a single carton of 200. Nothing has been dispensed.

Sunrise Pharmacy Group, Manchester
```

**Expect:** all fields populated · Appearance / Colour Change · Major · no
duplicates · ~15 s.

---

### 2. Duplicate detection

Same lot as seeded `CMP-2026-0003`, worded completely differently. Tests that
matching is not just string equality on the description.

```
Phone complaint logged 25 July 2026.

Caller: Mr. Rakesh Menon, Store Manager, Apex Chemists Ltd, Pune.

He reports that a customer returned a strip of Metformin Hydrochloride Tablets
IP 500 mg complaining of "black dots" on the tablets. The store checked their
remaining stock and found four more tablets with similar dark marks. Batch
number on the carton reads MF-2426-088. Manufactured 11 Feb 2026, expires
31 Jan 2028. Five tablets affected in total.

Customer did not consume any of the marked tablets. Store has pulled the
remaining 12 strips from the shelf.
```

**Expect:** duplicate **CMP-2026-0003** flagged *Likely duplicate* · match
reasons list identical batch, same product, same type, filed within 30 days ·
`complaint_source: Phone Call` · risk raised because it is a repeat.

---

### 3. Critical with patient harm

```
URGENT - reported by telephone and confirmed in writing 27 July 2026.

Bellevue Community Hospital, Pharmacy Department.

A patient in our oncology day unit received an injection from a vial of
Ondansetron Injection IP 2 mg/mL, batch OND-2609-014, at 11:20 today and
developed an immediate injection-site reaction with localised swelling and
pain. The patient was treated and is stable but has been admitted for
observation.

On inspection of the remaining vials from the same carton, six of the ten vials
show a fine white sediment at the base that does not disperse on inversion.
Manufactured 03/06/2026, expiry 02/06/2028.

We have quarantined the carton and are notifying the MHRA.
```

**Expect:** **Critical** risk, score 85+ · `regulatory_reportable: true` ·
`patient_safety_impact` explicitly states exposure occurred · recall
consideration is *not* "Not indicated" · immediate actions include quarantine
and regulator notification.

---

### 4. The addressee trap

The most prominent company on the page is the manufacturer. Tests the guard in
`normalize.py`.

```
AIVOA Pharmaceuticals Limited
Attn: Head of Quality Assurance

From: Northgate Veterinary Supplies Ltd
Date: 20 July 2026

Dear Sir/Madam,

We write regarding Ivermectin Oral Solution 1% w/v, batch IVM-2604-088,
supplied to us on 02 June 2026. Twelve of the 500 mL bottles from the
consignment have developed a visible layer of sediment. Manufactured
18/04/2026, expiry 17/04/2028.

Yours faithfully,
J. Whitfield, Quality Manager
Northgate Veterinary Supplies Ltd
```

**Expect:** Customer Name is either **Northgate Veterinary Supplies Ltd**
(prompt worked) or **blank with an amber warning** (guard caught it). It must
**never** say AIVOA Pharmaceuticals.

---

### 5. Not a complaint at all

Tests the conditional edge that skips the four analysis LLM calls.

```
From: k.mueller@nordwindpharma.de
Subject: Automatic reply: Re: Batch documentation

Thank you for your message. I am out of the office until 11 August 2026 with
limited access to email.

For urgent quality matters please contact our QA duty officer at
qa.duty@nordwindpharma.de or on +49 30 5544 2210.

Kind regards,
Klaus Mueller
```

**Expect:** the run **stops early** — extract and normalize only, no risk, no
CAPA, no summary. Progress bar ends without reaching the later stages. This is
the cost-control routing working, not a failure.

---

### 6. Ambiguous dates

Every date is day-first and would be a *valid but wrong* US date if read
month-first.

```
Complaint received 05/07/2026 from Helvetia Apotheken AG, Zurich.

Product: Pantoprazole Gastro-Resistant Tablets 40 mg
Batch: PAN-2603-221
Manufactured: 12/03/2026
Expiry: 11/03/2028
Quantity affected: 90 tablets

Tablets from three strips have lost their enteric coating in patches, exposing
the white core underneath. No other defects noted. Stock quarantined.
```

**Expect:** complaint date **5 July** (not 7 May) · manufactured **12 March**
(not 3 December) · expiry **11 March 2028**.

---

### 7. Out-of-vocabulary complaint type

The customer's own words map to nothing in the controlled vocabulary.

```
Complaint from Cedar Grove Nursing Home, 22 July 2026.

The matron says the new batch of Warfarin Sodium Tablets IP 5 mg, batch
WAR-2605-076, is "completely useless and clearly fake, your company should be
ashamed". She reports that two residents' INR readings did not respond as
expected over a two-week period.

Manufactured 09/05/2026, expiry 08/05/2028. Approximately 60 tablets used.
```

**Expect:** type resolves to **Lack of Efficacy** (or blank with a warning) —
never "clearly fake" or an invented category. Severity should be **Critical** or
**Major**, because a warfarin efficacy failure is a genuine patient-safety
signal, not a tone problem.

---

### 8. Cross-field validation

Deliberately impossible dates. Tests `normalize.py`, no model involved.

```
Complaint from Riverbend Distributors, 18 July 2026.

Product: Salbutamol Inhaler 100 mcg/dose
Batch: SAL-2602-411
Manufacturing date: 20 December 2027
Expiry date: 15 January 2026
Quantity affected: 25 units

Actuators are sticking and failing to deliver a consistent dose.
```

**Expect:** both dates **cleared**, amber warning reading *"Manufacturing date
… is not before expiry date …"*. The rest of the record still extracts normally.

---

## Negative / robustness checks

| Do this | Expect |
| --- | --- |
| Upload a `.jpg` or `.xlsx` | Clean 422 with a readable message, no crash |
| Upload a file over 10 MB | `413`, message names the limit |
| Paste 5 characters and press the button | Button stays disabled |
| Press **Extract & Assess** twice quickly | Second run resets progress cleanly |
| Type in a field, *then* run the analysis | Your value survives; warning says *"Kept your existing values for: …"* |
| **Reset Form** mid-analysis | Form, assistant and chat all clear |
| Save the same complaint twice | Second press **updates** it — no duplicate record, `complaint.updated` in the audit trail |
| Ask the copilot before loading anything | Says plainly that no complaint is open |
| Stop the backend, then run an analysis | Toast shows a network error, UI does not hang |

---

## Command-line testing

Faster than the UI when you are iterating on prompts — prints every node's raw
output.

```bash
cd backend
.venv/Scripts/python.exe scripts/run_agent.py sample_data/complaint_email_metformin.eml
.venv/Scripts/python.exe scripts/run_agent.py sample_data/complaint_form_cefpodoxime.docx
```

Unit tests (no API key or network needed):

```bash
.venv/Scripts/python.exe -m pytest tests -q      # 51 tests
```

Reset to clean demo data between takes:

```bash
docker compose down -v && docker compose up -d
cd backend && .venv/Scripts/python.exe -m app.seed
```
