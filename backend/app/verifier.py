from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.schemas import (
    Classification,
    ContradictionItem,
    RawClaimCandidate,
    RequirementItem,
    ReverifyResponse,
    RiskLevel,
    VerificationStats,
    VerificationStatus,
)

# Minimal stopword set so trivial quotes like "the app" or "a" cannot verify complex requirements.
_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "for", "with", "of", "to", "in", "on", "at",
    "by", "is", "are", "be", "we", "us", "our", "me", "my", "i", "it", "this", "that",
    "want", "need", "build", "make", "create", "please", "app", "website", "system",
    "platform", "project", "feature", "very", "good", "nice", "some", "also", "as",
}

_SMART_TRANS = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
})

# High-impact scope keywords: adding these during manual editing flags re-verification
_HIGH_IMPACT_SCOPE_TERMS = {
    "payment", "payments", "stripe", "razorpay", "paypal", "upi", "refund", "refunds",
    "subscription", "billing", "invoice", "tax", "gst", "login", "auth", "authentication",
    "oauth", "sso", "mfa", "admin", "rbac", "ios", "android", "offline", "whatsapp",
    "sms", "email", "push", "hipaa", "gdpr", "dpdp", "multi-clinic", "multi-tenant",
    "inventory", "shipping", "gps", "tracking", "analytics", "ai", "chatbot",
}


@dataclass(frozen=True)
class QuoteMatchResult:
    matched: bool
    status: VerificationStatus
    start: Optional[int]
    end: Optional[int]
    matched_text: Optional[str]
    note: str


def normalize_with_offsets(text: str) -> Tuple[str, List[int]]:
    """Lowercases text, normalizes smart quotes/dashes, collapses whitespace, and records original char indices."""
    text = text.translate(_SMART_TRANS)
    norm_chars: List[str] = []
    offsets: List[int] = []
    prev_space = True
    for idx, ch in enumerate(text):
        if ch.isspace():
            if not prev_space:
                norm_chars.append(" ")
                offsets.append(idx)
                prev_space = True
        else:
            norm_chars.append(ch.lower())
            offsets.append(idx)
            prev_space = False
    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        offsets.pop()
    return "".join(norm_chars), offsets


def normalize_text(text: str) -> str:
    norm, _ = normalize_with_offsets(text)
    return norm


