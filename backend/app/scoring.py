from __future__ import annotations

import re
from typing import List, Sequence

from app.schemas import (
    ClientQuestionItem,
    ContradictionItem,
    MissingDecisionItem,
    Priority,
    ReadinessScore,
    RequirementItem,
    RiskLevel,
    RubricCheckResult,
    ScoreBreakdownFactor,
    VerificationStatus,
)

_VAGUE_TIMELINE_RE = re.compile(
    r"\b(next month|asap|soon|quickly|urgent|fast|couple of weeks|shortly|eventually)\b",
    re.IGNORECASE,
)
_EXACT_DATE_RE = re.compile(
    r"(\b202[5-9]-\d{2}-\d{2}\b|\b\d{1,2}[/-]\d{1,2}[/-]202[5-9]\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b|\b\d{1,2}\s+(?:weeks?|days?|months?)\b)",
    re.IGNORECASE,
)
_VAGUE_UI_RE = re.compile(
    r"\b(clean ui|nice ui|modern ui|good design|user[- ]friendly|sleek|simple design|looks good|beautiful)\b",
    re.IGNORECASE,
)
_SPECIFIC_UI_RE = re.compile(
    r"\b(figma|wireframe|brand guide|palette|wcag|material design|tailwind|design system|mockup)\b",
    re.IGNORECASE,
)


