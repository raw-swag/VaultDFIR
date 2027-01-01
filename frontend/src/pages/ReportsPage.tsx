import { Download, Printer, FileText } from "lucide-react";
import type {
  CaseItem,
  EvidenceItem,
  TimelineEvent,
  CustodyEntry,
  Finding,
} from "../api/client";
import { Badge } from "../components/ui/Badge";
import { EmptyState } from "../components/ui/States";
import { formatUtcTimestamp, shortHash } from "../utils/format";

interface ReportsPageProps {
  activeCase: CaseItem | null;
  evidence: EvidenceItem[];
  timeline: TimelineEvent[];
  custody: CustodyEntry[];
  findings: Finding[];
  username: string;
}

export function ReportsPage({
  activeCase,
  evidence,
  timeline,
  custody,
  findings,
  username,
}: ReportsPageProps) {
  if (!activeCase) {
    return (
      <EmptyState
        icon={<FileText className="h-5 w-5" />}
        title="No active case selected"
        description="Select a case from the top bar to generate an investigation report from real case data."
      />
    );
  }

  const handleExportJson = () => {
    const bundle = {
      generated_at_utc: new Date().toISOString(),
      generated_by: username,
      case: activeCase,
      evidence_inventory: evidence,
      timeline_summary: {
        total_events: timeline.length,
        events: timeline.slice(0, 100),
      },
      custody_summary: {
        total_entries: custody.length,
        entries: custody,
      },
      ai_findings: findings,
    };
    const blob = new Blob([JSON.stringify(bundle, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${activeCase.case_id}-report-bundle.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Investigation Reports
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Structured forensic documentation generated from verified case records and analyst-reviewed findings.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleExportJson}
            className="inline-flex min-h-[40px] items-center gap-2 rounded-[6px] border border-[#21334F] bg-[#101C32] px-3.5 py-2 text-[13px] font-medium text-[#F4F7FC] hover:bg-[#14243D]"
          >
            <Download className="h-4 w-4 text-[#27C7F5]" />
            Export JSON Bundle
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex min-h-[40px] items-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] hover:bg-[#27C7F5]"
          >
            <Printer className="h-4 w-4" />
            Print / Save PDF
          </button>
        </div>
      </div>

      {/* Report Document */}
      <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-5 sm:p-7 space-y-6">
        <div className="flex flex-col justify-between gap-3 border-b border-[#21334F] pb-5 sm:flex-row sm:items-start">
          <div>
            <span className="font-mono text-[12px] text-[#27C7F5]">
              REPORT-{activeCase.case_id}
            </span>
            <h2 className="mt-1 text-[20px] font-bold text-[#F4F7FC]">
              Forensic Examination Report: {activeCase.title}
            </h2>
            <p className="mt-1 text-[12px] text-[#94A8C5]">
              Prepared by {username} · Case Lead: {activeCase.created_by} · Created{" "}
              {formatUtcTimestamp(activeCase.created_at)}
            </p>
          </div>
          <Badge variant="info">Live Case Snapshot</Badge>
        </div>

        {/* 1. Case Overview */}
        <section className="space-y-3">
          <h3 className="text-[14px] font-semibold text-[#F4F7FC]">
            1. Investigation Summary
          </h3>
          <div className="grid grid-cols-2 gap-3 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-4 sm:grid-cols-4">
            <div>
              <p className="text-[11px] text-[#94A8C5]">Case ID</p>
              <p className="mt-0.5 font-mono text-[13px] text-[#27C7F5]">
                {activeCase.case_id}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-[#94A8C5]">Evidence Inventory</p>
              <p className="mt-0.5 font-mono text-[13px] text-[#F4F7FC]">
                {evidence.length} records
              </p>
            </div>
            <div>
              <p className="text-[11px] text-[#94A8C5]">Timeline Events</p>
              <p className="mt-0.5 font-mono text-[13px] text-[#F4F7FC]">
                {timeline.length} events
              </p>
            </div>
            <div>
              <p className="text-[11px] text-[#94A8C5]">Custody Entries</p>
              <p className="mt-0.5 font-mono text-[13px] text-[#F4F7FC]">
                {custody.length} records
              </p>
            </div>
          </div>
        </section>

        {/* 2. Evidence Inventory */}
        <section className="space-y-3">
          <h3 className="text-[14px] font-semibold text-[#F4F7FC]">
            2. Key Evidence Inventory
          </h3>
          {evidence.length === 0 ? (
            <p className="text-[13px] text-[#94A8C5]">
              No evidence records registered for this case.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-[8px] border border-[#21334F]">
              <table className="w-full text-left text-[12px]">
                <thead>
                  <tr className="border-b border-[#21334F] bg-[#0A1426] text-[11px] uppercase text-[#94A8C5]">
                    <th className="px-3 py-2">Evidence ID</th>
                    <th className="px-3 py-2">Artifact</th>
                    <th className="px-3 py-2">SHA-256</th>
                    <th className="px-3 py-2">Ingested (UTC)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {evidence.map((ev) => (
                    <tr key={ev.evidence_id}>
                      <td className="px-3 py-2 font-mono text-[#27C7F5]">
                        {ev.evidence_id}
                      </td>
                      <td className="px-3 py-2 text-[#F4F7FC]">{ev.filename}</td>
                      <td className="px-3 py-2 font-mono text-[#94A8C5]">
                        {shortHash(ev.sha256_hex)}
                      </td>
                      <td className="px-3 py-2 font-mono text-[#94A8C5]">
                        {formatUtcTimestamp(ev.ingested_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* 3. Recorded Findings */}
        <section className="space-y-3">
          <h3 className="text-[14px] font-semibold text-[#F4F7FC]">
            3. Recorded Findings (AI-Assisted & Analyst-Reviewed)
          </h3>
          {findings.length === 0 ? (
            <p className="text-[13px] text-[#94A8C5]">
              No AI findings recorded for this case.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {findings.map((f) => (
                <div
                  key={f.finding_id}
                  className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[12px] text-[#27C7F5]">
                      {f.finding_id}
                    </span>
                    <Badge
                      variant={
                        f.status === "verified"
                          ? "verified"
                          : f.status === "rejected"
                            ? "failed"
                            : "warning"
                      }
                    >
                      {f.status}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-[13px] font-semibold text-[#F4F7FC]">
                    {f.title}
                  </p>
                  <p className="mt-1 text-[12px] text-[#94A8C5]">{f.summary}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
