from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from app.rubrics import DOMAIN_RUBRICS, resolve_category
from app.schemas import (
    Classification,
    DomainCategory,
    Priority,
    RawClaimCandidate,
    RawDeliverableCandidate,
    RawLLMExtraction,
    RawMissingCandidate,
    RawQuestionCandidate,
    RiskLevel,
)


def _find_exact(raw: str, pattern: str) -> Optional[str]:
    m = re.search(pattern, raw, flags=re.IGNORECASE)
    return m.group(0).strip() if m else None


# Pattern rules extracting genuinely grounded explicit spans with rubric_key links
_EXTRACTION_PATTERNS: List[Tuple[str, str, str, str, Optional[str], RiskLevel]] = [
    # Booking / clinics / slots
    (r"(?:for\s+)?(?:three|\d+)\s+(?:clinics?|branches|locations?|stores?|outlets?)", "Multi-location scope", "System must operate across the specified multiple physical locations.", "Multi-location operation is explicitly stated.", "time_zones", RiskLevel.LOW),
    (r"booking\s+app|appointment\s+booking|booking\s+platform|booking\s+system|book\s+appointments?|reservation\s+system", "Appointment booking workflow", "Core application enables scheduling and managing appointments or reservations.", "Core booking capability directly named in client text.", "booking_availability", RiskLevel.LOW),
    (r"whatsapp\s+(?:alerts?|reminders?|notifications?|messages?|updates?)", "WhatsApp notifications", "Automated alerts or reminders delivered over WhatsApp.", "WhatsApp messaging channel explicitly requested.", "notifications", RiskLevel.MEDIUM),
    (r"sms\s+(?:alerts?|reminders?|notifications?|otp)", "SMS notifications", "Outbound SMS messages/alerts requested.", "SMS channel explicitly mentioned.", "notifications", RiskLevel.MEDIUM),
    (r"email\s+(?:alerts?|reminders?|notifications?|receipts?|confirmations?)", "Email notifications", "Automated email alerts or confirmations.", "Email notification explicitly mentioned.", "notifications", RiskLevel.LOW),
    (r"push\s+notifications?", "Push notifications", "Device push notifications delivered to end users.", "Push alerts explicitly requested.", "notifications", RiskLevel.LOW),
    # Payments / e-commerce
    (r"razorpay|stripe|paypal|upi|cash\s+on\s+delivery|\bcod\b", "Payment method / gateway", "Supports the explicitly requested payment provider or method.", "Payment integration directly named by the client.", "payment_gateway", RiskLevel.LOW),
    (r"product\s+catalog(?:ue)?|product\s+listing|variants?|sku\s+management|size\s+and\s+colou?r", "Product catalog", "Structured storefront catalogue with products/variants.", "Catalogue requirement directly cited.", "product_catalogue", RiskLevel.LOW),
    (r"shopping\s+cart|add\s+to\s+cart|\bcart\b", "Shopping cart", "Users can accumulate selected items in a cart prior to purchase.", "Cart explicitly named.", "cart", RiskLevel.LOW),
    (r"checkout(?:\s+flow)?|guest\s+checkout", "Checkout workflow", "Structured purchase completion and checkout workflow.", "Checkout explicitly stated.", "checkout", RiskLevel.LOW),
    (r"shipping|courier|shiprocket|home\s+delivery|live\s+tracking|delivery\s+tracking", "Shipping & delivery tracking", "Fulfillment, shipping calculation, or order tracking workflow.", "Delivery/shipping explicitly mentioned.", "shipping", RiskLevel.MEDIUM),
    (r"returns?|refunds?|refund\s+policy|cancellations?|free\s+cancellation|reschedul(?:e|ing)", "Cancellation / refund / reschedule rule", "Client specifies cancellation, refund, or rescheduling behaviour.", "Post-booking/order change rule explicitly referenced.", "cancellation_rules", RiskLevel.MEDIUM),
    (r"inventory(?:\s+tracking)?|stock\s+alerts?|stock\s+management", "Inventory tracking", "Track stock quantities across available items.", "Inventory capability explicitly requested.", "inventory", RiskLevel.LOW),
    (r"gst\s+invoices?|tax\s+invoices?|automated\s+invoic(?:e|ing)", "Tax / GST invoicing", "Generate compliant tax or GST invoices for transactions.", "Invoicing explicitly requested (return/refund policy still separate).", None, RiskLevel.MEDIUM),
    # Platforms & Auth
    (r"ios\s+and\s+android|android\s+and\s+ios|cross[- ]platform|flutter|react\s+native", "Cross-platform mobile (iOS & Android)", "Mobile application targets both iOS and Android platforms.", "Target mobile platforms explicitly specified.", "target_platforms", RiskLevel.LOW),
    (r"\bios\b|\biphone\b|\bswift\b", "iOS platform support", "Application must support Apple iOS devices.", "iOS explicitly requested.", "target_platforms", RiskLevel.LOW),
    (r"\bandroid\b|\bkotlin\b|\bplay\s+store\b", "Android platform support", "Application must support Android devices.", "Android explicitly requested.", "target_platforms", RiskLevel.LOW),
    (r"offline(?:\s+mode|\s+support|\s+first|\s+sync)?|works?\s+offline", "Offline support", "Core functionality operates offline with local storage/sync.", "Offline behaviour explicitly requested.", "offline_behaviour", RiskLevel.MEDIUM),
    (r"otp\s+login|google\s+sign[- ]in|apple\s+sign[- ]in|sso|role[- ]based(?:\s+access)?|mfa|2fa|admin\s+panel|admin\s+dashboard", "Authentication & role controls", "Explicit authentication method or admin access control requested.", "Auth/admin boundary explicitly stated.", "user_roles", RiskLevel.LOW),
    (r"gps|location\s+tracking|camera\s+access|bluetooth|qr\s+code", "Device hardware integration", "App uses specific native device hardware/permissions.", "Hardware permission explicitly requested.", "device_permissions", RiskLevel.MEDIUM),
    (r"\b(?:patient|student|faculty|staff|teacher|driver|vendor|customer|doctor)\s+(?:login|portal|dashboard|app|management|records?)\b", "Dedicated user role portal", "Explicit portal/dashboard or record view for a named user role.", "Named user role workflow explicitly stated.", "user_roles", RiskLevel.LOW),
    # Education / College / Food / Business
    (r"attendance(?:\s+tracking)?|grade(?:s|book)?|timetable|fee\s+payment|library|exam\s+results?|hostel", "Academic management module", "Specific college/academic workflow module named in request.", "Module explicitly requested.", "core_workflows", RiskLevel.LOW),
    (r"menu\s+browsing|restaurant\s+panel|driver\s+app|live\s+order\s+tracking|food\s+delivery", "Food delivery module", "Food ordering, restaurant dispatch, or courier tracking flow.", "Core food delivery feature explicitly named.", "shipping", RiskLevel.LOW),
    (r"contact\s+form|lead\s+capture|inquiry\s+form|quote\s+request|calendly|cms|blog|seo|multilingual", "Website conversion & content feature", "Explicit website lead-capture, CMS, or SEO capability.", "Feature directly named in client text.", "lead_capture", RiskLevel.LOW),
    (r"privacy\s+policy|terms\s+of\s+service|wcag|gdpr|dpdp|hipaa", "Compliance / legal requirement", "Named regulatory, privacy, or accessibility standard.", "Compliance item explicitly cited.", "registration_data", RiskLevel.MEDIUM),
    # Explicit dates / durations
    (r"\b202[5-9]-\d{2}-\d{2}\b|\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+202[5-9]\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2},?\s+202[5-9]\b", "Specific target date", "Concrete calendar target date provided by client.", "Exact target date grounded verbatim.", "timeline_design", RiskLevel.LOW),
    (r"figma(?:\s+designs?|\s+files?)?|brand\s+guidelines?|design\s+system|wireframes?", "Design assets referenced", "Client references concrete design artifacts or guidelines.", "Explicit design reference supplied.", "timeline_design", RiskLevel.LOW),
    (r"\b(?:\d+|one|two|three|four|five|six)\s+weeks?\b|\b\d+\s+days?\b|\b\d+\s+months?\b", "Target delivery duration", "Numeric duration stated for project delivery.", "Duration stated verbatim; confirm exact start/end dates.", "timeline_design", RiskLevel.MEDIUM),
    (r"\b(?:rs\.?|inr|usd|\$)\s*[\d,]+(?:k|l|lakhs?)?\b", "Stated budget figure", "Explicit budget constraint included in request.", "Budget quoted directly from client text.", "timeline_acceptance", RiskLevel.LOW),
    (r"\bno\s+login\b|\bwithout\s+login\b|\bguest\s+only\b|\bweb\s+only\b|\bcompletely\s+free\b|\bno\s+payment\b", "Explicit scope constraint", "Hard negative or boundary constraint stated by client.", "Explicit constraint preserved verbatim.", "user_roles", RiskLevel.MEDIUM),
    (r"\be[- ]?commerce\s+(?:site|website|store|platform)\b|\bonline\s+store\b", "E-commerce storefront", "Core online storefront for selling products.", "Storefront explicitly requested.", "product_catalogue", RiskLevel.LOW),
    (r"\b(?:business|company|law\s+firm|corporate)\s+website\b|\blanding\s+page\b", "Business web presence", "Public-facing website representing a business or service.", "Website purpose explicitly stated.", "pages_sitemap", RiskLevel.LOW),
    (r"\bcollege\s+management\s+system\b|\bclinic\s+management\b|\bhospital\s+management\b", "Management platform core", "Centralized operations management platform for the stated institution.", "Institution system explicitly stated.", "core_workflows", RiskLevel.LOW),
]

