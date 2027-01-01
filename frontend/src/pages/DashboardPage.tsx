import {
  FolderKanban,
  ShieldCheck,
  Activity,
  Link2,
  Bot,
  Plus,
  Upload,
  FileText,
  ArrowRight,
} from "lucide-react";
import type {
  CaseItem,
  EvidenceItem,
  TimelineEvent,
  CustodyEntry,
  Finding,
} from "../api/client";
import type { NavTab } from "../components/layout/AppShell";
import { Badge } from "../components/ui/Badge";
import { EmptyState, LoadingSkeleton } from "../components/ui/States";
import {
  formatBytes,
  formatUtcShort,
  formatUtcTimestamp,
  shortHash,
} from "../utils/format";

interface DashboardPageProps {
  cases: CaseItem[];
  activeCaseId: string;
  evidence: EvidenceItem[];
  timeline: TimelineEvent[];
  custody: CustodyEntry[];
  findings: Finding[];
  custodyValid: boolean | null;
  loading: boolean;
  onSelectCase: (caseId: string) => void;
  onNavigate: (tab: NavTab) => void;
  onOpenNewCase: () => void;
}

export function DashboardPage({
  cases,
  activeCaseId,
  evidence,
  timeline,
  custody,
  findings,
  custodyValid,
  loading,
  onSelectCase,
  onNavigate,
  onOpenNewCase,
}: DashboardPageProps) {
  const verifiedFindings = findings.filter((f) => f.status === "verified").length;

  // Compute 8-bucket timeline density from real timeline events
  const buckets = Array.from({ length: 8 }, () => 0);
  if (timeline.length > 0) {
    const times = timeline
      .map((e) => new Date(e.timestamp).getTime())
      .filter((t) => !Number.isNaN(t));
    if (times.length > 0) {
      const minT = Math.min(...times);
      const maxT = Math.max(...times);
      const span = Math.max(1, maxT - minT);
      for (const t of times) {
        const idx = Math.min(7, Math.floor(((t - minT) / span) * 8));
        buckets[idx]++;
      }
    }
  }
  const maxBucket = Math.max(1, ...buckets);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Investigation Dashboard
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Operational overview across active forensic cases, vault integrity, and correlated timeline telemetry.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => onNavigate("evidence")}
            className="inline-flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-[6px] border border-[#21334F] bg-[#101C32] px-3.5 py-2 text-[13px] font-medium text-[#F4F7FC] transition-colors duration-100 hover:bg-[#14243D] sm:flex-none"
          >
            <Upload className="h-4 w-4 text-[#27C7F5]" />
            Ingest evidence
          </button>
          <button
            type="button"
            onClick={onOpenNewCase}
            className="inline-flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-3.5 py-2 text-[13px] font-semibold text-[#050B18] transition-colors duration-100 hover:bg-[#27C7F5] sm:flex-none"
          >
            <Plus className="h-4 w-4" />
            New case
          </button>
        </div>
      </div>

      {/* 5 KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 lg:gap-4">
        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="flex items-center justify-between text-[12px] font-medium text-[#94A8C5]">
            <span>Total cases</span>
            <FolderKanban className="h-4 w-4 text-[#27C7F5]" />
          </div>
          <p className="mt-2 text-[26px] font-bold tabular-nums text-[#F4F7FC]">
            {cases.length}
          </p>
          <p className="mt-1 text-[11px] text-[#94A8C5]">
            {activeCaseId ? `Active: ${activeCaseId}` : "No case selected"}
          </p>
        </div>

        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="flex items-center justify-between text-[12px] font-medium text-[#94A8C5]">
            <span>Evidence records</span>
            <ShieldCheck className="h-4 w-4 text-[#22C58B]" />
          </div>
          <p className="mt-2 text-[26px] font-bold tabular-nums text-[#F4F7FC]">
            {evidence.length}
          </p>
          <p className="mt-1 text-[11px] text-[#94A8C5]">
            In active case vault
          </p>
        </div>

        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="flex items-center justify-between text-[12px] font-medium text-[#94A8C5]">
            <span>Timeline events</span>
            <Activity className="h-4 w-4 text-[#27C7F5]" />
          </div>
          <p className="mt-2 text-[26px] font-bold tabular-nums text-[#F4F7FC]">
            {timeline.length}
          </p>
          <p className="mt-1 text-[11px] text-[#94A8C5]">
            Parsed & normalized
          </p>
        </div>

        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="flex items-center justify-between text-[12px] font-medium text-[#94A8C5]">
            <span>Custody records</span>
            <Link2 className="h-4 w-4 text-[#22C58B]" />
          </div>
          <p className="mt-2 text-[26px] font-bold tabular-nums text-[#F4F7FC]">
            {custody.length}
          </p>
          <p className="mt-1 text-[11px] text-[#94A8C5]">
            {custodyValid === true
              ? "Hash-chain verified"
              : custodyValid === false
                ? "Verification failed"
                : "Not yet verified"}
          </p>
        </div>

        <div className="col-span-2 rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 sm:col-span-1">
          <div className="flex items-center justify-between text-[12px] font-medium text-[#94A8C5]">
            <span>AI findings</span>
            <Bot className="h-4 w-4 text-[#27C7F5]" />
          </div>
          <p className="mt-2 text-[26px] font-bold tabular-nums text-[#F4F7FC]">
            {findings.length}
          </p>
          <p className="mt-1 text-[11px] text-[#94A8C5]">
            {verifiedFindings} verified by analyst
          </p>
        </div>
      </div>

      {/* Main Grid: Active Cases + Timeline Overview */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Active Cases */}
        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-[15px] font-semibold text-[#F4F7FC]">
                Active cases
              </h2>
              <p className="text-[12px] text-[#94A8C5]">
                Select a case to synchronize vault, timeline, and AI context.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("cases")}
              className="inline-flex items-center gap-1 text-[12px] font-medium text-[#27C7F5] hover:underline"
            >
              View all cases
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {loading ? (
            <LoadingSkeleton rows={3} />
          ) : cases.length === 0 ? (
            <EmptyState
              title="No forensic cases"
              description="Create your first case to begin ingesting evidence and building a timeline."
              action={
                <button
                  type="button"
                  onClick={onOpenNewCase}
                  className="inline-flex items-center gap-1.5 rounded-[6px] bg-[#168BFA] px-3 py-1.5 text-[12px] font-semibold text-[#050B18]"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Create case
                </button>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-[#21334F] text-[11px] font-semibold uppercase tracking-wider text-[#94A8C5]">
                    <th className="py-2.5 pr-3">Case ID</th>
                    <th className="py-2.5 pr-3">Title</th>
                    <th className="hidden py-2.5 pr-3 sm:table-cell">Lead</th>
                    <th className="hidden py-2.5 pr-3 md:table-cell">Created</th>
                    <th className="py-2.5 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {cases.slice(0, 5).map((c) => {
                    const isSelected = c.case_id === activeCaseId;
                    return (
                      <tr
                        key={c.case_id}
                        onClick={() => onSelectCase(c.case_id)}
                        className={`cursor-pointer transition-colors duration-100 hover:bg-[#14243D]/70 ${
                          isSelected ? "bg-[#00315F]/30" : ""
                        }`}
                      >
                        <td className="py-3 pr-3 font-mono text-[12px] text-[#27C7F5]">
                          {c.case_id}
                        </td>
                        <td className="py-3 pr-3 font-medium text-[#F4F7FC]">
                          {c.title}
                        </td>
                        <td className="hidden py-3 pr-3 text-[#94A8C5] sm:table-cell">
                          {c.created_by}
                        </td>
                        <td className="hidden py-3 pr-3 font-mono text-[11px] text-[#94A8C5] md:table-cell">
                          {formatUtcTimestamp(c.created_at)}
                        </td>
                        <td className="py-3 text-right">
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
          )}
        </div>

        {/* Timeline Overview + Quick Actions */}
        <div className="flex flex-col justify-between rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div>
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-[15px] font-semibold text-[#F4F7FC]">
                  Timeline overview
                </h2>
                <p className="text-[12px] text-[#94A8C5]">
                  Event density · {activeCaseId || "No case"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate("timeline")}
                className="text-[12px] font-medium text-[#27C7F5] hover:underline"
              >
                Inspect
              </button>
            </div>

            {timeline.length === 0 ? (
              <div className="my-6 rounded-[8px] border border-dashed border-[#21334F] bg-[#0A1426] p-6 text-center text-[12px] text-[#94A8C5]">
                No parsed timeline events in this case yet.
              </div>
            ) : (
              <div className="my-5 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-4">
                <div className="flex h-28 items-end gap-2">
                  {buckets.map((count, idx) => {
                    const pct = Math.max(12, Math.round((count / maxBucket) * 100));
                    const isPeak = count === maxBucket && count > 0;
                    return (
                      <div
                        key={idx}
                        className="flex flex-1 flex-col items-center gap-1"
                        title={`${count} events`}
                      >
                        <div
                          style={{ height: `${pct}%` }}
                          className={`w-full rounded-t-[4px] ${
                            isPeak ? "bg-[#F05252]" : "bg-[#168BFA]/70"
                          }`}
                        />
                      </div>
                    );
                  })}
                </div>
                <div className="mt-2 flex items-center justify-between font-mono text-[10px] text-[#94A8C5]">
                  <span>Start</span>
                  <span>{timeline.length} total events</span>
                  <span>Latest</span>
                </div>
              </div>
            )}
          </div>

          <div>
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#94A8C5]">
              Quick actions
            </p>
            <div className="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => onNavigate("ai")}
                className="flex min-h-[42px] items-center justify-center gap-2 rounded-[6px] border border-[#21334F] bg-[#14243D] px-3 py-2 text-[12px] font-medium text-[#F4F7FC] transition-colors duration-100 hover:border-[#168BFA]"
              >
                <Bot className="h-4 w-4 text-[#27C7F5]" />
                Ask AI Analyst
              </button>
              <button
                type="button"
                onClick={() => onNavigate("reports")}
                className="flex min-h-[42px] items-center justify-center gap-2 rounded-[6px] border border-[#21334F] bg-[#14243D] px-3 py-2 text-[12px] font-medium text-[#F4F7FC] transition-colors duration-100 hover:border-[#168BFA]"
              >
                <FileText className="h-4 w-4 text-[#27C7F5]" />
                Draft Report
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Recent Evidence + Recent Investigation Activity */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-[15px] font-semibold text-[#F4F7FC]">
              Recent evidence activity
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("evidence")}
              className="text-[12px] font-medium text-[#27C7F5] hover:underline"
            >
              Open Vault
            </button>
          </div>
          {evidence.length === 0 ? (
            <p className="py-6 text-center text-[13px] text-[#94A8C5]">
              No evidence records ingested for {activeCaseId || "this case"}.
            </p>
          ) : (
            <div className="divide-y divide-[#21334F]/60">
              {evidence.slice(0, 4).map((ev) => (
                <div
                  key={ev.evidence_id}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[13px] font-medium text-[#F4F7FC]">
                      {ev.filename}{" "}
                      <span className="font-mono text-[11px] text-[#94A8C5]">
                        ({ev.evidence_id})
                      </span>
                    </p>
                    <p className="truncate font-mono text-[11px] text-[#94A8C5]">
                      sha256: {shortHash(ev.sha256_hex)} · {formatBytes(ev.size_bytes)}
                    </p>
                  </div>
                  <Badge variant="info">Ingested</Badge>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-[15px] font-semibold text-[#F4F7FC]">
              Recent investigation activity
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("custody")}
              className="text-[12px] font-medium text-[#27C7F5] hover:underline"
            >
              Audit Trail
            </button>
          </div>
          {custody.length === 0 ? (
            <p className="py-6 text-center text-[13px] text-[#94A8C5]">
              No chain-of-custody entries recorded yet.
            </p>
          ) : (
            <div className="divide-y divide-[#21334F]/60">
              {custody.slice(0, 4).map((entry) => (
                <div
                  key={entry.entry_id}
                  className="flex items-start justify-between gap-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[13px] font-medium text-[#F4F7FC]">
                      {entry.actor} · {entry.action}
                    </p>
                    <p className="truncate font-mono text-[11px] text-[#94A8C5]">
                      Target: {entry.target_id}
                    </p>
                  </div>
                  <span className="shrink-0 font-mono text-[11px] text-[#94A8C5]">
                    {formatUtcShort(entry.timestamp)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
