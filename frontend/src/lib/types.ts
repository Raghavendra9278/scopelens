export type DomainCategory =
  | "web_software"
  | "ecommerce_payments"
  | "booking_appointments"
  | "business_service"
  | "mobile_apps";

export type Classification = "CONFIRMED" | "ASSUMPTION_UNCLEAR" | "MISSING_DECISION";
export type RiskLevel = "HIGH" | "MEDIUM" | "LOW";
export type Priority = "HIGH" | "MEDIUM" | "LOW";
export type AnalysisTemplate = "standard" | "strict_agency" | "startup_mvp";

export type VerificationStatus =
  | "VERIFIED_EXACT"
  | "VERIFIED_NORMALIZED"
  | "REJECTED_NO_QUOTE"
  | "REJECTED_QUOTE_NOT_FOUND"
  | "REJECTED_TRIVIAL_QUOTE"
  | "AI_INFERRED"
  | "RUBRIC_GAP"
  | "NEEDS_REVERIFICATION";

export interface RequirementItem {
  id: string;
  title: string;
  description: string;
  classification: Classification;
  original_classification: Classification;
  source_quote: string | null;
  quote_start: number | null;
  quote_end: number | null;
  verification_status: VerificationStatus;
  verification_note: string;
  risk_level: RiskLevel;
  explanation: string;
  confidence: number | null;
  rubric_key: string | null;
  is_edited: boolean;
  original_title?: string | null;
  original_description?: string | null;
}

export interface ContradictionItem {
  id: string;
  title: string;
  description: string;
  quote_a: string | null;
  quote_b: string | null;
  risk_level: RiskLevel;
  resolution_hint: string;
}

export interface MissingDecisionItem {
  id: string;
  rubric_key: string | null;
  title: string;
  description: string;
  why_it_matters: string;
  risk_level: RiskLevel;
  is_applicable: boolean;
  source: "rubric_audit" | "llm_detected" | "both";
  is_edited: boolean;
}

export interface ClientQuestionItem {
  id: string;
  question: string;
  reason: string;
  related_missing_id: string | null;
  related_missing_title: string;
  priority: Priority;
  impact_if_unanswered: string;
  is_edited: boolean;
  answer_text?: string | null;
}

export interface DeliverableItem {
  id: string;
  title: string;
  description: string;
  source_type: "EXPLICITLY_REQUESTED" | "SUGGESTED";
  linked_evidence_quote: string | null;
  verification_status: VerificationStatus;
  completed: boolean;
  is_custom: boolean;
}

export interface RubricCheckResult {
  key: string;
  label: string;
  category: DomainCategory;
  importance: "core" | "conditional" | "optional";
  applicable: boolean;
  status: "covered" | "unclear" | "missing" | "not_applicable";
  matched_evidence: string | null;
  reason: string;
}

export interface ScoreBreakdownFactor {
  factor: string;
  earned: number;
  max_points: number;
  detail: string;
}

export interface ReadinessScore {
  score: number;
  category: "Kickoff Ready" | "Needs Clarification" | "High Ambiguity" | "Insufficient Input";
  formula_version: string;
  factors: ScoreBreakdownFactor[];
  reasons: string[];
  recommended_actions: string[];
}

export interface VerificationStats {
  total_extracted_claims: number;
  verified_confirmed: number;
  assumptions_and_unclear: number;
  downgraded_claims: number;
  rejected_no_quote: number;
  rejected_quote_not_found: number;
  rejected_trivial_quote: number;
  unverified_confirmed_count: number;
  evidence_integrity_pct: number;
}

export interface PipelineStageTrace {
  stage: number;
  name: string;
  status: "completed" | "fallback" | "error";
  duration_ms: number;
  summary: string;
}

export interface ProjectBriefResponse {
  brief_id: string;
  project_name: string;
  detected_category: DomainCategory;
  category_label: string;
  analysis_template: AnalysisTemplate;
  analysis_mode: "gemini_live" | "demo_heuristic";
  is_demo_mode: boolean;
  demo_notice: string | null;
  model_used: string | null;
  summary: string;
  original_request: string;
  confirmed_requirements: RequirementItem[];
  assumptions_and_unclear: RequirementItem[];
  missing_decisions: MissingDecisionItem[];
  contradictions: ContradictionItem[];
  deliverables: DeliverableItem[];
  client_questions: ClientQuestionItem[];
  rubric_audit: RubricCheckResult[];
  readiness: ReadinessScore;
  verification_stats: VerificationStats;
  pipeline_trace: PipelineStageTrace[];
  persistence_status: "saved_supabase" | "local_session_only";
  created_at: string;
  updated_at: string;
}

export interface SampleRequestItem {
  id: string;
  label: string;
  category: DomainCategory;
  category_label: string;
  project_name: string;
  ambiguity_hint: string;
  raw_request: string;
}

export interface ReverifyResponse {
  classification: Classification;
  verification_status: VerificationStatus;
  requires_reverification: boolean;
  reason: string;
  quote_start: number | null;
  quote_end: number | null;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  gemini_configured: boolean;
  gemini_model: string | null;
  supabase_configured: boolean;
  demo_fallback_allowed: boolean;
}