def calculate_readiness_score(
    raw_request: str,
    confirmed: Sequence[RequirementItem],
    assumptions: Sequence[RequirementItem],
    missing_decisions: Sequence[MissingDecisionItem],
    questions: Sequence[ClientQuestionItem],
    rubric_audit: Sequence[RubricCheckResult],
    contradictions: Sequence[ContradictionItem] = (),
) -> ReadinessScore:
    """Transparent, deterministic 0–100 Readiness Score (never invented by LLM).

    Weights:
      - Evidence Coverage:            30 pts
      - Domain Rubric Completeness:   40 pts
      - Risk & Blocker Clarity:       20 pts
      - Actionability & Constraints:  10 pts
    """
    # Guard against unverified items inflating the score
    verified_confirmed = [
        r for r in confirmed
        if r.verification_status in {VerificationStatus.VERIFIED_EXACT, VerificationStatus.VERIFIED_NORMALIZED}
        and r.source_quote
    ]
    n_conf = len(verified_confirmed)
    n_assump = len(assumptions)
    total_claims = n_conf + n_assump

    # 1. Evidence Coverage (30 pts): combines volume (up to 6 verified reqs) + ratio of verified vs inferred
    volume_pts = min(1.0, n_conf / 6.0) * 16.0
    ratio_pts = (n_conf / total_claims) * 14.0 if total_claims > 0 else 0.0
    evidence_pts = round(volume_pts + ratio_pts, 1)

    # 2. Domain Rubric Completeness (40 pts): weighted across applicable slots only
    importance_weights = {"core": 2.0, "conditional": 1.0, "optional": 0.5}
    applicable_slots = [s for s in rubric_audit if s.applicable]
    if applicable_slots:
        total_w = sum(importance_weights.get(s.importance, 1.0) for s in applicable_slots)
        earned_w = 0.0
        covered_count = 0
        unclear_count = 0
        for s in applicable_slots:
            w = importance_weights.get(s.importance, 1.0)
            if s.status == "covered":
                earned_w += w * 1.0
                covered_count += 1
            elif s.status == "unclear":
                earned_w += w * 0.4
                unclear_count += 1
        rubric_pts = round((earned_w / total_w) * 40.0, 1) if total_w > 0 else 0.0
    else:
        covered_count = 0
        unclear_count = 0
        rubric_pts = 0.0

    # 3. Risk & Blocker Clarity (20 pts): penalize HIGH missing decisions, open HIGH questions, contradictions
    high_missing = sum(1 for m in missing_decisions if m.is_applicable and m.risk_level == RiskLevel.HIGH)
    med_missing = sum(1 for m in missing_decisions if m.is_applicable and m.risk_level == RiskLevel.MEDIUM)
    high_questions = sum(1 for q in questions if q.priority == Priority.HIGH and not q.answer_text)
    n_contra = len(contradictions)

    penalty = min(14.0, high_missing * 3.0 + med_missing * 0.75)
    penalty += min(6.0, high_questions * 1.0)
    penalty += min(12.0, n_contra * 5.0)
    risk_pts = round(max(0.0, 20.0 - penalty), 1)

    # 4. Actionability & Constraints (10 pts): concrete timeline, UI, length/detail substance
    action_pts = 0.0
    word_count = len(raw_request.split())
    if _EXACT_DATE_RE.search(raw_request):
        action_pts += 4.0
    elif _VAGUE_TIMELINE_RE.search(raw_request):
        action_pts += 1.0

    if _SPECIFIC_UI_RE.search(raw_request):
        action_pts += 3.0
    elif _VAGUE_UI_RE.search(raw_request):
        action_pts += 0.5
    elif word_count >= 25:
        action_pts += 1.5

    if word_count >= 60:
        action_pts += 3.0
    elif word_count >= 30:
        action_pts += 2.0
    elif word_count >= 12:
        action_pts += 1.0
    action_pts = round(min(10.0, action_pts), 1)

    total_score = int(round(max(0.0, min(100.0, evidence_pts + rubric_pts + risk_pts + action_pts))))

    # Cap ultra-tiny inputs honestly
    if word_count < 6 and n_conf <= 1:
        total_score = min(total_score, 22)
    if n_contra >= 2:
        total_score = min(total_score, 44)

    if total_score >= 75:
        category = "Kickoff Ready"
    elif total_score >= 50:
        category = "Needs Clarification"
    elif total_score >= 25:
        category = "High Ambiguity"
    else:
        category = "Insufficient Input"

    factors = [
        ScoreBreakdownFactor(
            factor="Evidence Coverage",
            earned=evidence_pts,
            max_points=30.0,
            detail=f"{n_conf} verified requirement(s) vs {n_assump} assumption/unclear item(s).",
        ),
        ScoreBreakdownFactor(
            factor="Domain Rubric Completeness",
            earned=rubric_pts,
            max_points=40.0,
            detail=f"{covered_count}/{len(applicable_slots)} applicable slot(s) covered ({unclear_count} unclear).",
        ),
        ScoreBreakdownFactor(
            factor="Risk & Blocker Clarity",
            earned=risk_pts,
            max_points=20.0,
            detail=f"{high_missing} high-risk gap(s), {high_questions} open high-priority question(s), {n_contra} contradiction(s).",
        ),
        ScoreBreakdownFactor(
            factor="Actionability & Constraints",
            earned=action_pts,
            max_points=10.0,
            detail=f"Input detail: {word_count} words; checks date specificity & design clarity.",
        ),
    ]

    reasons: List[str] = []
    if n_conf == 0:
        reasons.append("Zero verbatim-verified requirements were extracted from the client message.")
    else:
        reasons.append(f"{n_conf} requirement(s) passed deterministic quote verification against the raw request.")
    if high_missing > 0:
        reasons.append(f"{high_missing} high-risk domain decision(s) remain undefined.")
    if n_contra > 0:
        reasons.append(f"{n_contra} conflicting requirement statement(s) need resolution before sprint kickoff.")
    if _VAGUE_TIMELINE_RE.search(raw_request) and not _EXACT_DATE_RE.search(raw_request):
        reasons.append("Timeline uses vague wording (e.g., 'next month' / 'ASAP') instead of an exact milestone date.")
    if _VAGUE_UI_RE.search(raw_request) and not _SPECIFIC_UI_RE.search(raw_request):
        reasons.append("Design wording is subjective (e.g., 'clean UI') without wireframes or brand guidelines.")

    actions: List[str] = []
    if high_questions > 0:
        actions.append(f"Send the {high_questions} HIGH-priority clarification question(s) to the client first.")
    if n_contra > 0:
        actions.append("Resolve flagged contradictions before estimating cost or timeline.")
    if n_assump > 0:
        actions.append("Confirm or strike unverified assumptions before converting the brief to a signed scope.")
    if total_score >= 75:
        actions.append("Brief has strong grounding — lock remaining medium/low items and proceed to kickoff.")
    elif not actions:
        actions.append("Request a short discovery reply covering missing core rubric decisions.")

    return ReadinessScore(
        score=total_score,
        category=category,
        formula_version="v1.0.0",
        factors=factors,
        reasons=reasons,
        recommended_actions=actions,
    )
