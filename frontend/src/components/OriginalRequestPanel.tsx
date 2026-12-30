"use client";

import React from "react";
import { Quote } from "lucide-react";
import { RequirementItem } from "@/lib/types";

interface Props {
  originalRequest: string;
  confirmed: RequirementItem[];
  activeQuoteId: string | null;
  onSelectQuote: (id: string | null) => void;
}

export default function OriginalRequestPanel({
  originalRequest,
  confirmed,
  activeQuoteId,
}: Props) {
  // Build non-overlapping highlighted spans from verified offsets
  const spans = confirmed
    .filter((r) => r.quote_start !== null && r.quote_end !== null && r.quote_end > r.quote_start)
    .sort((a, b) => (a.quote_start as number) - (b.quote_start as number));

  const nodes: React.ReactNode[] = [];
  let cursor = 0;

  spans.forEach((span) => {
    const start = span.quote_start as number;
    const end = span.quote_end as number;
    if (start < cursor) return; // skip overlapping span
    if (start > cursor) {
      nodes.push(<span key={`t-${cursor}`}>{originalRequest.slice(cursor, start)}</span>);
    }
    const isActive = activeQuoteId === span.id;
    nodes.push(
      <mark
        key={`m-${span.id}`}
        title={`Verified: ${span.title}`}
        className={isActive ? "evidence-mark-active font-medium" : "evidence-mark"}
      >
        {originalRequest.slice(start, end)}
      </mark>
    );
    cursor = end;
  });

  if (cursor < originalRequest.length) {
    nodes.push(<span key={`t-end`}>{originalRequest.slice(cursor)}</span>);
  }

  return (
    <div className="rounded-xl border border-charcoal/15 bg-charcoal p-5 text-paper shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-serif text-xl text-paper">
          <Quote className="h-4 w-4 text-terracotta" /> Original Client Request (Verbatim)
        </h3>
        <span className="font-mono text-[11px] uppercase tracking-wider text-slateMuted">
          Read-only · {spans.length} span(s) linked
        </span>
      </div>
      <div className="whitespace-pre-wrap rounded-lg border border-white/10 bg-[#182326] p-4 font-mono text-[13px] leading-relaxed text-paper/95">
        {nodes.length > 0 ? nodes : originalRequest}
      </div>
      <p className="mt-2.5 text-[11px] text-slateMuted">
        Green highlights correspond verbatim to verified CONFIRMED requirements. Click &ldquo;Inspect&rdquo; on any
        confirmed item to spotlight its exact source span above.
      </p>
    </div>
  );
}
