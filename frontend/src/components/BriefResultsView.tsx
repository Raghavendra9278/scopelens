"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Edit3,
  HelpCircle,
  Lock,
  RotateCcw,
  Save,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  ClientQuestionItem,
  DeliverableItem,
  MissingDecisionItem,
  ProjectBriefResponse,
  RequirementItem,
} from "@/lib/types";
import {
  formatFullBriefMarkdown,
  formatSectionAssumptions,
  formatSectionConfirmed,
  formatSectionDeliverables,
  formatSectionMissing,
  formatSectionQuestions,
} from "@/lib/formatBrief";
import { recalculateScore, reverifyRequirement, saveBriefRemote } from "@/lib/api";
import ReadinessCard from "./ReadinessCard";
import OriginalRequestPanel from "./OriginalRequestPanel";
import DeliverablesChecklist from "./DeliverablesChecklist";

interface Props {
  brief: ProjectBriefResponse;
  originalSnapshot: ProjectBriefResponse;
  onUpdate: (next: ProjectBriefResponse) => void;
  onResetAll: () => void;
  onNewRequest: () => void;
}

export default function BriefResultsView({
  brief,
  originalSnapshot,
  onUpdate,
  onResetAll,
  onNewRequest,
}: Props) {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [activeQuoteId, setActiveQuoteId] = useState<string | null>(null);
  const [editingReqId, setEditingReqId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState<{ title: string; description: string }>({
    title: "",
    description: "",
  });
  const [editingSummary, setEditingSummary] = useState(false);
  const [summaryDraft, setSummaryDraft] = useState(brief.summary);
  const [editingMissingId, setEditingMissingId] = useState<string | null>(null);
  const [missingDraft, setMissingDraft] = useState<{ title: string; description: string; why: string }>({
    title: "",
    description: "",
    why: "",
  });
  const [editingQuestionId, setEditingQuestionId] = useState<string | null>(null);
  const [questionDraft, setQuestionDraft] = useState<{ question: string; impact: string }>({
    question: "",
    impact: "",
  });
  const [saveToast, setSaveToast] = useState<string | null>(null);
  const [reverifyBusy, setReverifyBusy] = useState(false);

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setCopiedKey(key);
    setTimeout(() => setCopiedKey((curr) => (curr === key ? null : curr)), 2200);
  };

  const syncScore = async (updated: ProjectBriefResponse) => {
    try {
      const readiness = await recalculateScore(updated);
      const next = { ...updated, readiness, updated_at: new Date().toISOString() };
      onUpdate(next);
      return next;
    } catch {
      onUpdate({ ...updated, updated_at: new Date().toISOString() });
      return updated;
    }
  };

  const startEditReq = (item: RequirementItem) => {
    setEditingReqId(item.id);
    setEditDraft({ title: item.title, description: item.description });
  };

  const saveEditReq = async (item: RequirementItem, bucket: "confirmed" | "assumption") => {
    setReverifyBusy(true);
    try {
      if (bucket === "confirmed") {
        const check = await reverifyRequirement({
          original_request: brief.original_request,
          original_title: item.original_title || item.title,
          original_description: item.original_description || item.description,
          edited_title: editDraft.title,
          edited_description: editDraft.description,
          source_quote: item.source_quote,
          current_classification: item.classification,
        });

        const updatedItem: RequirementItem = {
          ...item,
          title: editDraft.title.trim(),
          description: editDraft.description.trim(),
          is_edited: true,
          classification: check.classification,
          verification_status: check.verification_status,
          verification_note: check.reason,
        };

        let nextConfirmed = brief.confirmed_requirements;
        let nextAssumptions = brief.assumptions_and_unclear;
        if (check.requires_reverification) {
          // Move out of CONFIRMED so misleading confirmed status is never retained!
          nextConfirmed = nextConfirmed.filter((r) => r.id !== item.id);
          nextAssumptions = [updatedItem, ...nextAssumptions];
        } else {
          nextConfirmed = nextConfirmed.map((r) => (r.id === item.id ? updatedItem : r));
        }

        await syncScore({
          ...brief,
          confirmed_requirements: nextConfirmed,
          assumptions_and_unclear: nextAssumptions,
        });
        setSaveToast(
          check.requires_reverification
            ? "Edit flagged for re-verification and moved to Assumptions."
            : "Saved — edit remains aligned with source evidence."
        );
      } else {
        const nextAssumptions = brief.assumptions_and_unclear.map((r) =>
          r.id === item.id
            ? { ...r, title: editDraft.title.trim(), description: editDraft.description.trim(), is_edited: true }
            : r
        );
        await syncScore({ ...brief, assumptions_and_unclear: nextAssumptions });
        setSaveToast("Assumption updated.");
      }
      setEditingReqId(null);
      setTimeout(() => setSaveToast(null), 3200);
    } finally {
      setReverifyBusy(false);
    }
  };

  const saveSummary = () => {
    onUpdate({ ...brief, summary: summaryDraft.trim(), updated_at: new Date().toISOString() });
    setEditingSummary(false);
    setSaveToast("Executive summary saved.");
    setTimeout(() => setSaveToast(null), 2400);
  };

  const saveMissing = async (m: MissingDecisionItem) => {
    const next = brief.missing_decisions.map((item) =>
      item.id === m.id
        ? {
            ...item,
            title: missingDraft.title.trim(),
            description: missingDraft.description.trim(),
            why_it_matters: missingDraft.why.trim(),
            is_edited: true,
          }
        : item
    );
    setEditingMissingId(null);
    await syncScore({ ...brief, missing_decisions: next });
    setSaveToast("Missing decision updated.");
    setTimeout(() => setSaveToast(null), 2400);
  };

  const saveQuestion = async (q: ClientQuestionItem) => {
    const next = brief.client_questions.map((item) =>
      item.id === q.id
        ? {
            ...item,
            question: questionDraft.question.trim(),
            impact_if_unanswered: questionDraft.impact.trim(),
            is_edited: true,
          }
        : item
    );
    setEditingQuestionId(null);
    await syncScore({ ...brief, client_questions: next });
    setSaveToast("Client question updated.");
    setTimeout(() => setSaveToast(null), 2400);
  };

  const handleSaveSnapshot = async () => {
    const status = await saveBriefRemote(brief);
    onUpdate({ ...brief, persistence_status: status as ProjectBriefResponse["persistence_status"] });
    setSaveToast(
      status === "saved_supabase"
        ? "Changes saved to Supabase PostgreSQL."
        : "Changes saved in your local browser session."
    );
    setTimeout(() => setSaveToast(null), 3000);
  };

  const handleDeliverablesChange = (items: DeliverableItem[]) => {
    onUpdate({ ...brief, deliverables: items, updated_at: new Date().toISOString() });
  };

  return (
    <div className="space-y-6">
      {/* Top sticky action bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-charcoal/15 bg-white/95 p-4 shadow-sm backdrop-blur">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-serif text-3xl text-charcoal">{brief.project_name}</h1>
            <span className="rounded-full border border-tealbrand/30 bg-tealbrand/10 px-2.5 py-0.5 font-mono text-[11px] text-tealbrand">
              {brief.category_label}
            </span>
            <span
              className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] ${
                brief.is_demo_mode
                  ? "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                  : "border-confirmed-border bg-confirmed-bg text-confirmed-text"
              }`}
            >
              {brief.is_demo_mode ? "Demo Analysis Mode" : "Live Analysis"}
            </span>
          </div>
          <p className="mt-1 font-mono text-[11px] text-slateMuted">
            Brief ID: {brief.brief_id} · Evidence Integrity: {brief.verification_stats.evidence_integrity_pct}% ·{" "}
            {brief.verification_stats.downgraded_claims} unverified claim(s) blocked
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleSaveSnapshot}
            className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal/15 bg-paper px-3 py-2 text-xs font-medium text-charcoal hover:bg-paper-dark"
          >
            <Save className="h-3.5 w-3.5" /> Save Changes
          </button>
          <button
            onClick={onResetAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal/15 bg-white px-3 py-2 text-xs font-medium text-charcoal hover:bg-paper"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset to Generated
          </button>
          <button
            onClick={() => copyText("full", formatFullBriefMarkdown(brief))}
            className="inline-flex items-center gap-1.5 rounded-lg bg-charcoal px-4 py-2 text-xs font-medium text-paper hover:bg-tealbrand"
          >
            {copiedKey === "full" ? (
              <Check className="h-3.5 w-3.5 text-confirmed-border" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
            {copiedKey === "full" ? "Full Brief Copied!" : "Copy Full Brief"}
          </button>
          <button
            onClick={onNewRequest}
            className="rounded-lg border border-tealbrand px-3 py-2 text-xs font-medium text-tealbrand hover:bg-tealbrand hover:text-white"
          >
            New Request
          </button>
        </div>
      </div>

      {saveToast && (
        <div className="rounded-lg border border-confirmed-border bg-confirmed-bg px-4 py-2 text-xs font-medium text-confirmed-text">
          {saveToast}
        </div>
      )}

      {brief.is_demo_mode && brief.demo_notice && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amberwarn-border bg-amberwarn-bg p-4 text-xs text-amberwarn-text">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">Demo Mode Notice — Transparent Fallback</p>
            <p className="mt-0.5 leading-relaxed">{brief.demo_notice}</p>
          </div>
        </div>
      )}

      {/* Executive Summary + Readiness */}
      <div className="grid gap-5 lg:grid-cols-12">
        <div className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-2xl text-charcoal">Executive Summary</h2>
            {!editingSummary && (
              <button
                onClick={() => {
                  setSummaryDraft(brief.summary);
                  setEditingSummary(true);
                }}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-tealbrand hover:bg-tealbrand/10"
              >
                <Edit3 className="h-3.5 w-3.5" /> Edit
              </button>
            )}
          </div>
          {editingSummary ? (
            <div className="mt-3 space-y-2">
              <textarea
                value={summaryDraft}
                onChange={(e) => setSummaryDraft(e.target.value)}
                rows={4}
                className="w-full rounded-lg border border-charcoal/20 bg-paper/40 p-2.5 text-sm leading-relaxed"
              />
              <div className="flex gap-2">
                <button
                  onClick={saveSummary}
                  className="rounded-lg bg-charcoal px-3 py-1.5 text-xs font-medium text-paper"
                >
                  Save Summary
                </button>
                <button
                  onClick={() => setEditingSummary(false)}
                  className="rounded-lg border border-charcoal/15 px-3 py-1.5 text-xs"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-sm leading-relaxed text-charcoal/85">{brief.summary}</p>
          )}

          {/* Pipeline Trace Audit */}
          <div className="mt-5 border-t border-charcoal/10 pt-4">
            <p className="font-mono text-[10px] uppercase tracking-wider text-slateMuted">
              Verified Compilation Pipeline
            </p>
            <div className="mt-2 space-y-1.5">
              {brief.pipeline_trace.map((st) => (
                <div key={st.stage} className="flex items-start justify-between gap-2 text-[11px]">
                  <span className="font-medium text-charcoal/85">
                    0{st.stage}. {st.name}
                  </span>
                  <span className="shrink-0 font-mono text-slateMuted">{st.duration_ms.toFixed(1)} ms</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="lg:col-span-7">
          <ReadinessCard readiness={brief.readiness} />
        </div>
      </div>

      {/* Contradictions Banner */}
      {brief.contradictions.length > 0 && (
        <section className="rounded-xl border border-riskred-border bg-riskred-bg p-5">
          <h2 className="flex items-center gap-2 font-serif text-2xl text-riskred-text">
            <ShieldAlert className="h-5 w-5" /> Contradictions Detected ({brief.contradictions.length})
          </h2>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            {brief.contradictions.map((c) => (
              <div key={c.id} className="rounded-lg border border-riskred-border bg-white p-3.5">
                <p className="text-sm font-semibold text-charcoal">{c.title}</p>
                <p className="mt-1 text-xs text-charcoal/80">{c.description}</p>
                <p className="mt-1.5 font-mono text-[11px] text-riskred-text">
                  &ldquo;{c.quote_a}&rdquo; ↔ &ldquo;{c.quote_b}&rdquo;
                </p>
                <p className="mt-1.5 text-[11px] text-charcoal/70">Hint: {c.resolution_hint}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Original Request Verbatim Evidence Panel */}
      <OriginalRequestPanel
        originalRequest={brief.original_request}
        confirmed={brief.confirmed_requirements}
        activeQuoteId={activeQuoteId}
        onSelectQuote={setActiveQuoteId}
      />

      {/* Bucket 1: Confirmed Requirements */}
      <section className="rounded-xl border border-confirmed-border bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-serif text-2xl text-charcoal">
              <ShieldCheck className="h-5 w-5 text-confirmed-text" />
              Confirmed Requirements ({brief.confirmed_requirements.length})
            </h2>
            <p className="text-xs text-slateMuted">
              Every item below passed deterministic Python quote verification against the original client text.
            </p>
          </div>
          <button
            onClick={() => copyText("confirmed", formatSectionConfirmed(brief))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal/15 bg-paper px-3 py-1.5 text-xs font-medium text-charcoal hover:bg-paper-dark"
          >
            {copiedKey === "confirmed" ? <Check className="h-3.5 w-3.5 text-confirmed-text" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedKey === "confirmed" ? "Copied" : "Copy section"}
          </button>
        </div>

        {brief.confirmed_requirements.length === 0 ? (
          <p className="rounded-lg border border-dashed border-charcoal/20 p-4 text-xs text-slateMuted">
            No requirements had verifiable verbatim evidence in the original text. Check Assumptions &amp; Missing Decisions below.
          </p>
        ) : (
          <div className="space-y-3">
            {brief.confirmed_requirements.map((item) => (
              <div
                key={item.id}
                className={`rounded-lg border p-4 transition ${
                  activeQuoteId === item.id
                    ? "border-terracotta bg-[#fdf6f3]"
                    : "border-confirmed-border/80 bg-confirmed-bg/35"
                }`}
              >
                {editingReqId === item.id ? (
                  <div className="space-y-2.5">
                    <input
                      value={editDraft.title}
                      onChange={(e) => setEditDraft({ ...editDraft, title: e.target.value })}
                      className="w-full rounded-lg border border-charcoal/20 bg-white px-3 py-1.5 text-sm font-medium"
                    />
                    <textarea
                      value={editDraft.description}
                      onChange={(e) => setEditDraft({ ...editDraft, description: e.target.value })}
                      rows={2}
                      className="w-full rounded-lg border border-charcoal/20 bg-white px-3 py-1.5 text-xs"
                    />
                    <p className="text-[11px] text-amberwarn-text">
                      Saving will re-verify your edit against locked evidence &ldquo;{item.source_quote}&rdquo;.
                    </p>
                    <div className="flex gap-2">
                      <button
                        disabled={reverifyBusy}
                        onClick={() => saveEditReq(item, "confirmed")}
                        className="rounded-lg bg-tealbrand px-3 py-1.5 text-xs font-medium text-white disabled:opacity-60"
                      >
                        {reverifyBusy ? "Verifying..." : "Save & Re-verify"}
                      </button>
                      <button
                        onClick={() => setEditingReqId(null)}
                        className="rounded-lg border border-charcoal/15 bg-white px-3 py-1.5 text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-charcoal">{item.title}</h3>
                        <span className="inline-flex items-center gap-1 rounded-full border border-confirmed-border bg-confirmed-bg px-2 py-0.5 font-mono text-[10px] text-confirmed-text">
                          <Lock className="h-2.5 w-2.5" /> {item.verification_status}
                        </span>
                        <span className="rounded-full border border-charcoal/15 bg-white px-2 py-0.5 font-mono text-[10px] text-charcoal/70">
                          {item.risk_level} RISK
                        </span>
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-charcoal/80">{item.description}</p>
                      <div className="mt-2 inline-flex max-w-full flex-wrap items-center gap-2 rounded-md border border-confirmed-border/70 bg-white px-2.5 py-1">
                        <span className="font-mono text-[10px] uppercase text-slateMuted">Evidence:</span>
                        <span className="font-mono text-xs text-confirmed-text">
                          &ldquo;{item.source_quote}&rdquo;
                        </span>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <button
                        onClick={() => setActiveQuoteId(activeQuoteId === item.id ? null : item.id)}
                        className="inline-flex items-center gap-1 rounded border border-tealbrand/30 bg-white px-2.5 py-1 text-[11px] font-medium text-tealbrand hover:bg-tealbrand hover:text-white"
                      >
                        <SearchCheck className="h-3 w-3" /> {activeQuoteId === item.id ? "Clear" : "Inspect"}
                      </button>
                      <button
                        onClick={() => startEditReq(item)}
                        className="inline-flex items-center gap-1 rounded border border-charcoal/15 bg-white px-2.5 py-1 text-[11px] text-charcoal hover:bg-paper"
                      >
                        <Edit3 className="h-3 w-3" /> Edit
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Bucket 2: Assumptions & Unclear Wording */}
      <section className="rounded-xl border border-amberwarn-border bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-serif text-2xl text-charcoal">
              <AlertTriangle className="h-5 w-5 text-amberwarn-text" />
              Assumptions &amp; Unclear Wording ({brief.assumptions_and_unclear.length})
            </h2>
            <p className="text-xs text-slateMuted">
              Items inferred without exact evidence, ambiguous wording, downgraded hallucinations, or edited items awaiting re-verification.
            </p>
          </div>
          <button
            onClick={() => copyText("assumptions", formatSectionAssumptions(brief))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal/15 bg-paper px-3 py-1.5 text-xs font-medium text-charcoal hover:bg-paper-dark"
          >
            {copiedKey === "assumptions" ? <Check className="h-3.5 w-3.5 text-confirmed-text" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedKey === "assumptions" ? "Copied" : "Copy section"}
          </button>
        </div>

        <div className="space-y-2.5">
          {brief.assumptions_and_unclear.map((item) => (
            <div key={item.id} className="rounded-lg border border-amberwarn-border/80 bg-amberwarn-bg/35 p-4">
              {editingReqId === item.id ? (
                <div className="space-y-2">
                  <input
                    value={editDraft.title}
                    onChange={(e) => setEditDraft({ ...editDraft, title: e.target.value })}
                    className="w-full rounded border border-charcoal/20 bg-white px-3 py-1.5 text-sm font-medium"
                  />
                  <textarea
                    value={editDraft.description}
                    onChange={(e) => setEditDraft({ ...editDraft, description: e.target.value })}
                    rows={2}
                    className="w-full rounded border border-charcoal/20 bg-white px-3 py-1.5 text-xs"
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => saveEditReq(item, "assumption")}
                      className="rounded bg-charcoal px-3 py-1 text-xs text-paper"
                    >
                      Save
                    </button>
                    <button
                      onClick={() => setEditingReqId(null)}
                      className="rounded border border-charcoal/15 bg-white px-3 py-1 text-xs"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-charcoal">{item.title}</h3>
                      <span
                        className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                          item.verification_status === "NEEDS_REVERIFICATION" ||
                          item.verification_status.startsWith("REJECTED_")
                            ? "border-riskred-border bg-riskred-bg text-riskred-text"
                            : "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                        }`}
                      >
                        {item.verification_status}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-charcoal/80">{item.description}</p>
                    <p className="mt-1 text-[11px] italic text-charcoal/70">{item.verification_note}</p>
                    {item.source_quote && (
                      <p className="mt-1 font-mono text-[11px] text-amberwarn-text">
                        Unclear wording cited: &ldquo;{item.source_quote}&rdquo;
                      </p>
                    )}
                  </div>
                  <button
                    onClick={() => startEditReq(item)}
                    className="shrink-0 rounded border border-charcoal/15 bg-white px-2.5 py-1 text-[11px] text-charcoal hover:bg-paper"
                  >
                    Edit
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Bucket 3: Missing Decisions + Risk-Ranked Questions */}
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="font-serif text-2xl text-charcoal">
                Missing Decisions ({brief.missing_decisions.length})
              </h2>
              <p className="text-xs text-slateMuted">Audited against the {brief.category_label} rubric.</p>
            </div>
            <button
              onClick={() => copyText("missing", formatSectionMissing(brief))}
              className="inline-flex items-center gap-1 rounded-lg border border-charcoal/15 bg-paper px-2.5 py-1 text-[11px]"
            >
              {copiedKey === "missing" ? <Check className="h-3 w-3 text-confirmed-text" /> : <Copy className="h-3 w-3" />}
              {copiedKey === "missing" ? "Copied" : "Copy"}
            </button>
          </div>
          <div className="space-y-2.5">
            {brief.missing_decisions.map((m) => (
              <div key={m.id} className="rounded-lg border border-charcoal/10 bg-paper/40 p-3.5">
                {editingMissingId === m.id ? (
                  <div className="space-y-2">
                    <input
                      value={missingDraft.title}
                      onChange={(e) => setMissingDraft({ ...missingDraft, title: e.target.value })}
                      className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs font-medium"
                    />
                    <textarea
                      value={missingDraft.description}
                      onChange={(e) => setMissingDraft({ ...missingDraft, description: e.target.value })}
                      rows={2}
                      className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs"
                    />
                    <textarea
                      value={missingDraft.why}
                      onChange={(e) => setMissingDraft({ ...missingDraft, why: e.target.value })}
                      rows={2}
                      className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs"
                    />
                    <div className="flex gap-2">
                      <button onClick={() => saveMissing(m)} className="rounded bg-charcoal px-2.5 py-1 text-[11px] text-paper">
                        Save
                      </button>
                      <button onClick={() => setEditingMissingId(null)} className="rounded border border-charcoal/15 px-2.5 py-1 text-[11px]">
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-charcoal">{m.title}</span>
                        <span
                          className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                            m.risk_level === "HIGH"
                              ? "border-riskred-border bg-riskred-bg text-riskred-text"
                              : "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                          }`}
                        >
                          {m.risk_level}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-charcoal/80">{m.description}</p>
                      <p className="mt-1 text-[11px] text-tealbrand">Why it matters: {m.why_it_matters}</p>
                    </div>
                    <button
                      onClick={() => {
                        setEditingMissingId(m.id);
                        setMissingDraft({ title: m.title, description: m.description, why: m.why_it_matters });
                      }}
                      className="text-[11px] text-tealbrand hover:underline"
                    >
                      Edit
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 font-serif text-2xl text-charcoal">
                <HelpCircle className="h-5 w-5 text-terracotta" />
                Client Questions ({brief.client_questions.length})
              </h2>
              <p className="text-xs text-slateMuted">Risk-ranked outreach prompts tied directly to gaps.</p>
            </div>
            <button
              onClick={() => copyText("questions", formatSectionQuestions(brief))}
              className="inline-flex items-center gap-1 rounded-lg border border-charcoal/15 bg-paper px-2.5 py-1 text-[11px]"
            >
              {copiedKey === "questions" ? <Check className="h-3 w-3 text-confirmed-text" /> : <Copy className="h-3 w-3" />}
              {copiedKey === "questions" ? "Copied" : "Copy"}
            </button>
          </div>
          <div className="space-y-2.5">
            {brief.client_questions.map((q) => (
              <div key={q.id} className="rounded-lg border border-charcoal/10 bg-paper/40 p-3.5">
                {editingQuestionId === q.id ? (
                  <div className="space-y-2">
                    <textarea
                      value={questionDraft.question}
                      onChange={(e) => setQuestionDraft({ ...questionDraft, question: e.target.value })}
                      rows={2}
                      className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs"
                    />
                    <textarea
                      value={questionDraft.impact}
                      onChange={(e) => setQuestionDraft({ ...questionDraft, impact: e.target.value })}
                      rows={2}
                      className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs"
                    />
                    <div className="flex gap-2">
                      <button onClick={() => saveQuestion(q)} className="rounded bg-charcoal px-2.5 py-1 text-[11px] text-paper">
                        Save
                      </button>
                      <button onClick={() => setEditingQuestionId(null)} className="rounded border border-charcoal/15 px-2.5 py-1 text-[11px]">
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                            q.priority === "HIGH"
                              ? "bg-riskred-bg text-riskred-text"
                              : q.priority === "MEDIUM"
                              ? "bg-amberwarn-bg text-amberwarn-text"
                              : "bg-paper-dark text-charcoal/70"
                          }`}
                        >
                          {q.priority}
                        </span>
                        <span className="font-mono text-[10px] text-slateMuted">{q.related_missing_title}</span>
                      </div>
                      <p className="mt-1 text-sm font-medium text-charcoal">{q.question}</p>
                      <p className="mt-1 text-[11px] text-charcoal/75">Impact: {q.impact_if_unanswered}</p>
                    </div>
                    <button
                      onClick={() => {
                        setEditingQuestionId(q.id);
                        setQuestionDraft({ question: q.question, impact: q.impact_if_unanswered });
                      }}
                      className="text-[11px] text-tealbrand hover:underline"
                    >
                      Edit
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Deliverables */}
      <DeliverablesChecklist
        deliverables={brief.deliverables}
        onChange={handleDeliverablesChange}
        onCopySection={() => copyText("deliverables", formatSectionDeliverables(brief))}
        copied={copiedKey === "deliverables"}
      />

      {/* Domain Rubric Matrix */}
      <section className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-serif text-2xl text-charcoal">
            Domain Rubric Audit — {brief.category_label}
          </h2>
          <span className="font-mono text-[11px] text-slateMuted">5 built-in rubrics active</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-charcoal/15 font-mono text-[10px] uppercase tracking-wider text-slateMuted">
                <th className="py-2 pr-3">Rubric Slot</th>
                <th className="py-2 pr-3">Tier</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Detail / Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-charcoal/10">
              {brief.rubric_audit.map((row) => (
                <tr key={row.key}>
                  <td className="py-2.5 pr-3 font-medium text-charcoal">{row.label}</td>
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-slateMuted">{row.importance}</td>
                  <td className="py-2.5 pr-3">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                        row.status === "covered"
                          ? "border-confirmed-border bg-confirmed-bg text-confirmed-text"
                          : row.status === "unclear"
                          ? "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                          : row.status === "not_applicable"
                          ? "border-charcoal/15 bg-paper text-slateMuted"
                          : "border-riskred-border bg-riskred-bg text-riskred-text"
                      }`}
                    >
                      {row.status === "covered" && <CheckCircle2 className="h-2.5 w-2.5" />}
                      {row.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="py-2.5 text-charcoal/80">{row.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
