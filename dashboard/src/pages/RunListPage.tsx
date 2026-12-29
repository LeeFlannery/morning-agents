import { useState } from "react";
import { useNavigate } from "@tanstack/react-router";
import { useRunManifest } from "../api";
import { SeverityBar } from "../components/SeverityBar";
import { countOf, fmtDuration } from "../utils";
import type { RunManifestEntry } from "../schemas";

export function RunListPage() {
  const { data: runs, isLoading, error } = useRunManifest();
  const navigate = useNavigate();
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const toggleSelect = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else if (next.size < 2) {
        next.add(id);
      }
      return next;
    });
  };

  const handleCompare = () => {
    // IDs sort by date, so the older run is always the baseline
    const [a, b] = [...selected].sort();
    navigate({ to: "/diff", search: { a, b } });
  };

  if (isLoading) {
    return (
      <div
        className="flex items-center justify-center py-24 text-sm"
        style={{ color: "var(--color-text-muted)", fontFamily: "var(--font-mono)" }}
      >
        loading runs...
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="py-24 text-center text-sm"
        style={{ color: "var(--color-error)" }}
      >
        Failed to load runs: {String(error)}
      </div>
    );
  }

  if (!runs || runs.length === 0) {
    return (
      <div className="py-24 text-center">
        <div
          className="text-sm mb-3"
          style={{ color: "var(--color-text-muted)" }}
        >
          No briefing runs found.
        </div>
        <div
          className="text-xs"
          style={{
            fontFamily: "var(--font-mono)",
            color: "var(--color-text-muted)",
          }}
        >
          Run{" "}
          <code
            className="px-1.5 py-0.5 rounded"
            style={{
              background: "var(--color-surface-2)",
              color: "var(--color-text-secondary)",
            }}
          >
            morning-agents
          </code>{" "}
          to generate your first briefing.
        </div>
      </div>
    );
  }

  // Check if any run has cross-references
  const hasXrefs = runs.some((r) => r.cross_reference_count > 0);

  return (
    <div>
      {/* Page header */}
      <div className="flex items-center justify-between mb-5">
        <div>
          <h1
            className="text-lg font-semibold m-0"
            style={{ color: "var(--color-text-primary)" }}
          >
            Briefing History
          </h1>
          <p
            className="text-xs mt-0.5"
            style={{ color: "var(--color-text-muted)", fontFamily: "var(--font-mono)" }}
          >
            {countOf(runs.length, "run")}
          </p>
        </div>

        {selected.size === 2 && (
          <button
            onClick={handleCompare}
            className="flex items-center gap-2 px-4 py-2 rounded text-sm font-medium transition-colors"
            style={{
              background: "var(--color-accent)",
              color: "#fff",
              border: "none",
              cursor: "pointer",
            }}
          >
            Compare selected →
          </button>
        )}
        {selected.size === 1 && (
          <p
            className="text-xs"
            style={{ color: "var(--color-text-muted)" }}
          >
            Select one more to compare
          </p>
        )}
      </div>

      {/* Table */}
      <div
        className="rounded-lg overflow-x-auto"
        style={{ border: "1px solid var(--color-border)" }}
      >
        <table className="w-full border-collapse whitespace-nowrap">
          <thead>
            <tr
              style={{
                background: "var(--color-surface)",
                borderBottom: "1px solid var(--color-border)",
              }}
            >
              <th className="w-8 px-4 py-3" />
              <th
                className="text-left px-4 py-3 text-xs font-medium"
                style={{
                  color: "var(--color-text-muted)",
                  fontFamily: "var(--font-mono)",
                  letterSpacing: "0.05em",
                }}
              >
                RUN ID
              </th>
              <th
                className="text-left px-4 py-3 text-xs font-medium"
                style={{
                  color: "var(--color-text-muted)",
                  fontFamily: "var(--font-mono)",
                  letterSpacing: "0.05em",
                }}
              >
                AGENTS
              </th>
              <th
                className="text-left px-4 py-3 text-xs font-medium"
                style={{
                  color: "var(--color-text-muted)",
                  fontFamily: "var(--font-mono)",
                  letterSpacing: "0.05em",
                }}
              >
                FINDINGS
              </th>
              {hasXrefs && (
                <th
                  className="text-left px-4 py-3 text-xs font-medium"
                  style={{
                    color: "var(--color-text-muted)",
                    fontFamily: "var(--font-mono)",
                    letterSpacing: "0.05em",
                  }}
                >
                  X-REFS
                </th>
              )}
              <th
                className="text-right px-4 py-3 text-xs font-medium"
                style={{
                  color: "var(--color-text-muted)",
                  fontFamily: "var(--font-mono)",
                  letterSpacing: "0.05em",
                }}
              >
                DURATION
              </th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run: RunManifestEntry, i: number) => {
              const isSelected = selected.has(run.id);
              const hasFailed = run.agents_failed > 0;

              return (
                <tr
                  key={run.id}
                  onClick={() => {
                    // Dragging to copy the ID also ends in a click
                    if (window.getSelection()?.toString()) return;
                    navigate({ to: "/run/$runId", params: { runId: run.id } });
                  }}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && e.target === e.currentTarget) e.currentTarget.click();
                  }}
                  className="cursor-pointer transition-colors"
                  style={{
                    background: isSelected
                      ? "var(--color-accent-dim)"
                      : i % 2 === 0
                      ? "var(--color-surface)"
                      : "transparent",
                    borderTop: "1px solid var(--color-border-subtle)",
                  }}
                  onMouseEnter={(e) => {
                    if (!isSelected)
                      (e.currentTarget as HTMLElement).style.background =
                        "var(--color-hover)";
                  }}
                  onMouseLeave={(e) => {
                    if (!isSelected)
                      (e.currentTarget as HTMLElement).style.background =
                        i % 2 === 0
                          ? "var(--color-surface)"
                          : "transparent";
                  }}
                >
                  {/* Checkbox */}
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      aria-label={`Compare ${run.id}`}
                      className="block w-4 h-4 cursor-pointer"
                      style={{ accentColor: "var(--color-accent)", colorScheme: "dark" }}
                      checked={isSelected}
                      disabled={!isSelected && selected.size === 2}
                      onChange={() => toggleSelect(run.id)}
                    />
                  </td>

                  {/* Run ID, which holds the UTC date and time */}
                  <td className="px-4 py-3">
                    <span
                      className="text-xs"
                      style={{
                        fontFamily: "var(--font-mono)",
                        color: "var(--color-text-secondary)",
                      }}
                    >
                      {run.id}
                    </span>
                  </td>

                  {/* Agents */}
                  <td className="px-4 py-3">
                    <span
                      className="text-xs"
                      style={{
                        fontFamily: "var(--font-mono)",
                        color: hasFailed ? "var(--color-error)" : "var(--color-text-secondary)",
                      }}
                    >
                      {run.agents_succeeded}/{run.agents_run}
                      {run.agents_partial > 0 && (
                        <span className="ml-2" style={{ color: "var(--color-partial)" }}>
                          {run.agents_partial} partial
                        </span>
                      )}
                      {hasFailed && (
                        <span
                          className="ml-2"
                          style={{ color: "var(--color-error)" }}
                        >
                          {run.agents_failed} failed
                        </span>
                      )}
                    </span>
                  </td>

                  {/* Findings */}
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <span
                        className="text-xs"
                        style={{
                          fontFamily: "var(--font-mono)",
                          color: "var(--color-text-secondary)",
                        }}
                      >
                        {run.total_findings}
                      </span>
                      <SeverityBar bySeverity={run.by_severity} />
                    </div>
                  </td>

                  {/* X-refs */}
                  {hasXrefs && (
                    <td className="px-4 py-3">
                      <span
                        className="text-xs"
                        style={{
                          fontFamily: "var(--font-mono)",
                          color:
                            run.cross_reference_count > 0
                              ? "var(--color-accent)"
                              : "var(--color-text-muted)",
                        }}
                      >
                        {run.cross_reference_count > 0
                          ? run.cross_reference_count
                          : "—"}
                      </span>
                    </td>
                  )}

                  {/* Duration */}
                  <td className="px-4 py-3 text-right">
                    <span
                      className="text-xs"
                      style={{
                        fontFamily: "var(--font-mono)",
                        color: "var(--color-text-muted)",
                      }}
                    >
                      {fmtDuration(run.duration_ms)}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {selected.size > 0 && selected.size < 2 && (
        <p
          className="mt-3 text-xs text-center"
          style={{ color: "var(--color-text-muted)" }}
        >
          Select 2 runs to enable comparison
        </p>
      )}
    </div>
  );
}
