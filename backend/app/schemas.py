from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class DomainCategory(str, Enum):
    WEB_SOFTWARE = "web_software"
    ECOMMERCE_PAYMENTS = "ecommerce_payments"
    BOOKING_APPOINTMENTS = "booking_appointments"
    BUSINESS_SERVICE = "business_service"
    MOBILE_APPS = "mobile_apps"


DOMAIN_LABELS: Dict[DomainCategory, str] = {
    DomainCategory.WEB_SOFTWARE: "Web & Software Applications",
    DomainCategory.ECOMMERCE_PAYMENTS: "E-Commerce & Payments",
    DomainCategory.BOOKING_APPOINTMENTS: "Booking & Appointment Systems",
    DomainCategory.BUSINESS_SERVICE: "Business & Service Platforms",
    DomainCategory.MOBILE_APPS: "Mobile Applications",
}


class Classification(str, Enum):
    CONFIRMED = "CONFIRMED"
    ASSUMPTION_UNCLEAR = "ASSUMPTION_UNCLEAR"
    MISSING_DECISION = "MISSING_DECISION"


class RiskLevel(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class Priority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class VerificationStatus(str, Enum):
    VERIFIED_EXACT = "VERIFIED_EXACT"
    VERIFIED_NORMALIZED = "VERIFIED_NORMALIZED"
    REJECTED_NO_QUOTE = "REJECTED_NO_QUOTE"
    REJECTED_QUOTE_NOT_FOUND = "REJECTED_QUOTE_NOT_FOUND"
    REJECTED_TRIVIAL_QUOTE = "REJECTED_TRIVIAL_QUOTE"
    AI_INFERRED = "AI_INFERRED"
    RUBRIC_GAP = "RUBRIC_GAP"
    NEEDS_REVERIFICATION = "NEEDS_REVERIFICATION"


class AnalysisTemplate(str, Enum):
    STANDARD = "standard"
    STRICT_AGENCY = "strict_agency"
    STARTUP_MVP = "startup_mvp"


class RawClaimCandidate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=4, max_length=800)
    classification: Classification
    source_quote: Optional[str] = Field(default=None, max_length=600)
    risk_level: RiskLevel = RiskLevel.MEDIUM
    explanation: str = Field(default="", max_length=600)
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    rubric_key: Optional[str] = Field(default=None, max_length=80)


class RawMissingCandidate(BaseModel):
    rubric_key: Optional[str] = Field(default=None, max_length=80)
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=4, max_length=600)
    why_it_matters: str = Field(..., min_length=4, max_length=600)
    risk_level: RiskLevel = RiskLevel.MEDIUM
    is_applicable: bool = True


class RawQuestionCandidate(BaseModel):
    question: str = Field(..., min_length=5, max_length=400)
    reason: str = Field(..., min_length=4, max_length=500)
    related_missing_title: str = Field(..., min_length=2, max_length=160)
    priority: Priority = Priority.MEDIUM
    impact_if_unanswered: str = Field(..., min_length=4, max_length=500)


class RawDeliverableCandidate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=4, max_length=600)
    source_type: Literal["EXPLICITLY_REQUESTED", "SUGGESTED"] = "SUGGESTED"
    linked_evidence_quote: Optional[str] = Field(default=None, max_length=400)


class RawLLMExtraction(BaseModel):
    detected_category: DomainCategory
    suggested_project_name: str = Field(default="Untitled Scope Brief", max_length=120)
    summary: str = Field(..., min_length=10, max_length=1200)
    requirements: List[RawClaimCandidate] = Field(default_factory=list)
    missing_decisions: List[RawMissingCandidate] = Field(default_factory=list)
    client_questions: List[RawQuestionCandidate] = Field(default_factory=list)
    deliverables: List[RawDeliverableCandidate] = Field(default_factory=list)


class RequirementItem(BaseModel):
    id: str
    title: str
    description: str
    classification: Classification
    original_classification: Classification
    source_quote: Optional[str] = None
    quote_start: Optional[int] = None
    quote_end: Optional[int] = None
    verification_status: VerificationStatus
    verification_note: str = ""
    risk_level: RiskLevel = RiskLevel.MEDIUM
    explanation: str = ""
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    rubric_key: Optional[str] = None
    is_edited: bool = False
    original_title: Optional[str] = None
    original_description: Optional[str] = None


class ContradictionItem(BaseModel):
    id: str
    title: str
    description: str
    quote_a: Optional[str] = None
    quote_b: Optional[str] = None
    risk_level: RiskLevel = RiskLevel.HIGH
    resolution_hint: str


