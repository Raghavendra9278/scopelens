from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient

os.environ["GEMINI_API_KEY"] = ""
os.environ["ALLOW_DEMO_FALLBACK"] = "true"

from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_endpoint():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "gemini_configured" in body


def test_samples_and_rubrics_endpoints():
    s = client.get("/api/samples")
    assert s.status_code == 200
    assert len(s.json()) == 6

    rub = client.get("/api/rubrics")
    assert rub.status_code == 200
    assert len(rub.json()) == 5


def test_analyze_empty_rejected():
    r = client.post("/api/analyze", json={"raw_request": "   "})
    assert r.status_code == 422


def test_analyze_valid_request():
    raw = "Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month."
    r = client.post("/api/analyze", json={"raw_request": raw})
    assert r.status_code == 200
    data = r.json()
    assert data["original_request"] == raw
    assert data["verification_stats"]["unverified_confirmed_count"] == 0
    assert 0 <= data["readiness"]["score"] <= 100
    assert len(data["pipeline_trace"]) == 6


def test_reverify_endpoint_flags_unbacked_edit():
    r = client.post(
        "/api/reverify",
        json={
            "original_request": "Build us a booking app for three clinics with WhatsApp alerts.",
            "original_title": "WhatsApp alerts",
            "original_description": "Automated WhatsApp notifications.",
            "edited_title": "WhatsApp alerts with Stripe refunds",
            "edited_description": "Automated alerts and Stripe refund processing.",
            "source_quote": "WhatsApp alerts",
            "current_classification": "CONFIRMED",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["requires_reverification"] is True
    assert body["verification_status"] == "NEEDS_REVERIFICATION"
