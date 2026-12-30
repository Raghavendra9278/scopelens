"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  AnalysisTemplate,
  HealthResponse,
  PipelineStageTrace,
  ProjectBriefResponse,
  SampleRequestItem,
} from "@/lib/types";
import { analyzeBriefStream, fetchHealth, fetchSamples } from "@/lib/api";
import BriefResultsView from "./BriefResultsView";

const STAGE_LABELS = [
  "Reading original request",
  "Extracting explicit requirements",
  "Checking source evidence",
  "Identifying missing information",
  "Ranking clarification questions",
  "Compiling the project brief",
];

const FALLBACK_SAMPLES: SampleRequestItem[] = [
  {
    id: "clinic-booking",
    label: "Clinic Booking App",
    category: "booking_appointments",
    category_label: "Booking & Appointment Systems",
    project_name: "Multi-Clinic Booking App",
    ambiguity_hint: "Canonical Round 1 prompt",
    raw_request:
      "Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month.",
  },
  {
    id: "ecommerce-store",
    label: "Artisan E-Commerce",
    category: "ecommerce_payments",
    category_label: "E-Commerce & Payments",
    project_name: "Kancheepuram Handloom Store",
    ambiguity_hint: "Payments & shipping open",
    raw_request:
      "We need an e-commerce website to sell handmade silk sarees with product catalog, size and colour variants, shopping cart, and Razorpay checkout. Customers keep asking about WhatsApp order updates and GST invoices. Should look modern and launch in 6 weeks.",
  },
];