class MissingDecisionItem(BaseModel):
    id: str
    rubric_key: Optional[str] = None
    title: str
    description: str
    why_it_matters: str
    risk_level: RiskLevel
    is_applicable: bool = True
    source: Literal["rubric_audit", "llm_detected", "both"] = "rubric_audit"
    is_edited: bool = False


class ClientQuestionItem(BaseModel):
    id: str
    question: str
    reason: str
    related_missing_id: Optional[str] = None
    related_missing_title: str
    priority: Priority
    impact_if_unanswered: str
    is_edited: bool = False
    answer_text: Optional[str] = None


class DeliverableItem(BaseModel):
    id: str
    title: str
    description: str
    source_type: Literal["EXPLICITLY_REQUESTED", "SUGGESTED"]
    linked_evidence_quote: Optional[str] = None
    verification_status: VerificationStatus
    completed: bool = False
    is_custom: bool = False


class RubricCheckResult(BaseModel):
    key: str
    label: str
    category: DomainCategory
    importance: Literal["core", "conditional", "optional"]
    applicable: bool
    status: Literal["covered", "unclear", "missing", "not_applicable"]
    matched_evidence: Optional[str] = None
    reason: str


class ScoreBreakdownFactor(BaseModel):
    factor: str
    earned: float
    max_points: float
    detail: str


class ReadinessScore(BaseModel):
    score: int = Field(..., ge=0, le=100)
    category: Literal["Kickoff Ready", "Needs Clarification", "High Ambiguity", "Insufficient Input"]
    formula_version: str = "v1.0.0"
    factors: List[ScoreBreakdownFactor]
    reasons: List[str]
    recommended_actions: List[str]


class VerificationStats(BaseModel):
    total_extracted_claims: int
    verified_confirmed: int
    assumptions_and_unclear: int
    downgraded_claims: int
    rejected_no_quote: int
    rejected_quote_not_found: int
    rejected_trivial_quote: int
    unverified_confirmed_count: int = 0
    evidence_integrity_pct: float = 100.0


class PipelineStageTrace(BaseModel):
    stage: int
    name: str
    status: Literal["completed", "fallback", "error"]
    duration_ms: float
    summary: str


class AnalyzeRequest(BaseModel):
    raw_request: str = Field(..., max_length=15000)
    project_name: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default="auto")
    analysis_template: AnalysisTemplate = AnalysisTemplate.STANDARD
    allow_demo_fallback: Optional[bool] = Field(default=None)

    @field_validator("raw_request")
    @classmethod
    def check_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Project request cannot be empty.")
        return v


class ReverifyRequest(BaseModel):
    original_request: str = Field(..., min_length=1, max_length=15000)
    original_title: str
    original_description: str
    edited_title: str
    edited_description: str
    source_quote: Optional[str] = None
    current_classification: Classification = Classification.CONFIRMED


class ReverifyResponse(BaseModel):
    classification: Classification
    verification_status: VerificationStatus
    requires_reverification: bool
    reason: str
    quote_start: Optional[int] = None
    quote_end: Optional[int] = None


class RecalculateScoreRequest(BaseModel):
    original_request: str
    confirmed_requirements: List[RequirementItem]
    assumptions_and_unclear: List[RequirementItem]
    missing_decisions: List[MissingDecisionItem]
    client_questions: List[ClientQuestionItem]
    contradictions: List[ContradictionItem] = Field(default_factory=list)
    rubric_audit: List[RubricCheckResult]


class SampleRequestItem(BaseModel):
    id: str
    label: str
    category: DomainCategory
    category_label: str
    project_name: str
    ambiguity_hint: str
    raw_request: str


class ProjectBriefResponse(BaseModel):
    brief_id: str
    project_name: str
    detected_category: DomainCategory
    category_label: str
    analysis_template: AnalysisTemplate
    analysis_mode: Literal["gemini_live", "demo_heuristic"]
    is_demo_mode: bool
    demo_notice: Optional[str] = None
    model_used: Optional[str] = None
    summary: str
    original_request: str
    confirmed_requirements: List[RequirementItem]
    assumptions_and_unclear: List[RequirementItem]
    missing_decisions: List[MissingDecisionItem]
    contradictions: List[ContradictionItem]
    deliverables: List[DeliverableItem]
    client_questions: List[ClientQuestionItem]
    rubric_audit: List[RubricCheckResult]
    readiness: ReadinessScore
    verification_stats: VerificationStats
    pipeline_trace: List[PipelineStageTrace]
    persistence_status: Literal["saved_supabase", "local_session_only"] = "local_session_only"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SaveBriefRequest(BaseModel):
    brief: ProjectBriefResponse
