from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict, deque
from typing import Deque, Dict, List

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from app.config import get_settings
from app.gemini_client import (
    AIServiceError,
    AITimeoutError,
    InvalidAIOutputError,
    MissingAPIKeyError,
    RateLimitError,
)
from app.pipeline import compile_project_brief
from app.rubrics import DOMAIN_RUBRICS
from app.samples import get_sample_requests
from app.schemas import (
    AnalyzeRequest,
    DOMAIN_LABELS,
    DomainCategory,
    PipelineStageTrace,
    ProjectBriefResponse,
    ReadinessScore,
    RecalculateScoreRequest,
    ReverifyRequest,
    ReverifyResponse,
    SampleRequestItem,
    SaveBriefRequest,
)
from app.scoring import calculate_readiness_score
from app.supabase_store import fetch_brief_from_supabase, save_brief_to_supabase
from app.verifier import check_edit_evidence_alignment

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Evidence-grounded requirements compiler by Team Tiger T37.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Lightweight sliding-window IP rate limiter for public hackathon deployment
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next) -> Response:
    if request.url.path in {"/api/analyze", "/api/analyze/stream"} and request.method == "POST":
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = _rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please wait a minute before running another analysis."},
            )
        bucket.append(now)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.gemini_model if settings.gemini_configured else None,
        "supabase_configured": settings.supabase_configured,
        "demo_fallback_allowed": settings.allow_demo_fallback,
    }


@app.get("/api/samples", response_model=List[SampleRequestItem])
def list_samples() -> List[SampleRequestItem]:
    return get_sample_requests()


@app.get("/api/rubrics")
def list_rubrics() -> dict:
    return {
        cat.value: {
            "label": DOMAIN_LABELS[cat],
            "slots": [
                {
                    "key": s.key,
                    "label": s.label,
                    "importance": s.importance,
                    "default_risk": s.default_risk.value,
                    "why_it_matters": s.why_it_matters,
                }
                for s in DOMAIN_RUBRICS[cat]
            ],
        }
        for cat in DomainCategory
    }


@app.post("/api/analyze", response_model=ProjectBriefResponse)
async def analyze_request(payload: AnalyzeRequest) -> ProjectBriefResponse:
    if len(payload.raw_request) > settings.max_input_chars:
        raise HTTPException(
            status_code=400,
            detail=f"Input exceeds maximum allowed length of {settings.max_input_chars} characters.",
        )
    try:
        brief = await asyncio.to_thread(compile_project_brief, payload, settings)
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except AITimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except InvalidAIOutputError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if settings.supabase_configured:
        saved = await save_brief_to_supabase(brief, settings)
        brief.persistence_status = "saved_supabase" if saved else "local_session_only"
    return brief


@app.post("/api/analyze/stream")
async def analyze_request_stream(payload: AnalyzeRequest) -> StreamingResponse:
    """Streams genuine backend stage completion events via Server-Sent Events (SSE)."""
    if len(payload.raw_request) > settings.max_input_chars:
        raise HTTPException(
            status_code=400,
            detail=f"Input exceeds maximum allowed length of {settings.max_input_chars} characters.",
        )

    queue: asyncio.Queue[dict] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _on_stage(stage: PipelineStageTrace) -> None:
        loop.call_soon_threadsafe(
            queue.put_nowait,
            {"event": "stage", "data": stage.model_dump(mode="json")},
        )

    async def _runner() -> None:
        try:
            brief = await asyncio.to_thread(compile_project_brief, payload, settings, _on_stage)
            if settings.supabase_configured:
                saved = await save_brief_to_supabase(brief, settings)
                brief.persistence_status = "saved_supabase" if saved else "local_session_only"
            await queue.put({"event": "result", "data": brief.model_dump(mode="json")})
        except AIServiceError as exc:
            await queue.put({"event": "error", "data": {"detail": str(exc)}})
        except Exception as exc:
            await queue.put({"event": "error", "data": {"detail": f"Unexpected compilation error: {exc}"}})
        finally:
            await queue.put({"event": "done", "data": {}})

    asyncio.create_task(_runner())

    async def _event_gen():
        while True:
            msg = await queue.get()
            if msg["event"] == "done":
                break
            yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"

    return StreamingResponse(_event_gen(), media_type="text/event-stream")


@app.post("/api/reverify", response_model=ReverifyResponse)
def reverify_requirement(payload: ReverifyRequest) -> ReverifyResponse:
    return check_edit_evidence_alignment(
        original_title=payload.original_title,
        original_description=payload.original_description,
        edited_title=payload.edited_title,
        edited_description=payload.edited_description,
        source_quote=payload.source_quote,
        original_request=payload.original_request,
    )


@app.post("/api/score", response_model=ReadinessScore)
def recalculate_score(payload: RecalculateScoreRequest) -> ReadinessScore:
    return calculate_readiness_score(
        raw_request=payload.original_request,
        confirmed=payload.confirmed_requirements,
        assumptions=payload.assumptions_and_unclear,
        missing_decisions=payload.missing_decisions,
        questions=payload.client_questions,
        rubric_audit=payload.rubric_audit,
        contradictions=payload.contradictions,
    )


@app.get("/api/briefs/{brief_id}", response_model=ProjectBriefResponse)
async def get_brief(brief_id: str) -> ProjectBriefResponse:
    if not settings.supabase_configured:
        raise HTTPException(status_code=404, detail="Supabase persistence is not configured on this server.")
    brief = await fetch_brief_from_supabase(brief_id, settings)
    if not brief:
        raise HTTPException(status_code=404, detail="Brief not found.")
    return brief


@app.put("/api/briefs/{brief_id}")
async def update_brief(brief_id: str, payload: SaveBriefRequest) -> dict:
    if not settings.supabase_configured:
        return {"persistence_status": "local_session_only", "brief_id": brief_id}
    payload.brief.brief_id = brief_id
    saved = await save_brief_to_supabase(payload.brief, settings)
    return {
        "persistence_status": "saved_supabase" if saved else "local_session_only",
        "brief_id": brief_id,
    }
