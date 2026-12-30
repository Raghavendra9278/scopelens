# ScopeLens — Stop guessing scope. Compile it.

**Team Tiger T37** | HackTheFuture Round 2 — The Build (We Code Coders)  
Led by **K Raghavendra** (Backend Lead), with **Prabhakar S** (Frontend Lead), **Sathish P** (AI Engineer), and **Sricharan S** (Data & Pitch Lead).

ScopeLens is an evidence-grounded requirements compiler. Instead of letting an LLM silently blend guesses into project specs, ScopeLens runs a 6-stage pipeline (`INGEST -> EXTRACT -> VERIFY -> AUDIT -> CLARIFY -> COMPILE`) where **every `CONFIRMED` requirement must pass deterministic Python verbatim-quote verification** against the raw client request.

---

## Architecture

```
Next.js 15 + React + TypeScript + Tailwind (Vercel)
        │  POST /api/analyze/stream (SSE real-time stages)
        ▼
FastAPI + Pydantic v2 Backend (Render / Docker)
  1. INGEST   — Preserve raw text verbatim, resolve domain hint
  2. EXTRACT  — Google Gemini API (structured JSON) OR clearly labeled demo heuristic engine
  3. VERIFY   — app/verifier.py deterministic quote gate + contradiction scanner
  4. AUDIT    — app/rubrics.py (5 domain rubrics with applicability checks)
  5. CLARIFY  — Risk-ranked HIGH/MEDIUM/LOW questions + explicit vs suggested deliverables
  6. COMPILE  — app/scoring.py deterministic Readiness Score (0–100, formula v1.0.0)
        │  (Optional — works 100% without login or DB)
        ▼
Supabase PostgreSQL (supabase/schema.sql)
```

---

## Local Setup

### 1. Backend (`backend/`)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY inside .env (never commit .env!)
uvicorn app.main:app --reload --port 8000
```

Verify health:
```bash
curl http://localhost:8000/api/health
```

Run automated tests:
```bash
python -m unittest tests/test_core_pipeline.py -v
pytest tests/test_api_pytest.py -v
```

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
cp .env.example .env.local
# NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm run dev
```
Open `http://localhost:3000`. No login is required.

### 3. Optional Supabase Persistence
1. Create a Supabase project.
2. Run `supabase/schema.sql` in the SQL Editor.
3. Add `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` to backend `.env` (server-side only).
If omitted, ScopeLens automatically operates in temporary local session mode.

---

## Public Deployment Steps (No Login Required for Judges)

### Backend → Render (or Railway)
1. Push this repo to a **public** GitHub repository (confirm `.env` is ignored).
2. On Render, click **New → Blueprint** and select `render.yaml` (or create a Docker Web Service pointing to `backend/Dockerfile`).
3. Set environment variables:
   - `GEMINI_API_KEY` = your Google AI Studio key
   - `GEMINI_MODEL` = active Gemini Flash model name (default: `gemini-3.5-flash-lite`)
   - `ALLOWED_ORIGINS` = `https://<your-vercel-app>.vercel.app,http://localhost:3000`
   - `ALLOW_DEMO_FALLBACK` = `true` (transparent fallback labeled `DEMO ANALYSIS` if Gemini rate-limits)
   - `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (optional)
4. Verify `https://<your-backend>.onrender.com/api/health` returns `{"status": "ok"}`.

### Frontend → Vercel
1. Import the GitHub repo in Vercel with **Root Directory = `frontend`**.
2. Set `NEXT_PUBLIC_API_BASE_URL` = `https://<your-backend>.onrender.com` (no trailing slash).
3. Deploy.
4. Go back to Render and confirm `ALLOWED_ORIGINS` matches your exact Vercel production URL (prevents CORS errors).
5. **Test in an Incognito window**: load a sample, paste a custom vague request, inspect evidence, edit a confirmed requirement (watch re-verification flag trigger), and copy full brief.

---

## Environment Variable Reference

| Variable | Where | Required? | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Backend | Recommended | Live Gemini structured JSON extraction |
| `GEMINI_MODEL` | Backend | No | Defaults to `gemini-3.5-flash-lite` |
| `ALLOWED_ORIGINS` | Backend | Yes (prod) | Exact frontend origin(s) for CORS |
| `ALLOW_DEMO_FALLBACK` | Backend | No | `true` enables clearly labeled heuristic demo mode |
| `SUPABASE_URL` | Backend | No | Optional Postgres persistence |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend | No | Server-side Supabase write key |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Yes | Public FastAPI URL |

---

## Verification & Honest Test Status

- **Executed in build environment (Python 3.10.16 + Pydantic 2.14.4):** `backend/tests/test_core_pipeline.py` (8 unit/integration tests covering 10 request scenarios, exact & normalized quote verification, hallucination/empty/stopword rejection, forced LLM hallucination interception, edit re-verification flagging, contradiction detection, empty input validation, deterministic score bounds/repeatability, and all 5 domain rubrics) — **8/8 PASSED**.
- **Syntax-checked only (`py_compile`):** `app/main.py`, `app/gemini_client.py`, `app/supabase_store.py`, `tests/test_api_pytest.py` (require `pip install -r requirements.txt` for FastAPI/httpx/google-genai runtime verification).
- **Pending user environment:** Live `GEMINI_API_KEY` call, `npm install && npm run build`, `pytest tests/test_api_pytest.py`, GitHub push, and live Render + Vercel deployment URLs.
