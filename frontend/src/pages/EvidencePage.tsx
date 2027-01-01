import React, { useRef, useState } from "react";
import {
  Upload,
  ShieldCheck,
  Search,
  Copy,
  RefreshCw,
  Play,
  FileCheck2,
  Loader2,
} from "lucide-react";
import type { EvidenceItem, VerifyResult, ParseResult } from "../api/client";
import type { NavTab } from "../components/layout/AppShell";
import { Badge } from "../components/ui/Badge";
import { EmptyState, LoadingSkeleton } from "../components/ui/States";
import { formatBytes, formatUtcTimestamp, shortHash } from "../utils/format";

interface EvidencePageProps {
  activeCaseId: string;
  evidence: EvidenceItem[];
  loading: boolean;
  onIngest: (
    filename: string,
    contentB64: string,
    expectedSha256: string,
  ) => Promise<void>;
  onVerify: (evidenceId: string) => Promise<VerifyResult>;
  onParse: (evidenceId: string) => Promise<ParseResult>;
  onNavigate: (tab: NavTab) => void;
  onNotify: (type: "success" | "error" | "info", message: string) => void;
}

async function computeSha256Hex(buffer: ArrayBuffer): Promise<string> {
  const hashBuffer = await crypto.subtle.digest("SHA-256", buffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
}

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

export function EvidencePage({
  activeCaseId,
  evidence,
  loading,
  onIngest,
  onVerify,
  onParse,
  onNavigate,
  onNotify,
}: EvidencePageProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [ingesting, setIngesting] = useState(false);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [parsingId, setParsingId] = useState<string | null>(null);
  const [verifyMap, setVerifyMap] = useState<Record<string, VerifyResult>>({});
  const [parseMap, setParseMap] = useState<Record<string, ParseResult>>({});
  const [dragOver, setDragOver] = useState(false);

  const filtered = evidence.filter((ev) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      ev.evidence_id.toLowerCase().includes(q) ||
      ev.filename.toLowerCase().includes(q) ||
      ev.sha256_hex.toLowerCase().includes(q)
    );
  });

  const selectedEvidence =
    evidence.find((e) => e.evidence_id === selectedId) ?? filtered[0] ?? null;

  const handleFile = async (file: File) => {
    if (!activeCaseId) {
      onNotify("error", "Select or create a case before ingesting evidence.");
      return;
    }
    setIngesting(true);
    try {
      const buffer = await file.arrayBuffer();
      const sha256 = await computeSha256Hex(buffer);
      const b64 = arrayBufferToBase64(buffer);
      await onIngest(file.name, b64, sha256);
    } catch (err) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Evidence ingestion failed.",
      );
    } finally {
      setIngesting(false);
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) void handleFile(file);
    e.target.value = "";
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void handleFile(file);
  };

  const handleVerify = async (evidenceId: string) => {
    setVerifyingId(evidenceId);
    try {
      const res = await onVerify(evidenceId);
      setVerifyMap((prev) => ({ ...prev, [evidenceId]: res }));
    } finally {
      setVerifyingId(null);
    }
  };

  const handleParse = async (evidenceId: string) => {
    setParsingId(evidenceId);
    try {
      const res = await onParse(evidenceId);
      setParseMap((prev) => ({ ...prev, [evidenceId]: res }));
    } finally {
      setParsingId(null);
    }
  };

  const copyHash = async (hex: string) => {
    try {
      await navigator.clipboard.writeText(hex);
      onNotify("info", "SHA-256 digest copied to clipboard.");
    } catch {
      onNotify("error", "Unable to copy to clipboard.");
    }
  };

  const getStatusBadge = (evId: string) => {
    if (verifyingId === evId || parsingId === evId) {
      return <Badge variant="processing">Processing</Badge>;
    }
    const v = verifyMap[evId];
    if (v) {
      return v.passed ? (
        <Badge variant="verified">Verified</Badge>
      ) : (
        <Badge variant="failed">Verification failed</Badge>
      );
    }
    return <Badge variant="pending">Pending verification</Badge>;
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Evidence & Write-Once Vault
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Ingest digital artifacts, inspect SHA-256 digests, and monitor backend integrity verification.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={ingesting || !activeCaseId}
            className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] transition-colors duration-100 hover:bg-[#27C7F5] disabled:opacity-50"
          >
            {ingesting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            {ingesting ? "Ingesting..." : "Select evidence file"}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={handleFileInput}
          />
        </div>
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-between gap-4 rounded-[12px] border border-dashed p-5 transition-colors sm:flex-row ${
          dragOver
            ? "border-[#27C7F5] bg-[#00315F]/40"
            : "border-[#21334F] bg-[#101C32]"
        }`}
      >
        <div className="flex items-center gap-3.5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[8px] border border-[#168BFA]/40 bg-[#00315F] text-[#27C7F5]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <p className="text-[14px] font-semibold text-[#F4F7FC]">
              Drop disk images, memory dumps, EVTX, or PCAPNG files here
            </p>
            <p className="text-[12px] text-[#94A8C5]">
              SHA-256 digest is computed client-side prior to vault registration. Verification status reflects backend confirmation.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={ingesting || !activeCaseId}
          className="shrink-0 rounded-[6px] border border-[#21334F] bg-[#14243D] px-3.5 py-2 text-[12px] font-medium text-[#F4F7FC] hover:border-[#168BFA] disabled:opacity-50"
        >
          Browse files
        </button>
      </div>

      {/* Search Bar */}
      <div className="flex flex-col gap-3 rounded-[10px] border border-[#21334F] bg-[#101C32] p-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search Evidence ID, filename, or SHA-256..."
            className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-3 pl-9 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none"
          />
        </div>
        <span className="font-mono text-[12px] text-[#94A8C5]">
          {filtered.length} {filtered.length === 1 ? "artifact" : "artifacts"}
        </span>
      </div>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<FileCheck2 className="h-5 w-5" />}
          title="No evidence records"
          description={
            activeCaseId
              ? "Ingest an evidence file above to register it in the write-once vault."
              : "Select an active case first."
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
                    <th className="px-4 py-3">Evidence ID</th>
                    <th className="px-4 py-3">Artifact</th>
                    <th className="px-4 py-3">SHA-256</th>
                    <th className="px-4 py-3">Size</th>
                    <th className="px-4 py-3 text-right">Integrity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {filtered.map((ev) => {
                    const isSelected = selectedEvidence?.evidence_id === ev.evidence_id;
                    return (
                      <tr
                        key={ev.evidence_id}
                        onClick={() => setSelectedId(ev.evidence_id)}
                        className={`cursor-pointer transition-colors duration-100 hover:bg-[#14243D]/70 ${
                          isSelected ? "bg-[#00315F]/30" : ""
                        }`}
                      >
                        <td className="px-4 py-3.5 font-mono text-[12px] text-[#27C7F5]">
                          {ev.evidence_id}
                        </td>
                        <td className="px-4 py-3.5 font-medium text-[#F4F7FC]">
                          {ev.filename}
                        </td>
                        <td className="px-4 py-3.5 font-mono text-[11px] text-[#94A8C5]">
                          {shortHash(ev.sha256_hex)}
                        </td>
                        <td className="px-4 py-3.5 tabular-nums text-[#94A8C5]">
                          {formatBytes(ev.size_bytes)}
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          {getStatusBadge(ev.evidence_id)}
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
            {filtered.map((ev) => (
              <div
                key={ev.evidence_id}
                onClick={() => setSelectedId(ev.evidence_id)}
                className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[12px] text-[#27C7F5]">
                    {ev.evidence_id}
                  </span>
                  {getStatusBadge(ev.evidence_id)}
                </div>
                <p className="mt-1.5 text-[15px] font-semibold text-[#F4F7FC]">
                  {ev.filename}
                </p>
                <p className="mt-1 text-[12px] text-[#94A8C5]">
                  {formatBytes(ev.size_bytes)} · {formatUtcTimestamp(ev.ingested_at)}
                </p>
                <div className="mt-3 flex items-center justify-between rounded-[6px] border border-[#21334F] bg-[#050B18] px-2.5 py-1.5 font-mono text-[11px] text-[#94A8C5]">
                  <span className="truncate">sha256: {shortHash(ev.sha256_hex)}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void copyHash(ev.sha256_hex);
                    }}
                    className="ml-2 shrink-0 text-[#27C7F5]"
                  >
                    Copy
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Evidence Detail Inspector */}
          {selectedEvidence && (
            <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <span className="font-mono text-[12px] text-[#27C7F5]">
                    {selectedEvidence.evidence_id}
                  </span>
                  <h2 className="mt-0.5 truncate text-[16px] font-semibold text-[#F4F7FC]">
                    {selectedEvidence.filename}
                  </h2>
                </div>
                {getStatusBadge(selectedEvidence.evidence_id)}
              </div>

              <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium text-[#94A8C5]">
                    SHA-256 Digest
                  </span>
                  <button
                    type="button"
                    onClick={() => void copyHash(selectedEvidence.sha256_hex)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-[#27C7F5] hover:underline"
                  >
                    <Copy className="h-3 w-3" />
                    Copy hash
                  </button>
                </div>
                <p className="mt-1.5 break-all font-mono text-[11px] text-[#F4F7FC]">
                  {selectedEvidence.sha256_hex}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3 text-[12px]">
                <div>
                  <p className="text-[#94A8C5]">Associated case</p>
                  <p className="mt-0.5 font-mono text-[#F4F7FC]">
                    {selectedEvidence.case_id}
                  </p>
                </div>
                <div>
                  <p className="text-[#94A8C5]">File size</p>
                  <p className="mt-0.5 font-mono text-[#F4F7FC]">
                    {selectedEvidence.size_bytes.toLocaleString()} B
                  </p>
                </div>
                <div className="col-span-2">
                  <p className="text-[#94A8C5]">Ingested (UTC)</p>
                  <p className="mt-0.5 font-mono text-[#F4F7FC]">
                    {formatUtcTimestamp(selectedEvidence.ingested_at)}
                  </p>
                </div>
              </div>

              {parseMap[selectedEvidence.evidence_id] && (
                <div className="rounded-[8px] border border-[#22C58B]/30 bg-[#0B2922]/60 p-3 text-[12px] text-[#7EE6BA]">
                  Parsed {parseMap[selectedEvidence.evidence_id].event_count} events (
                  {parseMap[selectedEvidence.evidence_id].record_count} records).
                </div>
              )}

              <div className="space-y-2 pt-1">
                <button
                  type="button"
                  onClick={() => void handleVerify(selectedEvidence.evidence_id)}
                  disabled={verifyingId === selectedEvidence.evidence_id}
                  className="flex min-h-[40px] w-full items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-3 py-2 text-[13px] font-semibold text-[#050B18] transition-colors hover:bg-[#27C7F5] disabled:opacity-50"
                >
                  {verifyingId === selectedEvidence.evidence_id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <RefreshCw className="h-4 w-4" />
                  )}
                  Re-run SHA-256 verification
                </button>
                <button
                  type="button"
                  onClick={() => void handleParse(selectedEvidence.evidence_id)}
                  disabled={parsingId === selectedEvidence.evidence_id}
                  className="flex min-h-[40px] w-full items-center justify-center gap-2 rounded-[6px] border border-[#21334F] bg-[#14243D] px-3 py-2 text-[13px] font-medium text-[#F4F7FC] transition-colors hover:border-[#168BFA] disabled:opacity-50"
                >
                  {parsingId === selectedEvidence.evidence_id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Play className="h-4 w-4 text-[#27C7F5]" />
                  )}
                  Parse artifact to timeline
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate("custody")}
                  className="flex min-h-[40px] w-full items-center justify-center rounded-[6px] border border-[#21334F] bg-[#0A1426] px-3 py-2 text-[13px] font-medium text-[#94A8C5] hover:text-[#F4F7FC]"
                >
                  View custody history
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
