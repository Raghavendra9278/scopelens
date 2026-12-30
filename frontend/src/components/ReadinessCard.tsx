"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import { ReadinessScore } from "@/lib/types";

interface Props {
  readiness: ReadinessScore;
}

const badgeColor = (cat: ReadinessScore["category"]) => {
  switch (cat) {
    case "Kickoff Ready":
      return "bg-confirmed-bg text-confirmed-text border-confirmed-border";
    case "Needs Clarification":
      return "bg-amberwarn-bg text-amberwarn-text border-amberwarn-border";
    case "High Ambiguity":
      return "bg-riskred-bg text-riskred-text border-riskred-border";
    default:
      return "bg-charcoal text-paper border-charcoal";
  }
};

const barColor = (score: number) => {
  if (score >= 75) return "bg-confirmed-text";
  if (score >= 50) return "bg-[#B87A14]";
  return "bg-terracotta";
};

export default function ReadinessCard({ readiness }: Props) {
  return (
    <div className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-wider text-slateMuted">
            Deterministic Readiness Score · {readiness.formula_version}
          </p>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-serif text-5xl leading-none text-charcoal">{readiness.score}</span>
            <span className="font-mono text-sm text-slateMuted">/ 100</span>
          </div>
        </div>
        <span
          className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium ${badgeColor(
            readiness.category
          )}`}
        >
          {readiness.category}
        </span>
      </div>

      <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-paper-dark">
        <div
          className={`h-full transition-all duration-500 ${barColor(readiness.score)}`}
          style={{ width: `${Math.max(2, readiness.score)}%` }}
        />
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {readiness.factors.map((f) => {
          const pct = Math.round((f.earned / f.max_points) * 100);
          return (
            <div key={f.factor} className="rounded-lg border border-charcoal/10 bg-paper/50 p-3">
              <div className="flex items-center justify-between text-xs font-medium text-charcoal">
                <span>{f.factor}</span>
                <span className="font-mono text-[11px] text-tealbrand">
                  {f.earned.toFixed(1)}/{f.max_points}
                </span>
              </div>
              <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-charcoal/10">
                <div className="h-full bg-tealbrand transition-all" style={{ width: `${pct}%` }} />
              </div>
              <p className="mt-1.5 text-[11px] leading-snug text-charcoal/70">{f.detail}</p>
            </div>
          );
        })}
      </div>

      <div className="mt-4 grid gap-3 border-t border-charcoal/10 pt-4 sm:grid-cols-2">
        <div>
          <p className="flex items-center gap-1.5 text-xs font-semibold text-charcoal">
            <Info className="h-3.5 w-3.5 text-tealbrand" /> Score Drivers
          </p>
          <ul className="mt-1.5 space-y-1 text-xs text-charcoal/75">
            {readiness.reasons.map((r, i) => (
              <li key={i} className="flex gap-1.5">
                <AlertCircle className="mt-0.5 h-3 w-3 shrink-0 text-terracotta" />
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="flex items-center gap-1.5 text-xs font-semibold text-charcoal">
            <CheckCircle2 className="h-3.5 w-3.5 text-confirmed-text" /> Recommended Next Actions
          </p>
          <ul className="mt-1.5 space-y-1 text-xs text-charcoal/75">
            {readiness.recommended_actions.map((a, i) => (
              <li key={i} className="flex gap-1.5">
                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-tealbrand" />
                <span>{a}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