def _content_tokens(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", text.translate(_SMART_TRANS).lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def _is_trivial_quote(quote: str) -> bool:
    stripped = quote.strip().strip('"').strip("'").strip(".,;:!?")
    if len(stripped) < 3:
        return True
    tokens = re.findall(r"[a-z0-9]+", stripped.lower())
    if not tokens:
        return True
    meaningful = [t for t in tokens if t not in _STOPWORDS]
    # Allow explicit numbers like "3 clinics" or "24h"
    has_digit = any(any(ch.isdigit() for ch in t) for t in tokens)
    return len(meaningful) == 0 and not has_digit


def verify_quote_span(quote: Optional[str], raw_request: str) -> QuoteMatchResult:
    """Deterministic safety gate checking whether source_quote exists verbatim in raw_request."""
    if not quote or not quote.strip():
        return QuoteMatchResult(
            matched=False,
            status=VerificationStatus.REJECTED_NO_QUOTE,
            start=None,
            end=None,
            matched_text=None,
            note="No supporting quotation provided. Auto-downgraded from CONFIRMED.",
        )

    cleaned_quote = quote.strip().strip('"').strip("'").strip()
    # Allow quotes that legitimately contain wrapping double quotes only if inner matches
    candidate_quotes = [quote.strip()]
    if cleaned_quote and cleaned_quote != quote.strip():
        candidate_quotes.append(cleaned_quote)

    for q in candidate_quotes:
        if _is_trivial_quote(q):
            return QuoteMatchResult(
                matched=False,
                status=VerificationStatus.REJECTED_TRIVIAL_QUOTE,
                start=None,
                end=None,
                matched_text=None,
                note=f"Quotation '{q}' is too generic or stopword-only to verify a concrete requirement.",
            )

    # 1. Exact substring match (preferred)
    for q in candidate_quotes:
        idx = raw_request.find(q)
        if idx != -1:
            return QuoteMatchResult(
                matched=True,
                status=VerificationStatus.VERIFIED_EXACT,
                start=idx,
                end=idx + len(q),
                matched_text=raw_request[idx : idx + len(q)],
                note="Exact verbatim span verified in original request.",
            )

    # 2. Case/whitespace/smart-quote normalized match mapped back to exact original offsets
    norm_raw, offsets = normalize_with_offsets(raw_request)
    for q in candidate_quotes:
        norm_q = normalize_text(q)
        if not norm_q:
            continue
        pos = norm_raw.find(norm_q)
        if pos != -1:
            orig_start = offsets[pos]
            end_norm_idx = pos + len(norm_q) - 1
            orig_end = offsets[end_norm_idx] + 1
            exact_slice = raw_request[orig_start:orig_end]
            return QuoteMatchResult(
                matched=True,
                status=VerificationStatus.VERIFIED_NORMALIZED,
                start=orig_start,
                end=orig_end,
                matched_text=exact_slice,
                note="Verified after case/whitespace/punctuation normalization; linked to exact source span.",
            )

    return QuoteMatchResult(
        matched=False,
        status=VerificationStatus.REJECTED_QUOTE_NOT_FOUND,
        start=None,
        end=None,
        matched_text=None,
        note=(
            f"Quoted text '{quote.strip()}' was NOT found verbatim in the original request. "
            "Blocked from CONFIRMED status to prevent silent hallucination."
        ),
    )


def verify_requirements(
    candidates: List[RawClaimCandidate],
    raw_request: str,
) -> Tuple[List[RequirementItem], List[RequirementItem], VerificationStats]:
    """Separates LLM/heuristic candidate claims into strictly verified CONFIRMED vs ASSUMPTION_UNCLEAR."""
    confirmed: List[RequirementItem] = []
    assumptions: List[RequirementItem] = []

    downgraded = 0
    rejected_no_quote = 0
    rejected_not_found = 0
    rejected_trivial = 0

    seen_confirmed_signatures = set()
    seen_assumption_signatures = set()

    for idx, c in enumerate(candidates, start=1):
        req_id = f"req-{idx:02d}-{uuid.uuid4().hex[:4]}"
        sig = normalize_text(c.title)

        if c.classification == Classification.CONFIRMED:
            match = verify_quote_span(c.source_quote, raw_request)
            if match.matched:
                if sig in seen_confirmed_signatures:
                    continue
                seen_confirmed_signatures.add(sig)
                confirmed.append(
                    RequirementItem(
                        id=req_id,
                        title=c.title.strip(),
                        description=c.description.strip(),
                        classification=Classification.CONFIRMED,
                        original_classification=Classification.CONFIRMED,
                        source_quote=match.matched_text,
                        quote_start=match.start,
                        quote_end=match.end,
                        verification_status=match.status,
                        verification_note=match.note,
                        risk_level=c.risk_level,
                        explanation=c.explanation.strip(),
                        confidence=c.confidence,
                        rubric_key=c.rubric_key,
                        original_title=c.title.strip(),
                        original_description=c.description.strip(),
                    )
                )
            else:
                downgraded += 1
                if match.status == VerificationStatus.REJECTED_NO_QUOTE:
                    rejected_no_quote += 1
                elif match.status == VerificationStatus.REJECTED_QUOTE_NOT_FOUND:
                    rejected_not_found += 1
                elif match.status == VerificationStatus.REJECTED_TRIVIAL_QUOTE:
                    rejected_trivial += 1

                if sig in seen_assumption_signatures:
                    continue
                seen_assumption_signatures.add(sig)
                assumptions.append(
                    RequirementItem(
                        id=req_id,
                        title=c.title.strip(),
                        description=c.description.strip(),
                        classification=Classification.ASSUMPTION_UNCLEAR,
                        original_classification=Classification.CONFIRMED,
                        source_quote=None,  # Never store unverified/fabricated quotes as locked evidence
                        quote_start=None,
                        quote_end=None,
                        verification_status=match.status,
                        verification_note=match.note,
                        risk_level=RiskLevel.HIGH if c.risk_level == RiskLevel.LOW else c.risk_level,
                        explanation=c.explanation.strip() or "Downgraded by deterministic evidence gate.",
                        confidence=c.confidence,
                        rubric_key=c.rubric_key,
                        original_title=c.title.strip(),
                        original_description=c.description.strip(),
                    )
                )
        else:
            # Verify optional quote reference for ASSUMPTION_UNCLEAR only if genuinely present
            valid_quote = None
            q_start = None
            q_end = None
            if c.source_quote:
                m = verify_quote_span(c.source_quote, raw_request)
                if m.matched:
                    valid_quote = m.matched_text
                    q_start = m.start
                    q_end = m.end

            if sig in seen_assumption_signatures:
                continue
            seen_assumption_signatures.add(sig)
            assumptions.append(
                RequirementItem(
                    id=req_id,
                    title=c.title.strip(),
                    description=c.description.strip(),
                    classification=Classification.ASSUMPTION_UNCLEAR,
                    original_classification=c.classification,
                    source_quote=valid_quote,
                    quote_start=q_start,
                    quote_end=q_end,
                    verification_status=VerificationStatus.AI_INFERRED,
                    verification_note=(
                        "Ambiguous wording referenced directly from request — needs exact definition."
                        if valid_quote
                        else "Inferred interpretation with no verbatim backing quote in the request."
                    ),
                    risk_level=c.risk_level,
                    explanation=c.explanation.strip(),
                    confidence=c.confidence,
                    rubric_key=c.rubric_key,
                    original_title=c.title.strip(),
                    original_description=c.description.strip(),
                )
            )

    total = len(confirmed) + len(assumptions)
    # Audit guarantee: double-check zero unverified confirmed items exist
    unverified_confirmed = sum(
        1 for item in confirmed
        if item.verification_status not in {VerificationStatus.VERIFIED_EXACT, VerificationStatus.VERIFIED_NORMALIZED}
        or not item.source_quote
    )
    integrity_pct = 100.0 if len(confirmed) == 0 else round(((len(confirmed) - unverified_confirmed) / len(confirmed)) * 100.0, 1)

    stats = VerificationStats(
        total_extracted_claims=total,
        verified_confirmed=len(confirmed),
        assumptions_and_unclear=len(assumptions),
        downgraded_claims=downgraded,
        rejected_no_quote=rejected_no_quote,
        rejected_quote_not_found=rejected_not_found,
        rejected_trivial_quote=rejected_trivial,
        unverified_confirmed_count=unverified_confirmed,
        evidence_integrity_pct=integrity_pct,
    )
    return confirmed, assumptions, stats


def detect_contradictions(raw_request: str) -> List[ContradictionItem]:
    """Deterministically flags direct internal contradictions in client wording."""
    text_lower = raw_request.lower()
    contradictions: List[ContradictionItem] = []

    def _find_snippet(pattern: str) -> Optional[str]:
        m = re.search(pattern, raw_request, flags=re.IGNORECASE)
        return m.group(0).strip() if m else None

    rules = [
        (
            "contra-auth",
            "No-login conflict with personal account features",
            r"\b(no login|without login|no account|no signup|no registration|guest only)\b",
            r"\b(saved history|user profile|personal dashboard|my orders|role[- ]based|loyalty points|track past|admin and user|member area)\b",
            "Clarify whether features require authentication or rely strictly on anonymous session links/order IDs.",
        ),
        (
            "contra-platform",
            "Single-platform constraint conflicts with mobile app wording",
            r"\b(web only|browser only|website only|no mobile app)\b",
            r"\b(ios and android|play store|app store|native mobile|offline mobile|push notification|flutter|react native)\b",
            "Confirm whether v1 is strictly a responsive web app or includes native app-store builds.",
        ),
        (
            "contra-pricing",
            "Free usage statement conflicts with payment/checkout requirement",
            r"\b(completely free|100% free|no payment|free for all|free app|no checkout)\b",
            r"\b(stripe|razorpay|payment gateway|paid subscription|checkout|charge users|in-app purchase|paid plan|booking deposit)\b",
            "Clarify which tier or flow is free versus monetized.",
        ),
        (
            "contra-offline",
            "Real-time sync conflicts with offline-only requirement",
            r"\b(offline only|no internet|no backend|no server)\b",
            r"\b(real[- ]time|live sync|whatsapp|multi-device sync|cloud backup|live tracking)\b",
            "Specify which actions must work offline vs require an active backend connection.",
        ),
        (
            "contra-timeline",
            "Aggressive deadline conflicts with broad platform scope",
            r"\b(in 3 days|in a week|this week|within 7 days|tomorrow|next week)\b",
            r"\b(multi-vendor|erp|marketplace|ios and android|payment gateway|hipaa|ai chatbot|full crm|analytics dashboard)\b",
            "Freeze a narrow v1 MVP for the target date and move remaining modules to Phase 2.",
        ),
    ]

    for cid, title, pat_a, pat_b, hint in rules:
        qa = _find_snippet(pat_a)
        qb = _find_snippet(pat_b)
        if qa and qb:
            contradictions.append(
                ContradictionItem(
                    id=cid,
                    title=title,
                    description=f"Client wrote '{qa}' alongside '{qb}', which pull architecture in conflicting directions.",
                    quote_a=qa,
                    quote_b=qb,
                    risk_level=RiskLevel.HIGH,
                    resolution_hint=hint,
                )
            )

    # Extra explicit wording check: "free" with "commission" or "subscription"
    if not any(c.id == "contra-pricing" for c in contradictions):
        if re.search(r"\bfree\b", text_lower) and re.search(r"\b(deposit|subscription|commission|paid tier)\b", text_lower):
            qa = _find_snippet(r"\bfree\b")
            qb = _find_snippet(r"\b(deposit|subscription|commission|paid tier)\b")
            contradictions.append(
                ContradictionItem(
                    id="contra-pricing-soft",
                    title="Possible pricing model ambiguity",
                    description=f"Request mentions both '{qa}' and '{qb}' — confirm what is free vs billable.",
                    quote_a=qa,
                    quote_b=qb,
                    risk_level=RiskLevel.MEDIUM,
                    resolution_hint="Document pricing boundaries per user role before implementation.",
                )
            )

    return contradictions


def check_edit_evidence_alignment(
    original_title: str,
    original_description: str,
    edited_title: str,
    edited_description: str,
    source_quote: Optional[str],
    original_request: str,
) -> ReverifyResponse:
    """Flags manually edited CONFIRMED requirements whenever edits outgrow the original quote."""
    match = verify_quote_span(source_quote, original_request)
    if not match.matched:
        return ReverifyResponse(
            classification=Classification.ASSUMPTION_UNCLEAR,
            verification_status=VerificationStatus.NEEDS_REVERIFICATION,
            requires_reverification=True,
            reason="Original source quote is missing or no longer matches the client request verbatim.",
        )

    orig_norm = normalize_text(f"{original_title} {original_description}")
    edit_norm = normalize_text(f"{edited_title} {edited_description}")
    if orig_norm == edit_norm:
        return ReverifyResponse(
            classification=Classification.CONFIRMED,
            verification_status=match.status,
            requires_reverification=False,
            reason="Requirement unchanged — original verbatim evidence remains valid.",
            quote_start=match.start,
            quote_end=match.end,
        )

    # Check if new high-impact scope keywords were introduced without appearing in original request
    orig_tokens = set(_content_tokens(f"{original_title} {original_description}"))
    edit_tokens = set(_content_tokens(f"{edited_title} {edited_description}"))
    raw_tokens = set(_content_tokens(original_request))
    quote_tokens = set(_content_tokens(match.matched_text or ""))

    added_tokens = edit_tokens - orig_tokens
    unsupported_scope_terms = sorted(
        t for t in added_tokens if t in _HIGH_IMPACT_SCOPE_TERMS and t not in raw_tokens and t not in quote_tokens
    )
    if unsupported_scope_terms:
        joined = ", ".join(unsupported_scope_terms)
        return ReverifyResponse(
            classification=Classification.ASSUMPTION_UNCLEAR,
            verification_status=VerificationStatus.NEEDS_REVERIFICATION,
            requires_reverification=True,
            reason=(
                f"Edited requirement introduces new scope terms ({joined}) not supported by "
                f"the quoted evidence \"{match.matched_text}\"."
            ),
            quote_start=match.start,
            quote_end=match.end,
        )

    # Check core keyword retention vs original claim
    if orig_tokens:
        overlap = len(orig_tokens & edit_tokens) / len(orig_tokens)
        if overlap < 0.45:
            return ReverifyResponse(
                classification=Classification.ASSUMPTION_UNCLEAR,
                verification_status=VerificationStatus.NEEDS_REVERIFICATION,
                requires_reverification=True,
                reason=(
                    f"Substantial wording change detected ({int(overlap * 100)}% overlap with original item). "
                    f"Re-verify against \"{match.matched_text}\" before treating as confirmed."
                ),
                quote_start=match.start,
                quote_end=match.end,
            )

    # Also catch significant expansion not backed by quote tokens
    added_non_raw = [t for t in added_tokens if t not in raw_tokens and len(t) >= 4]
    if len(added_non_raw) >= 4:
        return ReverifyResponse(
            classification=Classification.ASSUMPTION_UNCLEAR,
            verification_status=VerificationStatus.NEEDS_REVERIFICATION,
            requires_reverification=True,
            reason=(
                f"Added {len(added_non_raw)} new concepts not found in the original request. "
                "Flagged for re-verification."
            ),
            quote_start=match.start,
            quote_end=match.end,
        )

    return ReverifyResponse(
        classification=Classification.CONFIRMED,
        verification_status=match.status,
        requires_reverification=False,
        reason="Minor wording refinement stays aligned with the locked verbatim evidence.",
        quote_start=match.start,
        quote_end=match.end,
    )
