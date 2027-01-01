import { useState } from "react";
import { Search, Plus, FolderKanban, ArrowRight } from "lucide-react";
import type { CaseItem, CustodyEntry, EvidenceItem, TimelineEvent } from "../api/client";
import type { NavTab } from "../components/layout/AppShell";
import { Badge } from "../components/ui/Badge";
import { EmptyState, LoadingSkeleton } from "../components/ui/States";
import { formatUtcTimestamp } from "../utils/format";

interface CasesPageProps {
  cases: CaseItem[];
  activeCaseId: string;
  evidence: EvidenceItem[];
  timeline: TimelineEvent[];
  custody: CustodyEntry[];
  loading: boolean;
  onSelectCase: (caseId: string) => void;
  onOpenNewCase: () => void;
  onNavigate: (tab: NavTab) => void;
}

export function CasesPage({
  cases,
  activeCaseId,
  evidence,
  timeline,
  custody,
  loading,
  onSelectCase,
  onOpenNewCase,
  onNavigate,
}: CasesPageProps) {
  const [search, setSearch] = useState("");
  const [detailTab, setDetailTab] = useState<"overview" | "activity" | "metadata">("overview");

  const filtered = cases.filter((c) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      c.case_id.toLowerCase().includes(q) ||
      c.title.toLowerCase().includes(q) ||
      c.created_by.toLowerCase().includes(q)
    );
  });

  const selectedCase =
    cases.find((c) => c.case_id === activeCaseId) ?? filtered[0] ?? null;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Case Management
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Manage forensic investigations, assigned analysts, evidence counts, and case lifecycle metadata.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenNewCase}
          className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] transition-colors duration-100 hover:bg-[#27C7F5]"
        >
          <Plus className="h-4 w-4" />
          Create case
        </button>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col gap-3 rounded-[10px] border border-[#21334F] bg-[#101C32] p-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by Case ID, title, or investigator..."
            className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-3 pl-9 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none"
          />
        </div>
        <span className="font-mono text-[12px] text-[#94A8C5]">
          Showing {filtered.length} of {cases.length} cases
        </span>
      </div>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title="No matching cases"
          description={
            cases.length === 0
              ? "No forensic cases exist yet. Create a case to begin."
              : "No cases match your current search filter."
          }
          action={
            cases.length === 0 ? (
              <button
                type="button"
                onClick={onOpenNewCase}
                className="inline-flex items-center gap-1.5 rounded-[6px] bg-[#168BFA] px-3.5 py-2 text-[13px] font-semibold text-[#050B18]"
              >
                <Plus className="h-4 w-4" />
                Create case
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Desktop Table */}
          <div className="hidden lg:block lg:col-span-2 rounded-[12px] border border-[#21334F] bg-[#101C32] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-[#21334F] bg-[#0A1426] text-[11px] font-semibold uppercase tracking-wider text-[#94A8C5]">
                    <th className="px-4 py-3">Case ID</th>
                    <th className="px-4 py-3">Case Title</th>
                    <th className="px-4 py-3">Investigator</th>
                    <th className="px-4 py-3">Created (UTC)</th>
                    <th className="px-4 py-3 text-right">State</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {filtered.map((c) => {
                    const isSelected = c.case_id === activeCaseId;
                    return (
                      <tr
                        key={c.case_id}
                        onClick={() => onSelectCase(c.case_id)}
                        className={`cursor-pointer transition-colors duration-100 hover:bg-[#14243D]/70 ${
                          isSelected ? "bg-[#00315F]/30" : ""
                        }`}
                      >
                        <td className="px-4 py-3.5 font-mono text-[12px] text-[#27C7F5]">
                          {c.case_id}
                        </td>
                        <td className="px-4 py-3.5 font-medium text-[#F4F7FC]">
                          {c.title}
                        </td>
                        <td className="px-4 py-3.5 text-[#94A8C5]">{c.created_by}</td>
                        <td className="px-4 py-3.5 font-mono text-[11px] text-[#94A8C5]">
                          {formatUtcTimestamp(c.created_at)}
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <Badge variant={isSelected ? "info" : "neutral"}>
                            {isSelected ? "Active" : "Open"}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Mobile Card List */}
          <div className="space-y-3 lg:hidden">
            {filtered.map((c) => {
              const isSelected = c.case_id === activeCaseId;
              return (
                <button
                  key={c.case_id}
                  type="button"
                  onClick={() => onSelectCase(c.case_id)}
                  className={`w-full rounded-[12px] border p-4 text-left transition-colors duration-100 ${
                    isSelected
                      ? "border-[#168BFA] bg-[#00315F]/30"
                      : "border-[#21334F] bg-[#101C32]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[12px] text-[#27C7F5]">
                      {c.case_id}
                    </span>
                    <Badge variant={isSelected ? "info" : "neutral"}>
                      {isSelected ? "Active" : "Open"}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-[15px] font-semibold text-[#F4F7FC]">
                    {c.title}
                  </p>
                  <p className="mt-1 text-[12px] text-[#94A8C5]">
                    Lead: {c.created_by} · {formatUtcTimestamp(c.created_at)}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Case Detail Panel */}
          {selectedCase && (
            <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[12px] text-[#27C7F5]">
                      {selectedCase.case_id}
                    </span>
                    <Badge variant="info">Active</Badge>
                  </div>
                  <h2 className="mt-1 text-[16px] font-semibold text-[#F4F7FC]">
                    {selectedCase.title}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate("evidence")}
                  className="inline-flex items-center gap-1 rounded-[6px] border border-[#21334F] bg-[#14243D] px-2.5 py-1.5 text-[12px] font-medium text-[#F4F7FC] hover:border-[#168BFA]"
                >
                  Inspect vault
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>

              {/* Tabs */}
              <div className="mt-4 flex gap-4 border-b border-[#21334F]">
                {(["overview", "activity", "metadata"] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setDetailTab(t)}
                    className={`border-b-2 pb-2 text-[12px] font-medium capitalize transition-colors ${
                      detailTab === t
                        ? "border-[#168BFA] text-[#F4F7FC]"
                        : "border-transparent text-[#94A8C5] hover:text-[#F4F7FC]"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>

              {detailTab === "overview" && (
                <div className="mt-4 space-y-4">
                  <div className="grid grid-cols-2 gap-3 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3">
                    <div>
                      <p className="text-[11px] text-[#94A8C5]">Lead investigator</p>
                      <p className="mt-0.5 text-[13px] font-medium text-[#F4F7FC]">
                        {selectedCase.created_by}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[#94A8C5]">Created (UTC)</p>
                      <p className="mt-0.5 font-mono text-[11px] text-[#F4F7FC]">
                        {formatUtcTimestamp(selectedCase.created_at)}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[#94A8C5]">Evidence records</p>
                      <p className="mt-0.5 font-mono text-[13px] font-semibold text-[#F4F7FC]">
                        {evidence.length}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[#94A8C5]">Timeline events</p>
                      <p className="mt-0.5 font-mono text-[13px] font-semibold text-[#F4F7FC]">
                        {timeline.length}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {detailTab === "activity" && (
                <div className="mt-4 space-y-2">
                  {custody.length === 0 ? (
                    <p className="text-[12px] text-[#94A8C5]">
                      No custody activity recorded for this case.
                    </p>
                  ) : (
                    custody.slice(0, 5).map((entry) => (
                      <div
                        key={entry.entry_id}
                        className="rounded-[6px] border border-[#21334F] bg-[#0A1426] p-2.5 text-[12px]"
                      >
                        <p className="font-medium text-[#F4F7FC]">
                          {entry.action} · {entry.actor}
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#94A8C5]">
                          {formatUtcTimestamp(entry.timestamp)}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              )}

              {detailTab === "metadata" && (
                <div className="mt-4 space-y-2 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3 font-mono text-[11px] text-[#94A8C5]">
                  <p>Case ID: {selectedCase.case_id}</p>
                  <p>Created By: {selectedCase.created_by}</p>
                  <p>Created At: {selectedCase.created_at}</p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
