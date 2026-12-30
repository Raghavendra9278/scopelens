from __future__ import annotations

from typing import Optional

import httpx

from app.config import Settings
from app.schemas import ProjectBriefResponse


async def save_brief_to_supabase(brief: ProjectBriefResponse, settings: Settings) -> bool:
    if not settings.supabase_configured:
        return False
    url = f"{settings.supabase_url}/rest/v1/scopelens_briefs"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    payload = {
        "id": brief.brief_id,
        "project_name": brief.project_name,
        "detected_category": brief.detected_category.value,
        "original_request": brief.original_request,
        "readiness_score": brief.readiness.score,
        "analysis_mode": brief.analysis_mode,
        "brief_json": brief.model_dump(mode="json"),
        "updated_at": brief.updated_at,
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            return resp.status_code in {200, 201, 204}
    except Exception:
        return False


async def fetch_brief_from_supabase(brief_id: str, settings: Settings) -> Optional[ProjectBriefResponse]:
    if not settings.supabase_configured:
        return None
    url = f"{settings.supabase_url}/rest/v1/scopelens_briefs?id=eq.{brief_id}&select=brief_json"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return None
            rows = resp.json()
            if not rows:
                return None
            return ProjectBriefResponse.model_validate(rows[0]["brief_json"])
    except Exception:
        return None