_VAGUE_PATTERNS: List[Tuple[str, str, str, str, RiskLevel]] = [
    (r"\bclean\s+ui\b|\bmodern\s+(?:ui|design|look)\b|\bnice\s+ui\b|\bsleek\b|\buser[- ]friendly\b|\bsimple\s+(?:ui|app|design)\b", "Subjective UI quality wording", "Client requested subjective visual polish without brand guidelines, wireframes, or acceptance criteria.", "Translate 'clean/modern' into concrete references, typography, and component states before design.", RiskLevel.MEDIUM),
    (r"\bnext\s+month\b|\basap\b|\bsoon\b|\burgent(?:ly)?\b|\bfast\b|\bquickly\b|\bthis\s+week\b", "Ambiguous timeline wording", "Target schedule is relative or urgent without a fixed calendar launch date or phased MVP scope.", "Confirm exact calendar launch date, review checkpoints, and hard MVP cut-off.", RiskLevel.HIGH),
    (r"\bscalable\b|\bhigh\s+performance\b|\bsecure\b|\benterprise[- ]grade\b", "Unquantified non-functional wording", "Non-functional expectation lacks measurable targets (concurrent users, uptime SLA, compliance standard).", "Define numeric load targets and specific security/compliance standards.", RiskLevel.MEDIUM),
    (r"\bcheap\b|\bbudget[- ]friendly\b|\breasonable\s+cost\b|\blow\s+cost\b", "Unspecified budget band", "Cost expectation is qualitative rather than a numeric range.", "Lock an explicit budget range so architecture choices stay realistic.", RiskLevel.MEDIUM),
    (r"\ball\s+features\b|\blike\s+(?:uber|swiggy|zomato|amazon|flipkart|airbnb|whatsapp|instagram)\b", "Open-ended benchmark reference", "Comparing against a mature product obscures which subset of features belongs in v1.", "Break down the exact v1 user journeys vs later phases.", RiskLevel.HIGH),
]


