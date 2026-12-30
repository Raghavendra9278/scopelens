import { ProjectBriefResponse } from "./types";

export function formatSectionConfirmed(brief: ProjectBriefResponse): string {
  const lines = ["## 1. Confirmed Requirements (Evidence-Locked)"];
  if (brief.confirmed_requirements.length === 0) {
    lines.push("- None verified verbatim in the original request.");
  } else {
    brief.confirmed_requirements.forEach((r, i) => {
      lines.push(
        `${i + 1}. **${r.title}** [${r.risk_level} risk | ${r.verification_status}]`,
        `   - ${r.description}`,
        `   - Evidence: "${r.source_quote ?? "None"}"`
      );
    });
  }
  return lines.join("\n");
}

export function formatSectionAssumptions(brief: ProjectBriefResponse): string {
  const lines = ["## 2. Assumptions & Unclear Wording"];
  if (brief.assumptions_and_unclear.length === 0) {
    lines.push("- No unverified assumptions flagged.");
  } else {
    brief.assumptions_and_unclear.forEach((r, i) => {
      const q = r.source_quote ? ` | Ref: "${r.source_quote}"` : " | No quote in original request";
      lines.push(
        `${i + 1}. **${r.title}** [${r.risk_level} risk | ${r.verification_status}${q}]`,
        `   - ${r.description}`
      );
    });
  }
  return lines.join("\n");
}

export function formatSectionMissing(brief: ProjectBriefResponse): string {
  const lines = ["## 3. Missing Decisions & Domain Gaps"];
  if (brief.missing_decisions.length === 0) {
    lines.push("- All applicable rubric slots covered.");
  } else {
    brief.missing_decisions.forEach((m, i) => {
      lines.push(
        `${i + 1}. **${m.title}** [${m.risk_level} risk]`,
        `   - ${m.description}`,
        `   - Why it matters: ${m.why_it_matters}`
      );
    });
  }
  return lines.join("\n");
}

export function formatSectionQuestions(brief: ProjectBriefResponse): string {
  const lines = ["## 4. Client Clarification Questions (Risk-Ranked)"];
  brief.client_questions.forEach((q, i) => {
    lines.push(
      `${i + 1}. **[${q.priority}]** ${q.question}`,
      `   - Related gap: ${q.related_missing_title}`,
      `   - Impact if unanswered: ${q.impact_if_unanswered}`
    );
  });
  return lines.join("\n");
}

export function formatSectionDeliverables(brief: ProjectBriefResponse): string {
  const lines = ["## 5. Deliverables Checklist"];
  brief.deliverables.forEach((d) => {
    const tag = d.source_type === "EXPLICITLY_REQUESTED" ? "Requested" : "Suggested";
    const ev = d.linked_evidence_quote ? ` ("${d.linked_evidence_quote}")` : "";
    lines.push(`- [${d.completed ? "x" : " "}] **${d.title}** — *${tag}*${ev}: ${d.description}`);
  });
  return lines.join("\n");
}

export function formatFullBriefMarkdown(brief: ProjectBriefResponse): string {
  const modeLabel = brief.is_demo_mode
    ? "DEMO ANALYSIS (offline rule-based engine)"
    : "Live Analysis";

  const contraBlock =
    brief.contradictions.length > 0
      ? [
          "",
          "## Detected Contradictions",
          ...brief.contradictions.map(
            (c, i) => `${i + 1}. **${c.title}**: "${c.quote_a}" vs "${c.quote_b}" — ${c.resolution_hint}`
          ),
        ].join("\n")
      : "";

  return [
    `# Project Brief: ${brief.project_name}`,
    `Compiled by ScopeLens (Stop guessing scope. Compile it.)`,
    `Category: ${brief.category_label} | Mode: ${modeLabel}`,
    `Readiness Score: ${brief.readiness.score}/100 (${brief.readiness.category})`,
    "",
    "## Executive Summary",
    brief.summary,
    contraBlock,
    "",
    formatSectionConfirmed(brief),
    "",
    formatSectionAssumptions(brief),
    "",
    formatSectionMissing(brief),
    "",
    formatSectionQuestions(brief),
    "",
    formatSectionDeliverables(brief),
    "",
    "## Original Client Request (Verbatim)",
    `> ${brief.original_request}`,
  ]
    .filter((l) => l !== undefined)
    .join("\n");
}
