import { useState } from "react";
import { Link2, Search, ShieldCheck, ShieldAlert, RefreshCw, Loader2 } from "lucide-react";
import type { CustodyEntry } from "../api/client";
import { Badge } from "../components/ui/Badge";
import { EmptyState, LoadingSkeleton } from "../components/ui/States";
import { formatUtcTimestamp } from "../utils/format";

interface CustodyPageProps {
  activeCaseId: string;
  entries: CustodyEntry[];
  verifyResult: { valid: boolean; entry_count: number; reason: string | null } | null;
  loading: boolean;
  onVerifyChain: () => Promise<void>;
}

export function CustodyPage({
  activeCaseId,
  entries,
  verifyResult,
  loading,
  onVerifyChain,
}: CustodyPageProps) {
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  const filtered = entries.filter((e) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      e.actor.toLowerCase().includes(q) ||
      e.action.toLowerCase().includes(q) ||
      e.target_id.toLowerCase().includes(q) ||
      e.entry_id.toLowerCase().includes(q)
    );
  });

  const activeEntry =
    entries.find((e) => e.entry_id === selectedId) ?? filtered[0] ?? null;

  const handleVerify = async () => {
    setVerifying(true);
    try {
      await onVerifyChain();
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Chain of Custody
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Append-only forensic audit trail recording every evidence transfer, hash verification, and analyst action.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleVerify()}
          disabled={verifying || !activeCaseId}
          className="inline-flex min-h-[40px] items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] transition-colors hover:bg-[#27C7F5] disabled:opacity-50"
        >
          {verifying ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4" />
          )}
          Verify hash chain
        </button>
      </div>

      {/* Verification Status Banner */}
      <div
        className={`flex flex-col gap-2 rounded-[10px] border px-4 py-3 sm:flex-row sm:items-center sm:justify-between ${
          verifyResult?.valid === true
            ? "border-[#22C58B]/40 bg-[#0B2922]/60 text-[#7EE6BA]"
            : verifyResult?.valid === false
              ? "border-[#F05252]/40 bg-[#331116]/60 text-[#FCA5A5]"
              : "border-[#21334F] bg-[#101C32] text-[#94A8C5]"
        }`}
      >
        <div className="flex items-center gap-2.5 text-[13px] font-medium">
          {verifyResult?.valid === true ? (
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#22C58B]" />
          ) : verifyResult?.valid === false ? (
            <ShieldAlert className="h-4 w-4 shrink-0 text-[#F05252]" />
          ) : (
            <Link2 className="h-4 w-4 shrink-0 text-[#27C7F5]" />
          )}
          <span>
            {verifyResult?.valid === true
              ? `Read-only audit ledger verified · ${verifyResult.entry_count} entries`
              : verifyResult?.valid === false
                ? `Hash chain verification failed: ${verifyResult.reason ?? "Mismatch detected"}`
                : `Read-only audit ledger · ${entries.length} recorded entries (run verification to confirm)`}
          </span>
        </div>
        <span className="font-mono text-[11px] opacity-80">
          Historical records cannot be modified or removed.
        </span>
      </div>

      {/* Search */}
      <div className="flex flex-col gap-3 rounded-[10px] border border-[#21334F] bg-[#101C32] p-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by actor, action, or target ID..."
            className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-3 pl-9 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none"
          />
        </div>
        <span className="font-mono text-[12px] text-[#94A8C5]">
          {filtered.length} {filtered.length === 1 ? "entry" : "entries"}
        </span>
      </div>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Link2 className="h-5 w-5" />}
          title="No custody records"
          description="Custody entries are automatically appended when cases, evidence, or findings are created or verified."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Desktop Table */}
          <div className="hidden lg:block lg:col-span-2 rounded-[12px] border border-[#21334F] bg-[#101C32] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-[#21334F] bg-[#0A1426] text-[11px] font-semibold uppercase tracking-wider text-[#94A8C5]">
                    <th className="px-4 py-3">Timestamp (UTC)</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Target</th>
                    <th className="px-4 py-3 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {filtered.map((entry) => {
                    const isSelected = activeEntry?.entry_id === entry.entry_id;
                    return (
                      <tr
                        key={entry.entry_id}
                        onClick={() => setSelectedId(entry.entry_id)}
                        className={`cursor-pointer transition-colors duration-100 hover:bg-[#14243D]/70 ${
                          isSelected ? "bg-[#00315F]/30" : ""
                        }`}
                      >
                        <td className="px-4 py-3 font-mono text-[11px] text-[#F4F7FC] whitespace-nowrap">
                          {formatUtcTimestamp(entry.timestamp)}
                        </td>
                        <td className="px-4 py-3 text-[#F4F7FC]">{entry.actor}</td>
                        <td className="px-4 py-3 text-[#94A8C5]">{entry.action}</td>
                        <td className="px-4 py-3 font-mono text-[12px] text-[#27C7F5]">
                          {entry.target_id}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Badge
                            variant={
                              verifyResult?.valid === true
                                ? "verified"
                                : verifyResult?.valid === false
                                  ? "failed"
                                  : "neutral"
                            }
                          >
                            {verifyResult?.valid === true
                              ? "Verified"
                              : verifyResult?.valid === false
                                ? "Mismatch"
                                : "Recorded"}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Mobile Cards */}
          <div className="space-y-3 lg:hidden">
            {filtered.map((entry) => (
              <div
                key={entry.entry_id}
                onClick={() => setSelectedId(entry.entry_id)}
                className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[12px] text-[#27C7F5]">
                    {entry.target_id}
                  </span>
                  <Badge
                    variant={
                      verifyResult?.valid === true
                        ? "verified"
                        : verifyResult?.valid === false
                          ? "failed"
                          : "neutral"
                    }
                  >
                    {verifyResult?.valid === true ? "Verified" : "Recorded"}
                  </Badge>
                </div>
                <p className="mt-1.5 text-[14px] font-semibold text-[#F4F7FC]">
                  {entry.action}
                </p>
                <p className="mt-1 text-[12px] text-[#94A8C5]">
                  Actor: {entry.actor} · {formatUtcTimestamp(entry.timestamp)}
                </p>
              </div>
            ))}
          </div>

          {/* Audit Entry Inspector */}
          {activeEntry && (
            <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 space-y-4">
              <div>
                <span className="font-mono text-[12px] text-[#27C7F5]">
                  {activeEntry.entry_id}
                </span>
                <h2 className="mt-0.5 text-[16px] font-semibold text-[#F4F7FC]">
                  {activeEntry.action}
                </h2>
              </div>

              <div className="grid grid-cols-2 gap-3 text-[12px]">
                <div>
                  <p className="text-[#94A8C5]">Actor</p>
                  <p className="mt-0.5 font-medium text-[#F4F7FC]">
                    {activeEntry.actor}
                  </p>
                </div>
                <div>
                  <p className="text-[#94A8C5]">Timestamp (UTC)</p>
                  <p className="mt-0.5 font-mono text-[11px] text-[#F4F7FC]">
                    {formatUtcTimestamp(activeEntry.timestamp)}
                  </p>
                </div>
                <div>
                  <p className="text-[#94A8C5]">Target</p>
                  <p className="mt-0.5 font-mono text-[#27C7F5]">
                    {activeEntry.target_id}
                  </p>
                </div>
                <div>
                  <p className="text-[#94A8C5]">Case Ref</p>
                  <p className="mt-0.5 font-mono text-[#F4F7FC]">
                    {activeEntry.case_id}
                  </p>
                </div>
              </div>

              <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3">
                <p className="mb-1.5 text-[11px] font-medium text-[#94A8C5]">
                  Audit Metadata
                </p>
                <pre className="max-h-48 overflow-auto font-mono text-[11px] text-[#F4F7FC]/90 whitespace-pre-wrap break-all">
                  {JSON.stringify(activeEntry.details ?? {}, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
