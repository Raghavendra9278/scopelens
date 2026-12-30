"use client";

import React, { useState } from "react";
import { CheckSquare, Plus, Square, Trash2, Copy, Check } from "lucide-react";
import { DeliverableItem } from "@/lib/types";

interface Props {
  deliverables: DeliverableItem[];
  onChange: (items: DeliverableItem[]) => void;
  onCopySection: () => void;
  copied: boolean;
}

export default function DeliverablesChecklist({
  deliverables,
  onChange,
  onCopySection,
  copied,
}: Props) {
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);

  const toggle = (id: string) => {
    onChange(deliverables.map((d) => (d.id === id ? { ...d, completed: !d.completed } : d)));
  };

  const remove = (id: string) => {
    onChange(deliverables.filter((d) => d.id !== id));
  };

  const updateField = (id: string, field: "title" | "description", val: string) => {
    onChange(deliverables.map((d) => (d.id === id ? { ...d, [field]: val } : d)));
  };

  const addItem = () => {
    if (!newTitle.trim()) return;
    const item: DeliverableItem = {
      id: `del-custom-${Date.now()}`,
      title: newTitle.trim(),
      description: newDesc.trim() || "Added manually during scope review.",
      source_type: "SUGGESTED",
      linked_evidence_quote: null,
      verification_status: "AI_INFERRED",
      completed: false,
      is_custom: true,
    };
    onChange([...deliverables, item]);
    setNewTitle("");
    setNewDesc("");
  };

  const doneCount = deliverables.filter((d) => d.completed).length;

  return (
    <section className="rounded-xl border border-charcoal/15 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-serif text-2xl text-charcoal">Deliverables Checklist</h2>
          <p className="text-xs text-slateMuted">
            {doneCount}/{deliverables.length} marked complete · Explicitly requested items are distinguished from suggested work.
          </p>
        </div>
        <button
          onClick={onCopySection}
          className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal/15 bg-paper px-3 py-1.5 text-xs font-medium text-charcoal hover:bg-paper-dark"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-confirmed-text" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? "Copied" : "Copy section"}
        </button>
      </div>

      <div className="space-y-2.5">
        {deliverables.map((item) => (
          <div
            key={item.id}
            className="flex items-start gap-3 rounded-lg border border-charcoal/10 bg-paper/40 p-3 transition hover:border-tealbrand/30"
          >
            <button
              onClick={() => toggle(item.id)}
              aria-label={`Toggle ${item.title}`}
              className="mt-0.5 text-tealbrand"
            >
              {item.completed ? (
                <CheckSquare className="h-4 w-4 text-confirmed-text" />
              ) : (
                <Square className="h-4 w-4 text-slateMuted" />
              )}
            </button>
            <div className="min-w-0 flex-1">
              {editingId === item.id ? (
                <div className="space-y-2">
                  <input
                    value={item.title}
                    onChange={(e) => updateField(item.id, "title", e.target.value)}
                    className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-sm font-medium"
                  />
                  <textarea
                    value={item.description}
                    onChange={(e) => updateField(item.id, "description", e.target.value)}
                    rows={2}
                    className="w-full rounded border border-charcoal/20 bg-white px-2.5 py-1 text-xs"
                  />
                  <button
                    onClick={() => setEditingId(null)}
                    className="rounded bg-charcoal px-2.5 py-1 text-xs text-paper"
                  >
                    Done
                  </button>
                </div>
              ) : (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`text-sm font-medium ${
                        item.completed ? "line-through text-slateMuted" : "text-charcoal"
                      }`}
                    >
                      {item.title}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                        item.source_type === "EXPLICITLY_REQUESTED"
                          ? "border-confirmed-border bg-confirmed-bg text-confirmed-text"
                          : "border-amberwarn-border bg-amberwarn-bg text-amberwarn-text"
                      }`}
                    >
                      {item.source_type === "EXPLICITLY_REQUESTED" ? "Requested" : "Suggested"}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-charcoal/75">{item.description}</p>
                  {item.linked_evidence_quote && (
                    <p className="mt-1 font-mono text-[11px] text-confirmed-text">
                      Evidence: &ldquo;{item.linked_evidence_quote}&rdquo;
                    </p>
                  )}
                </>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-1">
              {editingId !== item.id && (
                <button
                  onClick={() => setEditingId(item.id)}
                  className="rounded px-2 py-1 text-[11px] text-tealbrand hover:bg-tealbrand/10"
                >
                  Edit
                </button>
              )}
              <button
                onClick={() => remove(item.id)}
                aria-label={`Remove ${item.title}`}
                className="rounded p-1 text-slateMuted hover:bg-riskred-bg hover:text-riskred-text"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-4 flex flex-col gap-2 border-t border-charcoal/10 pt-4 sm:flex-row">
        <input
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="Add deliverable title..."
          className="flex-1 rounded-lg border border-charcoal/20 bg-paper/40 px-3 py-2 text-xs focus:border-tealbrand focus:outline-none"
        />
        <input
          value={newDesc}
          onChange={(e) => setNewDesc(e.target.value)}
          placeholder="Short description (optional)"
          className="flex-1 rounded-lg border border-charcoal/20 bg-paper/40 px-3 py-2 text-xs focus:border-tealbrand focus:outline-none"
        />
        <button
          onClick={addItem}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-charcoal px-4 py-2 text-xs font-medium text-paper hover:bg-tealbrand"
        >
          <Plus className="h-3.5 w-3.5" /> Add
        </button>
      </div>
    </section>
  );
}
