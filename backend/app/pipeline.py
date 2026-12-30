from __future__ import annotations

import time
import uuid
from typing import Callable, Dict, List, Optional

from app.config import Settings
from app.gemini_client import AIServiceError, MissingAPIKeyError, extract_with_gemini
from app.heuristic_analyzer import analyze_with_heuristics
from app.rubrics import DOMAIN_RUBRICS, audit_against_rubric, resolve_category
from app.schemas import (
    AnalyzeRequest,
    ClientQuestionItem,
    DeliverableItem,
    DOMAIN_LABELS,
    DomainCategory,
    MissingDecisionItem,
    PipelineStageTrace,
    Priority,
    ProjectBriefResponse,
    RawLLMExtraction,
    RiskLevel,
    VerificationStatus,
)
from app.scoring import calculate_readiness_score
from app.verifier import detect_contradictions, normalize_text, verify_quote_span, verify_requirements


StageCallback = Callable[[PipelineStageTrace], None]

_PRIORITY_ORDER = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
_RISK_ORDER = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2}


def _rank_priority_from_risk(risk: RiskLevel) -> Priority:
    if risk == RiskLevel.HIGH:
        return Priority.HIGH
    if risk == RiskLevel.MEDIUM:
        return Priority.MEDIUM
    return Priority.LOW