export default function ScopeLensWorkspace() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [samples, setSamples] = useState<SampleRequestItem[]>(FALLBACK_SAMPLES);
  const [rawRequest, setRawRequest] = useState("");
  const [projectName, setProjectName] = useState("");
  const [category, setCategory] = useState("auto");
  const [template, setTemplate] = useState<AnalysisTemplate>("standard");

  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [stages, setStages] = useState<PipelineStageTrace[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [brief, setBrief] = useState<ProjectBriefResponse | null>(null);
  const [originalSnapshot, setOriginalSnapshot] = useState<ProjectBriefResponse | null>(null);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
    fetchSamples()
      .then(setSamples)
      .catch(() => setSamples(FALLBACK_SAMPLES));
  }, []);

  const handleLoadSample = (s: SampleRequestItem) => {
    setRawRequest(s.raw_request);
    setProjectName(s.project_name);
    setCategory(s.category);
    setError(null);
  };

  const handleAnalyze = async () => {
    if (!rawRequest.trim()) {
      setError("Please paste a client project request or load an example before analyzing.");
      return;
    }
    setError(null);
    setIsAnalyzing(true);
    setStages([]);

    try {
      const result = await analyzeBriefStream(
        {
          raw_request: rawRequest,
          project_name: projectName.trim() || undefined,
          category,
          analysis_template: template,
        },
        (st) => {
          setStages((prev) => [...prev.filter((p) => p.stage !== st.stage), st]);
        }
      );
      setBrief(result);
      setOriginalSnapshot(structuredClone(result));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach ScopeLens backend. Verify NEXT_PUBLIC_API_BASE_URL and server status."
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className="min-h-screen bg-paper text-charcoal">
      {/* Header */}
      <header className="border-b border-charcoal/10 bg-paper/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-charcoal text-paper">
              <div className="h-3.5 w-3.5 rounded-full border-2 border-terracotta bg-tealbrand" />
            </div>
            <div>
              <span className="font-serif text-2xl leading-none tracking-tight text-charcoal">
                ScopeLens
              </span>
              <p className="font-mono text-[10px] uppercase tracking-widest text-slateMuted">
                Stop guessing scope. Compile it.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            {health ? (
              <span
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[10px] ${
                  health.gemini_configured
                    ? "border-confirmed-border bg-confirmed-bg text-confirmed-text"
                    : "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.gemini_configured ? "bg-confirmed-text" : "bg-amberwarn-text"
                  }`}
                />
                {health.gemini_configured ? "Analysis Engine Ready" : "API Live · Demo Mode"}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-charcoal/15 bg-white px-2.5 py-1 font-mono text-[10px] text-slateMuted">
                No sign-in required
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {brief && originalSnapshot ? (
          <BriefResultsView
            brief={brief}
            originalSnapshot={originalSnapshot}
            onUpdate={setBrief}
            onResetAll={() => setBrief(structuredClone(originalSnapshot))}
            onNewRequest={() => {
              setBrief(null);
              setOriginalSnapshot(null);
              setStages([]);
            }}
          />
        ) : (
          <div className="space-y-8">
            {/* Hero */}
            <section className="max-w-3xl">
              <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-tealbrand">
                HackTheFuture Round 2 · Team Tiger T37
              </p>
              <h1 className="mt-2 font-serif text-4xl leading-[1.08] tracking-tight text-charcoal sm:text-6xl">
                Turn vague client messages into <span className="italic text-tealbrand">evidence-locked</span>{" "}
                project briefs.
              </h1>
              <p className="mt-4 max-w-2xl text-sm leading-relaxed text-charcoal/75 sm:text-base">
                Standard AI wraps guesses inside confident prose. ScopeLens verifies every confirmed requirement
                against verbatim client quotes using a deterministic Python safety gate — separating what is
                confirmed, what is assumed, and what must be asked before kickoff.
              </p>
            </section>

            {/* Primary Compiler Workspace */}
            <section className="grid gap-6 lg:grid-cols-12">
              <div className="rounded-2xl border border-charcoal/15 bg-white p-5 shadow-sm sm:p-6 lg:col-span-8">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <label htmlFor="raw-request" className="font-serif text-2xl text-charcoal">
                    Client Request Input
                  </label>
                  <button
                    onClick={() => {
                      setRawRequest("");
                      setProjectName("");
                      setError(null);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs text-slateMuted hover:bg-paper hover:text-charcoal"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Clear
                  </button>
                </div>

                <div className="mb-4 grid gap-3 sm:grid-cols-3">
                  <input
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    placeholder="Project name (optional)"
                    className="rounded-lg border border-charcoal/15 bg-paper/40 px-3 py-2 text-xs focus:border-tealbrand focus:outline-none"
                  />
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    aria-label="Project category"
                    className="rounded-lg border border-charcoal/15 bg-paper/40 px-3 py-2 text-xs focus:border-tealbrand focus:outline-none"
                  >
                    <option value="auto">Auto-detect category</option>
                    <option value="booking_appointments">Booking &amp; Appointments</option>
                    <option value="ecommerce_payments">E-Commerce &amp; Payments</option>
                    <option value="web_software">Web &amp; Software Apps</option>
                    <option value="business_service">Business &amp; Service Platforms</option>
                    <option value="mobile_apps">Mobile Applications</option>
                  </select>
                  <select
                    value={template}
                    onChange={(e) => setTemplate(e.target.value as AnalysisTemplate)}
                    aria-label="Analysis template"
                    className="rounded-lg border border-charcoal/15 bg-paper/40 px-3 py-2 text-xs focus:border-tealbrand focus:outline-none"
                  >
                    <option value="standard">Template: Standard Audit</option>
                    <option value="strict_agency">Template: Strict Agency</option>
                    <option value="startup_mvp">Template: Startup MVP</option>
                  </select>
                </div>

                <textarea
                  id="raw-request"
                  value={rawRequest}
                  onChange={(e) => setRawRequest(e.target.value)}
                  rows={7}
                  placeholder='Paste an email, WhatsApp chat, or messy brief... e.g. "Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month."'
                  className="w-full resize-y rounded-xl border border-charcoal/20 bg-paper/40 p-4 font-mono text-[13px] leading-relaxed text-charcoal placeholder:text-slateMuted/80 focus:border-tealbrand focus:bg-white focus:outline-none"
                />

                {error && (
                  <div className="mt-3 flex items-start gap-2 rounded-lg border border-riskred-border bg-riskred-bg p-3 text-xs text-riskred-text">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{error}</span>
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="font-mono text-[11px] text-slateMuted">
                    {rawRequest.length} chars · {rawRequest.trim() ? rawRequest.trim().split(/\s+/).length : 0} words
                  </p>
                  <button
                    onClick={handleAnalyze}
                    disabled={isAnalyzing}
                    className="inline-flex items-center gap-2 rounded-xl bg-charcoal px-6 py-3 text-sm font-medium text-paper shadow-sm transition hover:bg-tealbrand disabled:opacity-60"
                  >
                    {isAnalyzing ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" /> Compiling Brief...
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-4 w-4 text-terracotta" /> Analyze Request{" "}
                        <ArrowRight className="h-4 w-4" />
                      </>
                    )}
                  </button>
                </div>

                {/* Live SSE Stage Progress */}
                {isAnalyzing && (
                  <div className="mt-5 rounded-xl border border-tealbrand/25 bg-paper p-4">
                    <p className="mb-2.5 font-mono text-[10px] uppercase tracking-wider text-tealbrand">
                      Real-Time Backend Pipeline
                    </p>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {STAGE_LABELS.map((label, idx) => {
                        const hit = stages.find((s) => s.stage === idx + 1);
                        return (
                          <div key={label} className="flex items-start gap-2 text-xs">
                            {hit ? (
                              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-confirmed-text" />
                            ) : (
                              <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-slateMuted" />
                            )}
                            <div>
                              <p className={hit ? "font-medium text-charcoal" : "text-slateMuted"}>
                                0{idx + 1}. {label}
                              </p>
                              {hit && <p className="text-[10px] text-slateMuted">{hit.summary}</p>}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {/* Sample Requests Sidebar */}
              <div className="flex flex-col gap-4 lg:col-span-4">
                <div className="rounded-2xl border border-charcoal/15 bg-white p-5 shadow-sm">
                  <p className="font-mono text-[11px] uppercase tracking-wider text-slateMuted">
                    Load Example Request
                  </p>
                  <div className="mt-3 space-y-2">
                    {samples.map((s) => (
                      <button
                        key={s.id}
                        onClick={() => handleLoadSample(s)}
                        className="w-full rounded-xl border border-charcoal/10 bg-paper/45 p-3 text-left transition hover:border-tealbrand/40 hover:bg-paper"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-charcoal">{s.label}</span>
                          <span className="font-mono text-[10px] text-tealbrand">Load →</span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-slateMuted">{s.ambiguity_hint}</p>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>

            {/* Three Clarity Buckets */}
            <section className="grid gap-4 md:grid-cols-3">
              <div className="rounded-xl border border-confirmed-border bg-confirmed-bg/50 p-5">
                <p className="font-mono text-[10px] uppercase tracking-wider text-confirmed-text">Bucket 01</p>
                <h2 className="mt-1 flex items-center gap-1.5 font-serif text-2xl text-charcoal">
                  <ShieldCheck className="h-5 w-5 text-confirmed-text" /> Confirmed
                </h2>
                <p className="mt-1.5 text-xs leading-relaxed text-charcoal/80">
                  Strictly verbatim quote-locked requirements verified by deterministic Python logic. Zero fabricated
                  quotes pass through.
                </p>
              </div>
              <div className="rounded-xl border border-amberwarn-border bg-amberwarn-bg/50 p-5">
                <p className="font-mono text-[10px] uppercase tracking-wider text-amberwarn-text">Bucket 02</p>
                <h2 className="mt-1 font-serif text-2xl text-charcoal">Unclear &amp; Missing</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-charcoal/80">
                  Inferred assumptions, vague wording like &ldquo;clean UI&rdquo;, and absent slots across 5 domain
                  rubrics surfaced explicitly.
                </p>
              </div>
              <div className="rounded-xl border border-riskred-border bg-riskred-bg/50 p-5">
                <p className="font-mono text-[10px] uppercase tracking-wider text-riskred-text">Bucket 03</p>
                <h2 className="mt-1 font-serif text-2xl text-charcoal">Client Questions</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-charcoal/80">
                  HIGH / MEDIUM / LOW priority clarification questions tailored to the request before committing sprint
                  scope.
                </p>
              </div>
            </section>

            {/* Workflow Strip */}
            <section className="rounded-xl border border-charcoal/15 bg-charcoal p-5 text-paper">
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-6">
                {STAGE_LABELS.map((step, i) => (
                  <div key={step}>
                    <p className="font-mono text-[10px] text-terracotta">STEP 0{i + 1}</p>
                    <p className="mt-0.5 text-xs font-medium text-paper">{step}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}
      </main>

      <footer className="mt-12 border-t border-charcoal/10 py-6 text-center text-xs text-slateMuted">
        ScopeLens by Team Tiger T37 (K Raghavendra, Prabhakar S, Sathish P, Sricharan S) · HackTheFuture Round 2 —
        We Code Coders
      </footer>
    </div>
  );
}