def _guess_project_name(raw_text: str, category: DomainCategory) -> str:
    defaults = {
        DomainCategory.BOOKING_APPOINTMENTS: "Appointment Booking Brief",
        DomainCategory.ECOMMERCE_PAYMENTS: "E-Commerce Storefront Brief",
        DomainCategory.MOBILE_APPS: "Mobile App Scope Brief",
        DomainCategory.BUSINESS_SERVICE: "Business Website Scope Brief",
        DomainCategory.WEB_SOFTWARE: "Software Platform Scope Brief",
    }
    if re.search(r"clinic", raw_text, re.I):
        return "Multi-Clinic Booking Platform"
    if re.search(r"college", raw_text, re.I):
        return "College Management System"
    if re.search(r"food\s+delivery", raw_text, re.I):
        return "Food Delivery Application"
    if re.search(r"law\s+firm|legal\s+advisory", raw_text, re.I):
        return "Legal Advisory Website"
    if re.search(r"fitness|habit", raw_text, re.I):
        return "Fitness & Habit Mobile App"
    if re.search(r"e[- ]?commerce|artisan|store|shop", raw_text, re.I):
        return "E-Commerce Storefront"
    return defaults[category]


def analyze_with_heuristics(
    raw_request: str,
    requested_category: Optional[str] = "auto",
) -> RawLLMExtraction:
    """Transparent, deterministic offline extractor used ONLY when live Gemini is unavailable or disabled."""
    category = resolve_category(requested_category, raw_request)
    text_lower = raw_request.lower()

    requirements: List[RawClaimCandidate] = []
    seen_titles = set()
    covered_keys = set()

    for pattern, title, desc, explanation, rkey, risk in _EXTRACTION_PATTERNS:
        m = re.search(pattern, raw_request, flags=re.IGNORECASE)
        if m and title not in seen_titles:
            snippet = m.group(0).strip()
            seen_titles.add(title)
            if rkey:
                covered_keys.add(rkey)
            requirements.append(
                RawClaimCandidate(
                    title=title,
                    description=desc,
                    classification=Classification.CONFIRMED,
                    source_quote=snippet,
                    risk_level=risk,
                    explanation=explanation,
                    confidence=0.88,
                    rubric_key=rkey,
                )
            )

    # Extract vague wording as ASSUMPTION_UNCLEAR (explicitly NOT CONFIRMED)
    for pattern, title, desc, explanation, risk in _VAGUE_PATTERNS:
        m = re.search(pattern, raw_request, flags=re.IGNORECASE)
        if m and title not in seen_titles:
            snippet = m.group(0).strip()
            seen_titles.add(title)
            requirements.append(
                RawClaimCandidate(
                    title=title,
                    description=desc,
                    classification=Classification.ASSUMPTION_UNCLEAR,
                    source_quote=snippet,
                    risk_level=risk,
                    explanation=explanation,
                    confidence=0.82,
                )
            )

    # Add domain-specific likely silent assumptions if not explicitly mentioned
    if category == DomainCategory.BOOKING_APPOINTMENTS and not re.search(r"\b(login|register|signup|account|guest)\b", text_lower):
        requirements.append(
            RawClaimCandidate(
                title="Patient/customer login accounts",
                description="Typical AI tools assume registered user accounts, but the client never requested login or registration.",
                classification=Classification.ASSUMPTION_UNCLEAR,
                source_quote=None,
                risk_level=RiskLevel.MEDIUM,
                explanation="Unconfirmed assumption — confirm guest booking vs registered accounts.",
                confidence=0.72,
                rubric_key="user_roles",
            )
        )
    if category == DomainCategory.ECOMMERCE_PAYMENTS and not re.search(r"\b(admin|cms|dashboard)\b", text_lower):
        requirements.append(
            RawClaimCandidate(
                title="Merchant admin panel for catalog & orders",
                description="Storefronts commonly assume a seller dashboard, though the request does not state how orders/products are managed.",
                classification=Classification.ASSUMPTION_UNCLEAR,
                source_quote=None,
                risk_level=RiskLevel.MEDIUM,
                explanation="Unconfirmed assumption — verify whether an admin UI or existing ERP/spreadsheet is used.",
                confidence=0.7,
                rubric_key="inventory",
            )
        )

    # Context-specific questions derived from actual client wording (never generic!)
    questions: List[RawQuestionCandidate] = []
    missing_candidates: List[RawMissingCandidate] = []

    if re.search(r"whatsapp", text_lower):
        questions.append(
            RawQuestionCandidate(
                question="Which WhatsApp Business API provider (Meta Cloud API, Twilio, Gupshup, or WATI) should be used, and do you have an approved Business Manager account?",
                reason="WhatsApp Business API integration, template approval, and per-message billing directly govern delivery timeline.",
                related_missing_title="Notification Channel & Provider",
                priority=Priority.HIGH,
                impact_if_unanswered="Meta/BSP approval delays can slip launch timelines by 1–3 weeks.",
            )
        )
    if re.search(r"three\s+clinics|3\s+clinics|multi[- ]clinic|branches|locations", text_lower):
        questions.append(
            RawQuestionCandidate(
                question="Should each clinic manage its own separate staff schedules, doctors, and patient records, or share one centralized pool across all locations?",
                reason="Single-tenant vs per-branch data isolation changes database schema and role permissions.",
                related_missing_title="Time Zones & Multi-Location Rules",
                priority=Priority.HIGH,
                impact_if_unanswered="Cross-clinic data leaks or schedule collisions can force a backend redesign.",
            )
        )
    if re.search(r"next\s+month|asap|this\s+week|soon|urgent", text_lower):
        questions.append(
            RawQuestionCandidate(
                question="What exact calendar date is the hard launch deadline, and which features are mandatory for day one vs Phase 2?",
                reason="Relative wording ('next month' / 'ASAP') cannot be scheduled without concrete milestones.",
                related_missing_title="Launch Date & Design Specificity",
                priority=Priority.HIGH,
                impact_if_unanswered="Scope conflicts surface late in development with no buffer for testing or approvals.",
            )
        )

    # Fill deliverables grounded in verified text + standard suggested deliverables
    deliverables: List[RawDeliverableCandidate] = []
    for req in requirements:
        if req.classification == Classification.CONFIRMED and req.source_quote:
            deliverables.append(
                RawDeliverableCandidate(
                    title=f"{req.title} module",
                    description=req.description,
                    source_type="EXPLICITLY_REQUESTED",
                    linked_evidence_quote=req.source_quote,
                )
            )
    # Cap explicit duplicates and add sensible clearly-labeled suggested deliverables
    deliverables = deliverables[:6]
    suggested_map: Dict[DomainCategory, List[Tuple[str, str]]] = {
        DomainCategory.BOOKING_APPOINTMENTS: [
            ("UI/UX wireframes & booking flow", "Responsive slot-selection, confirmation, and clinic schedule screens for sign-off."),
            ("Admin & clinic schedule management", "Proposed interface for managing doctors, operating hours, and bookings."),
            ("QA testing & deployment pipeline", "End-to-end slot conflict testing, messaging sandbox test, and production launch."),
        ],
        DomainCategory.ECOMMERCE_PAYMENTS: [
            ("Storefront UI & checkout UX", "Responsive product browsing, cart drawer, and checkout review screens."),
            ("Admin order & catalogue controls", "Proposed backend interface for updating products, stock, and order statuses."),
            ("Payment webhook QA & launch", "Test-mode payment/refund verification, security checks, and deployment."),
        ],
        DomainCategory.MOBILE_APPS: [
            ("Interactive app wireframes", "Key mobile screens, navigation flows, and empty/error states."),
            ("Backend API & staging environment", "Secure API endpoints, staging builds, and push notification test rig."),
            ("Store submission & QA pass", "Device matrix testing, TestFlight / Internal Testing track, and release checklist."),
        ],
        DomainCategory.BUSINESS_SERVICE: [
            ("Responsive visual design & prototype", "Desktop and mobile layouts for key landing and conversion pages."),
            ("Analytics, SEO metadata & launch QA", "Baseline meta tags, form delivery test, SSL/DNS cutover, and Lighthouse pass."),
        ],
        DomainCategory.WEB_SOFTWARE: [
            ("Architecture & role matrix design", "Wireframes, data schema, and RBAC permission specification."),
            ("QA testing & production deployment", "Automated smoke tests, environment configuration, and launch handover."),
        ],
    }
    for stitle, sdesc in suggested_map[category]:
        deliverables.append(
            RawDeliverableCandidate(
                title=stitle,
                description=sdesc,
                source_type="SUGGESTED",
                linked_evidence_quote=None,
            )
        )

    word_count = len(raw_request.split())
    n_conf = sum(1 for r in requirements if r.classification == Classification.CONFIRMED)
    summary = (
        f"Heuristic demo compilation ({word_count} words analyzed): identified {n_conf} explicitly referenced "
        f"item(s) under {category.value.replace('_', ' ').title()}, separated vague wording into unconfirmed "
        "assumptions, and audited missing decisions against the domain rubric. Configure a live backend API key "
        "for deeper semantic extraction."
    )

    # Note: remaining rubric gaps and questions are synthesized cleanly in pipeline.py Stage 4/5
    return RawLLMExtraction(
        detected_category=category,
        suggested_project_name=_guess_project_name(raw_request, category),
        summary=summary,
        requirements=requirements,
        missing_decisions=missing_candidates,
        client_questions=questions,
        deliverables=deliverables,
    )
