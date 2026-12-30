from __future__ import annotations

import os
import sys
import unittest

from pydantic import ValidationError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import Settings
from app.pipeline import compile_project_brief
from app.rubrics import DOMAIN_RUBRICS, resolve_category
from app.schemas import (
    AnalyzeRequest,
    Classification,
    DomainCategory,
    Priority,
    RawClaimCandidate,
    RawDeliverableCandidate,
    RawLLMExtraction,
    RawMissingCandidate,
    RawQuestionCandidate,
    RiskLevel,
    VerificationStatus,
)
from app.scoring import calculate_readiness_score
from app.verifier import (
    check_edit_evidence_alignment,
    detect_contradictions,
    verify_quote_span,
    verify_requirements,
)


TEN_TEST_SCENARIOS = [
    ("01_very_vague", "Need an app for my business. Something clean and fast, launch soon."),
    (
        "02_detailed_request",
        "Build a booking app for three clinics in Chennai with doctor slot availability, "
        "patient OTP login, 24-hour cancellation rules, rescheduling, Razorpay deposits with full refund on "
        "24h notice, WhatsApp alerts via Meta Cloud API, IST timezone support, and DPDP consent tracking. "
        "Target launch 2027-02-20 using our Figma designs and brand guidelines.",
    ),
    (
        "03_ecommerce_platform",
        "We need an e-commerce website to sell handmade silk sarees with product catalog, size and colour variants, "
        "shopping cart, and Razorpay checkout. Customers want WhatsApp order updates and GST invoices. Launch in 6 weeks.",
    ),
    (
        "04_booking_application",
        "Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month.",
    ),
    (
        "05_mobile_application",
        "Build an iOS and Android fitness app using Flutter with offline mode, GPS location tracking for runs, "
        "push notifications, and Google Sign-In. Target launch 2027-02-15 with Figma designs.",
    ),
    (
        "06_business_website",
        "Create a business website for our corporate law firm with a contact form, lead capture, and blog CMS. "
        "SEO friendly, clean UI, launch next month.",
    ),
    (
        "07_contradictory_requirements",
        "Build a completely free web only platform with no login required, yet users need a personal dashboard "
        "with saved history, Razorpay checkout, and iOS and Android push notifications launched this week.",
    ),
    (
        "08_unclear_timelines",
        "Need a college management system with attendance tracking, timetable, and exam results. "
        "Budget friendly, super modern UI, launch ASAP or maybe next month.",
    ),
    (
        "09_explicit_plus_missing",
        "Build a food delivery app for our town with menu browsing, restaurant panel, driver app, "
        "live order tracking, and UPI payments. Android and iOS. Make it fast and scalable.",
    ),
    ("10_extremely_short", "Booking app."),
]


class TestScopeLensVerifierAndPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.demo_settings = Settings(
            gemini_api_key="",
            supabase_url="",
            supabase_service_role_key="",
            allow_demo_fallback=True,
        )

    def test_exact_and_normalized_quote_verification(self) -> None:
        raw = "Build us a booking app for three clinics with WhatsApp alerts.\nClean UI."
        exact = verify_quote_span("for three clinics", raw)
        self.assertTrue(exact.matched)
        self.assertEqual(exact.status, VerificationStatus.VERIFIED_EXACT)
        self.assertEqual(raw[exact.start:exact.end], "for three clinics")

        # Smart quote / case / whitespace normalization
        norm = verify_quote_span("whatsapp   alerts", raw)
        self.assertTrue(norm.matched)
        self.assertEqual(norm.status, VerificationStatus.VERIFIED_NORMALIZED)
        self.assertEqual(raw[norm.start:norm.end], "WhatsApp alerts")

    def test_hallucinated_empty_and_trivial_quotes_blocked(self) -> None:
        raw = "Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month."
        candidates = [
            RawClaimCandidate(
                title="Multi-clinic booking",
                description="Supports three clinics.",
                classification=Classification.CONFIRMED,
                source_quote="for three clinics",
                risk_level=RiskLevel.LOW,
            ),
            RawClaimCandidate(
                title="Patient login with OAuth",
                description="Hallucinated login requirement.",
                classification=Classification.CONFIRMED,
                source_quote="secure patient login via Google",  # NOT IN RAW TEXT!
                risk_level=RiskLevel.MEDIUM,
            ),
            RawClaimCandidate(
                title="Refund ledger",
                description="Empty quote claim.",
                classification=Classification.CONFIRMED,
                source_quote="",
                risk_level=RiskLevel.HIGH,
            ),
            RawClaimCandidate(
                title="RBAC security model",
                description="Stopword-only quote abuse.",
                classification=Classification.CONFIRMED,
                source_quote="the app",
                risk_level=RiskLevel.HIGH,
            ),
        ]
        confirmed, assumptions, stats = verify_requirements(candidates, raw)
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0].title, "Multi-clinic booking")
        self.assertEqual(len(assumptions), 3)
        self.assertEqual(stats.downgraded_claims, 3)
        self.assertEqual(stats.rejected_quote_not_found, 1)
        self.assertEqual(stats.rejected_no_quote, 1)
        self.assertEqual(stats.rejected_trivial_quote, 1)
        self.assertEqual(stats.unverified_confirmed_count, 0)
        self.assertEqual(stats.evidence_integrity_pct, 100.0)
        # Ensure fabricated quote was NOT stored as locked evidence
        for a in assumptions:
            self.assertIsNone(a.source_quote)

    def test_edit_reverification_flags_expanded_scope(self) -> None:
        raw = "Build us a booking app for three clinics with WhatsApp alerts."
        # Benign minor tweak stays confirmed
        ok = check_edit_evidence_alignment(
            original_title="WhatsApp notifications",
            original_description="Send appointment alerts via WhatsApp.",
            edited_title="WhatsApp appointment alerts",
            edited_description="Send automated alerts via WhatsApp.",
            source_quote="WhatsApp alerts",
            original_request=raw,
        )
        self.assertFalse(ok.requires_reverification)
        self.assertEqual(ok.classification, Classification.CONFIRMED)

        # Adding unbacked scope ("Stripe payment refunds") MUST trigger NEEDS_REVERIFICATION
        flagged = check_edit_evidence_alignment(
            original_title="WhatsApp notifications",
            original_description="Send appointment alerts via WhatsApp.",
            edited_title="WhatsApp alerts and Stripe payments",
            edited_description="Send alerts and process Stripe payment refunds automatically.",
            source_quote="WhatsApp alerts",
            original_request=raw,
        )
        self.assertTrue(flagged.requires_reverification)
        self.assertEqual(flagged.verification_status, VerificationStatus.NEEDS_REVERIFICATION)
        self.assertEqual(flagged.classification, Classification.ASSUMPTION_UNCLEAR)

    def test_forced_llm_hallucination_caught_end_to_end(self) -> None:
        raw = "Booking app for 3 clinics with WhatsApp alerts. Launch next month."
        fake_llm = RawLLMExtraction(
            detected_category=DomainCategory.BOOKING_APPOINTMENTS,
            suggested_project_name="Clinic Booking",
            summary="LLM test extraction with deliberate hallucination.",
            requirements=[
                RawClaimCandidate(
                    title="Three clinic booking",
                    description="Book across three clinics.",
                    classification=Classification.CONFIRMED,
                    source_quote="for 3 clinics",
                    rubric_key="time_zones",
                    risk_level=RiskLevel.LOW,
                ),
                RawClaimCandidate(
                    title="Patient login accounts",
                    description="Silently invented auth.",
                    classification=Classification.CONFIRMED,
                    source_quote="patient login accounts",  # hallucinated!
                    rubric_key="user_roles",
                    risk_level=RiskLevel.MEDIUM,
                ),
            ],
            missing_decisions=[],
            client_questions=[],
            deliverables=[
                RawDeliverableCandidate(
                    title="Fake requested Stripe checkout",
                    description="Invented explicit deliverable.",
                    source_type="EXPLICITLY_REQUESTED",
                    linked_evidence_quote="Stripe checkout",  # hallucinated!
                ),
                RawDeliverableCandidate(
                    title="WhatsApp notification integration",
                    description="Real explicit deliverable.",
                    source_type="EXPLICITLY_REQUESTED",
                    linked_evidence_quote="WhatsApp alerts",
                ),
            ],
        )
        brief = compile_project_brief(AnalyzeRequest(raw_request=raw), self.demo_settings, forced_extraction=fake_llm)
        self.assertEqual(len(brief.confirmed_requirements), 1)
        self.assertEqual(brief.verification_stats.downgraded_claims, 1)
        self.assertEqual(brief.verification_stats.unverified_confirmed_count, 0)
        # Hallucinated explicit deliverable must be downgraded to SUGGESTED
        d_map = {d.title: d for d in brief.deliverables}
        self.assertEqual(d_map["Fake requested Stripe checkout"].source_type, "SUGGESTED")
        self.assertEqual(d_map["WhatsApp notification integration"].source_type, "EXPLICITLY_REQUESTED")

    def test_empty_input_rejected_by_pydantic(self) -> None:
        with self.assertRaises(ValidationError):
            AnalyzeRequest(raw_request="   ")

    def test_missing_key_raises_when_fallback_disabled(self) -> None:
        strict_settings = Settings(gemini_api_key="", allow_demo_fallback=False)
        with self.assertRaises(Exception) as ctx:
            compile_project_brief(AnalyzeRequest(raw_request="Build a clinic booking app"), strict_settings)
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_five_domain_rubrics_loaded(self) -> None:
        self.assertEqual(len(DOMAIN_RUBRICS), 5)
        for cat in DomainCategory:
            self.assertGreaterEqual(len(DOMAIN_RUBRICS[cat]), 8)

    def test_all_ten_scenarios_end_to_end(self) -> None:
        scores = {}
        for name, text in TEN_TEST_SCENARIOS:
            brief = compile_project_brief(AnalyzeRequest(raw_request=text), self.demo_settings)
            # 1. Exact original request preserved untouched
            self.assertEqual(brief.original_request, text, f"{name}: original request altered")
            # 2. Demo mode explicitly disclosed when no Gemini key present
            self.assertTrue(brief.is_demo_mode)
            self.assertIn("DEMO ANALYSIS", brief.demo_notice or "")
            # 3. ZERO unverified confirmed requirements
            self.assertEqual(brief.verification_stats.unverified_confirmed_count, 0, f"{name}: unverified confirmed leak!")
            for req in brief.confirmed_requirements:
                self.assertIsNotNone(req.source_quote)
                self.assertIn(req.source_quote, text) if req.verification_status == VerificationStatus.VERIFIED_EXACT else None
            # 4. Readiness score bounds and repeatability
            self.assertGreaterEqual(brief.readiness.score, 0)
            self.assertLessEqual(brief.readiness.score, 100)
            recalc = calculate_readiness_score(
                raw_request=text,
                confirmed=brief.confirmed_requirements,
                assumptions=brief.assumptions_and_unclear,
                missing_decisions=brief.missing_decisions,
                questions=brief.client_questions,
                rubric_audit=brief.rubric_audit,
                contradictions=brief.contradictions,
            )
            self.assertEqual(recalc.score, brief.readiness.score, f"{name}: non-deterministic score")
            # 5. All 6 pipeline stages recorded
            self.assertEqual(len(brief.pipeline_trace), 6)
            scores[name] = (brief.detected_category.value, brief.readiness.score, brief.readiness.category,
                            len(brief.confirmed_requirements), len(brief.assumptions_and_unclear),
                            len(brief.missing_decisions), len(brief.client_questions), len(brief.contradictions))

        # Sanity ordering checks
        self.assertGreater(scores["02_detailed_request"][1], scores["04_booking_application"][1])
        self.assertGreater(scores["04_booking_application"][1], scores["10_extremely_short"][1] - 5)
        self.assertLessEqual(scores["10_extremely_short"][1], 25)
        self.assertGreaterEqual(scores["07_contradictory_requirements"][7], 3)  # no-login, free/checkout, web-only/mobile
        self.assertEqual(scores["03_ecommerce_platform"][0], "ecommerce_payments")
        self.assertEqual(scores["04_booking_application"][0], "booking_appointments")
        self.assertEqual(scores["05_mobile_application"][0], "mobile_apps")
        self.assertEqual(scores["06_business_website"][0], "business_service")

        # Print real diagnostic matrix for audit transparency
        print("\n--- 10-SCENARIO EXECUTION SUMMARY ---")
        for k, v in scores.items():
            print(f"{k:32s} | cat={v[0]:20s} | score={v[1]:3d} ({v[2]:19s}) | conf={v[3]} assump={v[4]} miss={v[5]} q={v[6]} contra={v[7]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
