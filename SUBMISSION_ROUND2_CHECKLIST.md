# HackTheFuture Round 2 Submission Pack — Team Tiger T37

**Submission Window:** Opens Mon 28 Dec 2026, 10:00 AM IST · Closes Thu 31 Dec 2026, 10:00 AM IST  
**Submitter:** K Raghavendra (Team Leader only — one submission per team)

## 1. Required Submission Links (Fill After Deploying)
- **Working project link:** *(Pending Vercel deployment)*
- **Source-code repository link:** *(Pending public GitHub push)*
- **Updated project PDF:** Attached generated Round 2 PDF (`ScopeLens_Round2_TigerT37.pdf`)
- **Incognito verification:** Test both links in an incognito window before submitting!

## 2. Completed Features (Code Implemented)
- **Intelligent Request Ingestion:** Raw paste area, optional project name, auto/manual 5-category selector, 3 analysis templates (`Standard`, `Strict Agency`, `Startup MVP`), Clear button, 6 realistic sample requests.
- **6-Stage Real-Time Streaming Pipeline (SSE):** `/api/analyze/stream` emits genuine stage events (`INGEST → EXTRACT → VERIFY → AUDIT → CLARIFY → COMPILE`) with `duration_ms` telemetry.
- **Gemini Structured Extraction + Transparent Fallback:** Uses official `google-genai` SDK with strict JSON prompt & Pydantic v2 validation; includes clearly labeled deterministic heuristic engine when no API key is configured or on outage.
- **Deterministic Evidence Gate (`verifier.py`):** Exact & normalized quote verification with character-offset mapping; blocks missing quotes, fabricated quotes, and trivial stopword quotes; detects 5 classes of internal contradictions.
- **Evidence-Locked UI Inspection:** Clicking **Inspect** on any confirmed item spotlights the exact verbatim span inside the read-only Original Client Request panel.
- **5 Domain Rubrics (`rubrics.py`):** Web/Software, E-Commerce & Payments, Booking & Appointments, Business & Service Platforms, Mobile Applications — evaluates slot applicability before flagging risks.
- **Risk-Ranked Client Questions:** HIGH / MEDIUM / LOW priority prompts tied directly to missing decisions and contradictions.
- **Deliverables Checklist:** Clearly separates `Requested` (evidence-linked) vs `Suggested`; supports check/uncheck, edit, add, remove.
- **Editable Brief with Re-verification Gate:** Edit summary, confirmed requirements, assumptions, missing decisions, questions, and deliverables. Editing a confirmed requirement to add unbacked scope terms calls `/api/reverify`, flags `NEEDS_REVERIFICATION`, moves it out of Confirmed, and recalculates readiness via `/api/score`.
- **Copy Controls & Deterministic Readiness Score:** Copy full brief or individual sections with visual confirmation; deterministic `0–100` score (`v1.0.0`) with transparent 4-factor breakdown.
- **Optional Supabase Persistence:** `supabase/schema.sql` included; gracefully operates in local session mode with zero login required.

## 3. Changes From Round 1 Proposal
1. **Added Real-Time SSE 6-Stage Pipeline:** Expanded the Round 1 5-step static diagram into 6 timed backend stages (`INGEST → EXTRACT → VERIFY → AUDIT → CLARIFY → COMPILE`) streamed over SSE.
2. **Deferred Login/Auth & Multi-User Dashboard:** Removed authentication from the Round 2 MVP flow so judges can test immediately without accounts or walkthroughs, per Round 2 email guidance.
3. **Added Deterministic Edit Re-Verification & Contradiction Scanner:** Beyond Round 1's extraction gate, added `/api/reverify` to guard manual edits and deterministic regex contradiction checks.
4. **Added Transparent Demo Heuristic Engine:** Ensures live evaluation never crashes or emits fabricated prose when `GEMINI_API_KEY` is missing/rate-limited, with prominent `DEMO ANALYSIS` disclosure.

## 4. Three Major Round 3 Improvements (Functional, Not Cosmetic)
1. **Interactive Client Reply Loop:** Shareable question link where client replies become new verbatim source evidence, automatically triggering Stage 2/3 re-verification, resolving missing decisions, recalculating readiness, and archiving version diffs in Supabase JSONB.
2. **Professional PDF Brief Export:** One-click server-generated client-ready PDF export containing executive summary, original request, evidence-locked table, assumptions, missing decisions, risk-ranked questions, deliverables checklist, and readiness breakdown.
3. **15-Brief Validation & Benchmarking Suite:** Automated multi-domain evaluation harness measuring evidence-lock accuracy, false-confirmation rate (target: 0%), missing-detail recall, question relevance, and extraction consistency across repeated live Gemini runs.