def compile_project_brief(
    req: AnalyzeRequest,
    settings: Settings,
    on_stage: Optional[StageCallback] = None,
    forced_extraction: Optional[RawLLMExtraction] = None,
) -> ProjectBriefResponse:
    """Executes the real 6-stage ScopeLens compiler pipeline:
    1. INGEST -> 2. EXTRACT -> 3. VERIFY -> 4. AUDIT -> 5. CLARIFY -> 6. COMPILE
    """
    trace: List[PipelineStageTrace] = []
    raw_request = req.raw_request  # Preserved verbatim — never rewritten or stripped internally!

    def _emit(stage: int, name: str, status: str, t0: float, summary: str) -> None:
        item = PipelineStageTrace(
            stage=stage,
            name=name,
            status=status,  # type: ignore[arg-type]
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            summary=summary,
        )
        trace.append(item)
        if on_stage:
            on_stage(item)

    # STAGE 1: INGEST
    t0 = time.perf_counter()
    resolved_hint_category = resolve_category(req.category, raw_request)
    word_count = len(raw_request.split())
    _emit(
        1,
        "Reading original request",
        "completed",
        t0,
        f"Ingested {len(raw_request)} chars ({word_count} words); initial domain hint: {DOMAIN_LABELS[resolved_hint_category]}.",
    )

    # STAGE 2: EXTRACT
    t0 = time.perf_counter()
    analysis_mode = "gemini_live"
    is_demo_mode = False
    demo_notice: Optional[str] = None
    model_used: Optional[str] = settings.gemini_model if settings.gemini_configured else None
    allow_fallback = (
        settings.allow_demo_fallback if req.allow_demo_fallback is None else req.allow_demo_fallback
    )

    if forced_extraction is not None:
        extraction = forced_extraction
        analysis_mode = "gemini_live"
        model_used = "injected_test_fixture"
        _emit(2, "Extracting explicit requirements", "completed", t0, f"Loaded {len(extraction.requirements)} candidate claims.")
    elif settings.gemini_configured:
        try:
            extraction = extract_with_gemini(
                raw_request=raw_request,
                settings=settings,
                category_hint=req.category or "auto",
                template=req.analysis_template.value,
            )
            _emit(
                2,
                "Extracting explicit requirements",
                "completed",
                t0,
                f"Analysis engine extracted {len(extraction.requirements)} candidate claims.",
            )
        except AIServiceError as exc:
            if not allow_fallback:
                raise
            is_demo_mode = True
            analysis_mode = "demo_heuristic"
            model_used = None
            demo_notice = f"DEMO ANALYSIS — Live analysis service is temporarily unavailable ({exc}). Results below were compiled by the local deterministic rule-based engine."
            extraction = analyze_with_heuristics(raw_request, req.category)
            _emit(2, "Extracting explicit requirements", "fallback", t0, "Fell back to clearly-labeled deterministic heuristic engine.")
    else:
        if not allow_fallback:
            raise MissingAPIKeyError("GEMINI_API_KEY is not configured and demo fallback is disabled.")
        is_demo_mode = True
        analysis_mode = "demo_heuristic"
        model_used = None
        demo_notice = (
            "DEMO ANALYSIS — Live analysis service is not configured on this server. "
            "Results below use the deterministic rule-based extractor, evidence verifier, and domain rubric engine."
        )
        extraction = analyze_with_heuristics(raw_request, req.category)
        _emit(
            2,
            "Extracting explicit requirements",
            "fallback",
            t0,
            f"Demo heuristic engine extracted {len(extraction.requirements)} candidate claims.",
        )

    detected_category: DomainCategory = (
        resolve_category(req.category, raw_request)
        if req.category and req.category.lower() not in {"auto", ""}
        else extraction.detected_category
    )

    # STAGE 3: VERIFY (Deterministic Safety Gate)
    t0 = time.perf_counter()
    confirmed, assumptions, v_stats = verify_requirements(extraction.requirements, raw_request)
    contradictions = detect_contradictions(raw_request)
    _emit(
        3,
        "Checking source evidence",
        "completed",
        t0,
        (
            f"Verified {v_stats.verified_confirmed} exact quote(s); downgraded "
            f"{v_stats.downgraded_claims} unverified claim(s); detected {len(contradictions)} contradiction(s)."
        ),
    )

    # STAGE 4: AUDIT (5 Domain Rubrics)
    t0 = time.perf_counter()
    confirmed_keys = [r.rubric_key for r in confirmed if r.rubric_key]
    unclear_keys = [r.rubric_key for r in assumptions if r.rubric_key]
    quotes_map: Dict[str, str] = {}
    for r in confirmed:
        if r.rubric_key and r.source_quote and r.rubric_key not in quotes_map:
            quotes_map[r.rubric_key] = r.source_quote

    rubric_audit = audit_against_rubric(
        category=detected_category,
        raw_text=raw_request,
        confirmed_keys=confirmed_keys,
        unclear_keys=unclear_keys,
        confirmed_quotes_map=quotes_map,
    )

    missing_decisions: List[MissingDecisionItem] = []
    seen_missing_keys = set()
    seen_missing_titles = set()

    # Include LLM-detected missing decisions first
    for idx, m in enumerate(extraction.missing_decisions, start=1):
        norm_t = normalize_text(m.title)
        if norm_t in seen_missing_titles:
            continue
        seen_missing_titles.add(norm_t)
        if m.rubric_key:
            seen_missing_keys.add(m.rubric_key)
        missing_decisions.append(
            MissingDecisionItem(
                id=f"miss-llm-{idx:02d}",
                rubric_key=m.rubric_key,
                title=m.title.strip(),
                description=m.description.strip(),
                why_it_matters=m.why_it_matters.strip(),
                risk_level=m.risk_level,
                is_applicable=m.is_applicable,
                source="llm_detected",
            )
        )

    # Merge uncovered/unclear rubric slots deterministically
    slot_lookup = {s.key: s for s in DOMAIN_RUBRICS[detected_category]}
    for check in rubric_audit:
        if check.applicable and check.status in {"missing", "unclear"} and check.key not in seen_missing_keys:
            slot = slot_lookup[check.key]
            # Strict agency template upgrades conditional risks by one notch
            risk = slot.default_risk
            if req.analysis_template.value == "strict_agency" and risk == RiskLevel.MEDIUM:
                risk = RiskLevel.HIGH
            elif req.analysis_template.value == "startup_mvp" and slot.importance == "conditional" and risk == RiskLevel.HIGH:
                risk = RiskLevel.MEDIUM

            missing_decisions.append(
                MissingDecisionItem(
                    id=f"miss-rub-{check.key}",
                    rubric_key=check.key,
                    title=slot.label,
                    description=(
                        f"{slot.label} was referenced vaguely ('{check.matched_evidence}') without finalized rules."
                        if check.status == "unclear" and check.matched_evidence
                        else f"No verified specification found for {slot.label.lower()}."
                    ),
                    why_it_matters=slot.why_it_matters,
                    risk_level=risk,
                    is_applicable=True,
                    source="rubric_audit",
                )
            )
            seen_missing_keys.add(check.key)

    missing_decisions.sort(key=lambda m: (_RISK_ORDER[m.risk_level], m.title))
    _emit(
        4,
        "Identifying missing information",
        "completed",
        t0,
        f"Audited {len(rubric_audit)} rubric slot(s) for {DOMAIN_LABELS[detected_category]}; flagged {len(missing_decisions)} open decision(s).",
    )

    # STAGE 5: CLARIFY (Risk-Ranked Client Questions + Deliverables)
    t0 = time.perf_counter()
    questions: List[ClientQuestionItem] = []
    seen_q_topics = set()
    missing_by_key = {m.rubric_key: m for m in missing_decisions if m.rubric_key}
    missing_by_title = {normalize_text(m.title): m for m in missing_decisions}

    for idx, q in enumerate(extraction.client_questions, start=1):
        norm_rel = normalize_text(q.related_missing_title)
        linked = missing_by_title.get(norm_rel)
        if linked and linked.rubric_key:
            seen_q_topics.add(linked.rubric_key)
        seen_q_topics.add(normalize_text(q.question[:40]))
        questions.append(
            ClientQuestionItem(
                id=f"q-{idx:02d}-{uuid.uuid4().hex[:4]}",
                question=q.question.strip(),
                reason=q.reason.strip(),
                related_missing_id=linked.id if linked else None,
                related_missing_title=q.related_missing_title.strip(),
                priority=q.priority,
                impact_if_unanswered=q.impact_if_unanswered.strip(),
            )
        )

    # Ensure every HIGH/MEDIUM missing rubric slot has a concrete clarification question
    for m in missing_decisions:
        if not m.is_applicable or not m.rubric_key or m.rubric_key in seen_q_topics:
            continue
        slot = slot_lookup.get(m.rubric_key)
        if not slot:
            continue
        questions.append(
            ClientQuestionItem(
                id=f"q-rub-{m.rubric_key}",
                question=slot.question_template,
                reason=slot.why_it_matters,
                related_missing_id=m.id,
                related_missing_title=m.title,
                priority=_rank_priority_from_risk(m.risk_level),
                impact_if_unanswered=slot.impact_if_unanswered,
            )
        )
        seen_q_topics.add(m.rubric_key)

    # Add contradiction-specific HIGH priority questions
    for contra in contradictions:
        questions.append(
            ClientQuestionItem(
                id=f"q-{contra.id}",
                question=f"You mentioned '{contra.quote_a}' as well as '{contra.quote_b}' — which rule takes priority for v1?",
                reason=contra.description,
                related_missing_id=contra.id,
                related_missing_title=contra.title,
                priority=Priority.HIGH,
                impact_if_unanswered=contra.resolution_hint,
            )
        )

    questions.sort(key=lambda q: (_PRIORITY_ORDER[q.priority], q.related_missing_title))

    # Build verified deliverables checklist (explicit vs suggested)
    deliverables: List[DeliverableItem] = []
    seen_deliv = set()
    for idx, d in enumerate(extraction.deliverables, start=1):
        norm_dt = normalize_text(d.title)
        if norm_dt in seen_deliv:
            continue
        seen_deliv.add(norm_dt)
        if d.source_type == "EXPLICITLY_REQUESTED":
            match = verify_quote_span(d.linked_evidence_quote, raw_request)
            if match.matched:
                deliverables.append(
                    DeliverableItem(
                        id=f"del-{idx:02d}",
                        title=d.title.strip(),
                        description=d.description.strip(),
                        source_type="EXPLICITLY_REQUESTED",
                        linked_evidence_quote=match.matched_text,
                        verification_status=match.status,
                    )
                )
            else:
                # Downgrade unverified deliverable to SUGGESTED so it never masquerades as requested
                deliverables.append(
                    DeliverableItem(
                        id=f"del-{idx:02d}",
                        title=d.title.strip(),
                        description=d.description.strip(),
                        source_type="SUGGESTED",
                        linked_evidence_quote=None,
                        verification_status=VerificationStatus.AI_INFERRED,
                    )
                )
        else:
            deliverables.append(
                DeliverableItem(
                    id=f"del-{idx:02d}",
                    title=d.title.strip(),
                    description=d.description.strip(),
                    source_type="SUGGESTED",
                    linked_evidence_quote=None,
                    verification_status=VerificationStatus.AI_INFERRED,
                )
            )

    _emit(
        5,
        "Ranking clarification questions",
        "completed",
        t0,
        f"Ranked {len(questions)} clarification question(s) and {len(deliverables)} deliverable(s).",
    )

    # STAGE 6: COMPILE
    t0 = time.perf_counter()
    readiness = calculate_readiness_score(
        raw_request=raw_request,
        confirmed=confirmed,
        assumptions=assumptions,
        missing_decisions=missing_decisions,
        questions=questions,
        rubric_audit=rubric_audit,
        contradictions=contradictions,
    )
    project_name = (req.project_name or "").strip() or extraction.suggested_project_name
    _emit(
        6,
        "Compiling the project brief",
        "completed",
        t0,
        f"Compiled brief with Readiness Score {readiness.score}/100 ({readiness.category}).",
    )

    return ProjectBriefResponse(
        brief_id=f"sl-{uuid.uuid4().hex[:10]}",
        project_name=project_name,
        detected_category=detected_category,
        category_label=DOMAIN_LABELS[detected_category],
        analysis_template=req.analysis_template,
        analysis_mode=analysis_mode,  # type: ignore[arg-type]
        is_demo_mode=is_demo_mode,
        demo_notice=demo_notice,
        model_used=model_used,
        summary=extraction.summary,
        original_request=raw_request,
        confirmed_requirements=confirmed,
        assumptions_and_unclear=assumptions,
        missing_decisions=missing_decisions,
        contradictions=contradictions,
        deliverables=deliverables,
        client_questions=questions,
        rubric_audit=rubric_audit,
        readiness=readiness,
        verification_stats=v_stats,
        pipeline_trace=trace,
        persistence_status="local_session_only",
    )
