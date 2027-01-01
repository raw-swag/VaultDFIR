import React, { useState } from "react";
import {
  Bot,
  Send,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import type { EvidenceItem, Finding } from "../api/client";
import { Badge } from "../components/ui/Badge";
import { EmptyState, ErrorState } from "../components/ui/States";
import { formatUtcTimestamp } from "../utils/format";

interface AiInvestigationPageProps {
  activeCaseId: string;
  evidence: EvidenceItem[];
  findings: Finding[];
  initialPrompt?: string;
  onInvestigate: (
    question: string,
    host?: string,
    eventCode?: number,
  ) => Promise<void>;
  onReviewFinding: (
    findingId: string,
    decision: "verified" | "rejected",
  ) => Promise<void>;
}

export function AiInvestigationPage({
  activeCaseId,
  evidence,
  findings,
  initialPrompt = "",
  onInvestigate,
  onReviewFinding,
}: AiInvestigationPageProps) {
  const [question, setQuestion] = useState(initialPrompt);
  const [hostFilter, setHostFilter] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || !activeCaseId) return;
    setRunning(true);
    setError(null);
    try {
      await onInvestigate(question.trim(), hostFilter.trim() || undefined);
      setQuestion("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "AI investigation request failed.",
      );
    } finally {
      setRunning(false);
    }
  };

  const handleReview = async (
    findingId: string,
    decision: "verified" | "rejected",
  ) => {
    setReviewingId(findingId);
    try {
      await onReviewFinding(findingId, decision);
    } finally {
      setReviewingId(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            AI Investigation
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Evidence-grounded forensic copilot. All observations cite verified vault artifacts and timeline records.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-[6px] border border-[#21334F] bg-[#101C32] px-3 py-1.5 font-mono text-[12px] text-[#94A8C5]">
          <span className="h-2 w-2 rounded-full bg-[#22C58B]" />
          Context: {activeCaseId || "No case"} ({evidence.length} artifacts)
        </div>
      </div>

      {error && (
        <ErrorState
          title="AI Investigation Error"
          message={error}
          onRetry={() => setError(null)}
        />
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Main Investigation Workspace */}
        <div className="space-y-4 lg:col-span-2">
          {/* Question Input */}
          <form
            onSubmit={(e) => void handleSubmit(e)}
            className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-[13px] font-semibold text-[#F4F7FC]">
                Ask forensic investigation question
              </span>
              <span className="font-mono text-[11px] text-[#94A8C5]">
                AI output is analytical metadata, never evidence
              </span>
            </div>
            <textarea
              rows={3}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={
                activeCaseId
                  ? `Ask about timeline events, hashes, or host activity in ${activeCaseId}...`
                  : "Select an active case first..."
              }
              disabled={!activeCaseId || running}
              className="w-full rounded-[6px] border border-[#21334F] bg-[#050B18] p-3 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none disabled:opacity-50"
            />
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <input
                type="text"
                value={hostFilter}
                onChange={(e) => setHostFilter(e.target.value)}
                placeholder="Optional host filter (e.g. CORP-DC01)"
                className="h-9 rounded-[6px] border border-[#21334F] bg-[#050B18] px-3 font-mono text-[12px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none sm:w-64"
              />
              <button
                type="submit"
                disabled={!activeCaseId || !question.trim() || running}
                className="inline-flex min-h-[40px] items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] transition-colors hover:bg-[#27C7F5] disabled:opacity-50"
              >
                {running ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <Send className="h-4 w-4" />
                    Analyze
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Findings List */}
          {findings.length === 0 ? (
            <EmptyState
              icon={<Bot className="h-5 w-5" />}
              title="No AI findings recorded"
              description="Submit an investigation question above. Findings will cite existing timeline event UIDs and require analyst review."
            />
          ) : (
            <div className="space-y-3">
              {findings.map((f) => (
                <div
                  key={f.finding_id}
                  className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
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
                          {f.status === "verified"
                            ? "Analyst Verified"
                            : f.status === "rejected"
                              ? "Rejected"
                              : "Proposed (AI)"}
                        </Badge>
                        <Badge variant="neutral">
                          Severity: {f.severity}
                        </Badge>
                      </div>
                      <h3 className="mt-1.5 text-[15px] font-semibold text-[#F4F7FC]">
                        {f.title}
                      </h3>
                    </div>
                    <span className="font-mono text-[12px] text-[#94A8C5]">
                      Confidence: {Math.round(f.confidence * 100)}%
                    </span>
                  </div>

                  <p className="text-[13px] leading-relaxed text-[#F4F7FC]/90">
                    {f.summary}
                  </p>

                  {/* Cited Event UIDs */}
                  <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3">
                    <p className="mb-1.5 text-[11px] font-medium text-[#94A8C5]">
                      Cited Timeline Events ({f.cited_event_uids.length})
                    </p>
                    {f.cited_event_uids.length === 0 ? (
                      <p className="text-[12px] text-[#F5A524]">
                        No event citations attached.
                      </p>
                    ) : (
                      <div className="flex flex-wrap gap-1.5">
                        {f.cited_event_uids.map((uid) => (
                          <span
                            key={uid}
                            className="rounded-[4px] border border-[#21334F] bg-[#14243D] px-2 py-0.5 font-mono text-[11px] text-[#27C7F5]"
                          >
                            {uid}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Analyst Review Actions */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#21334F]/70 pt-3">
                    <span className="font-mono text-[11px] text-[#94A8C5]">
                      {formatUtcTimestamp(f.created_at)}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={reviewingId === f.finding_id || f.status === "verified"}
                        onClick={() => void handleReview(f.finding_id, "verified")}
                        className="inline-flex min-h-[34px] items-center gap-1.5 rounded-[6px] border border-[#22C58B]/40 bg-[#0B2922] px-3 py-1 text-[12px] font-medium text-[#7EE6BA] hover:bg-[#0B2922]/80 disabled:opacity-40"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Verify
                      </button>
                      <button
                        type="button"
                        disabled={reviewingId === f.finding_id || f.status === "rejected"}
                        onClick={() => void handleReview(f.finding_id, "rejected")}
                        className="inline-flex min-h-[34px] items-center gap-1.5 rounded-[6px] border border-[#F05252]/40 bg-[#331116] px-3 py-1 text-[12px] font-medium text-[#FCA5A5] hover:bg-[#331116]/80 disabled:opacity-40"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right Panel: Active Context Sources */}
        <div className="space-y-4">
          <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
            <h2 className="text-[14px] font-semibold text-[#F4F7FC]">
              Active Context Sources
            </h2>
            <p className="mt-0.5 text-[12px] text-[#94A8C5]">
              Evidence artifacts registered in {activeCaseId || "active case"}.
            </p>
            <div className="mt-3 space-y-2">
              {evidence.length === 0 ? (
                <p className="text-[12px] text-[#94A8C5]">No evidence records.</p>
              ) : (
                evidence.map((ev) => (
                  <div
                    key={ev.evidence_id}
                    className="flex items-center justify-between gap-2 rounded-[6px] border border-[#21334F] bg-[#0A1426] px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[12px] text-[#27C7F5]">
                        {ev.evidence_id}
                      </p>
                      <p className="truncate text-[11px] text-[#94A8C5]">
                        {ev.filename}
                      </p>
                    </div>
                    <ShieldCheck className="h-4 w-4 shrink-0 text-[#22C58B]" />
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4">
            <div className="flex items-center gap-2 text-[13px] font-semibold text-[#F4F7FC]">
              <AlertTriangle className="h-4 w-4 text-[#F5A524]" />
              <span>Evidentiary Notice</span>
            </div>
            <p className="mt-1.5 text-[12px] leading-relaxed text-[#94A8C5]">
              AI-generated hypotheses are analytical metadata only. Only findings explicitly verified by an investigator and backed by vault evidence are treated as confirmed.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
