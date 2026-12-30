import {
  AnalysisTemplate,
  HealthResponse,
  PipelineStageTrace,
  ProjectBriefResponse,
  ReadinessScore,
  ReverifyResponse,
  SampleRequestItem,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function fetchSamples(): Promise<SampleRequestItem[]> {
  const res = await fetch(`${API_BASE}/api/samples`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Could not load samples (${res.status})`);
  return res.json();
}

export async function analyzeBriefStream(
  payload: {
    raw_request: string;
    project_name?: string;
    category?: string;
    analysis_template: AnalysisTemplate;
  },
  onStage: (stage: PipelineStageTrace) => void
): Promise<ProjectBriefResponse> {
  const res = await fetch(`${API_BASE}/api/analyze/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    let detail = `Backend error (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }

  if (!res.body) {
    throw new Error("Streaming response body was empty.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: ProjectBriefResponse | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const block of parts) {
      const lines = block.split("\n");
      let eventType = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) eventType = line.slice(6).trim();
        if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr);
      if (eventType === "stage") {
        onStage(parsed as PipelineStageTrace);
      } else if (eventType === "result") {
        finalResult = parsed as ProjectBriefResponse;
      } else if (eventType === "error") {
        throw new Error(parsed.detail || "Compilation failed.");
      }
    }
  }

  if (!finalResult) {
    throw new Error("Analysis stream closed before returning a compiled brief.");
  }
  return finalResult;
}

export async function reverifyRequirement(payload: {
  original_request: string;
  original_title: string;
  original_description: string;
  edited_title: string;
  edited_description: string;
  source_quote: string | null;
  current_classification: string;
}): Promise<ReverifyResponse> {
  const res = await fetch(`${API_BASE}/api/reverify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Re-verification failed (${res.status})`);
  return res.json();
}

export async function recalculateScore(brief: ProjectBriefResponse): Promise<ReadinessScore> {
  const res = await fetch(`${API_BASE}/api/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      original_request: brief.original_request,
      confirmed_requirements: brief.confirmed_requirements,
      assumptions_and_unclear: brief.assumptions_and_unclear,
      missing_decisions: brief.missing_decisions,
      client_questions: brief.client_questions,
      contradictions: brief.contradictions,
      rubric_audit: brief.rubric_audit,
    }),
  });
  if (!res.ok) throw new Error(`Score recalculation failed (${res.status})`);
  return res.json();
}

export async function saveBriefRemote(brief: ProjectBriefResponse): Promise<string> {
  const res = await fetch(`${API_BASE}/api/briefs/${brief.brief_id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ brief }),
  });
  if (!res.ok) return "local_session_only";
  const body = await res.json();
  return body.persistence_status || "local_session_only";
}
