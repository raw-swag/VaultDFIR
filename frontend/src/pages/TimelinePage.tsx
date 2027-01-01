import { useState } from "react";
import { Search, Download, Clock, Bot, Loader2 } from "lucide-react";
import type { TimelineEvent } from "../api/client";
import { Badge } from "../components/ui/Badge";
import { EmptyState, LoadingSkeleton } from "../components/ui/States";
import { formatUtcTimestamp } from "../utils/format";

interface TimelinePageProps {
  activeCaseId: string;
  events: TimelineEvent[];
  loading: boolean;
  onFilter: (params: { q?: string; host?: string; event_code?: string }) => Promise<void>;
  onLoadSource: (eventUid: string) => Promise<Record<string, unknown>>;
  onSendToAi: (event: TimelineEvent) => void;
}

export function TimelinePage({
  activeCaseId,
  events,
  loading,
  onFilter,
  onLoadSource,
  onSendToAi,
}: TimelinePageProps) {
  const [q, setQ] = useState("");
  const [hostFilter, setHostFilter] = useState("");
  const [codeFilter, setCodeFilter] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);
  const [sourcePayload, setSourcePayload] = useState<Record<string, unknown> | null>(null);
  const [loadingSource, setLoadingSource] = useState(false);

  const hosts = Array.from(new Set(events.map((e) => e.host).filter(Boolean)));
  const activeEvent = selectedEvent ?? events[0] ?? null;

  const handleSelectEvent = async (ev: TimelineEvent) => {
    setSelectedEvent(ev);
    setSourcePayload(null);
    setLoadingSource(true);
    try {
      const src = await onLoadSource(ev.event_uid);
      setSourcePayload(src);
    } catch {
      setSourcePayload(null);
    } finally {
      setLoadingSource(false);
    }
  };

  const handleApplyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    void onFilter({
      q: q.trim() || undefined,
      host: hostFilter || undefined,
      event_code: codeFilter.trim() || undefined,
    });
  };

  const handleExportCsv = () => {
    const header = "timestamp_utc,event_uid,evidence_id,source,event_code,host,summary";
    const rows = events.map((ev) =>
      [
        ev.timestamp,
        ev.event_uid,
        ev.evidence_id,
        ev.source,
        String(ev.event_code),
        ev.host,
        `"${(ev.summary ?? "").replace(/"/g, '""')}"`,
      ].join(","),
    );
    const blob = new Blob([[header, ...rows].join("\n")], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${activeCaseId || "case"}-timeline.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Timeline & Events
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Super-timeline correlation across {events.length} normalized artifacts in UTC.
          </p>
        </div>
        <button
          type="button"
          onClick={handleExportCsv}
          disabled={events.length === 0}
          className="inline-flex min-h-[40px] items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] transition-colors hover:bg-[#27C7F5] disabled:opacity-50"
        >
          <Download className="h-4 w-4" />
          Export filtered CSV
        </button>
      </div>

      {/* Filter Bar */}
      <form
        onSubmit={handleApplyFilters}
        className="grid grid-cols-1 gap-2.5 rounded-[10px] border border-[#21334F] bg-[#101C32] p-3 sm:grid-cols-4"
      >
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search process, command line, Event ID, or summary..."
            className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-3 pl-9 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none"
          />
        </div>
        <select
          aria-label="Filter by host"
          value={hostFilter}
          onChange={(e) => setHostFilter(e.target.value)}
          className="h-9 rounded-[6px] border border-[#21334F] bg-[#050B18] px-3 text-[13px] text-[#F4F7FC] focus:border-[#168BFA] focus:outline-none"
        >
          <option value="">All hosts ({hosts.length})</option>
          {hosts.map((h) => (
            <option key={h} value={h}>
              {h}
            </option>
          ))}
        </select>
        <div className="flex gap-2">
          <input
            type="text"
            value={codeFilter}
            onChange={(e) => setCodeFilter(e.target.value)}
            placeholder="Event code"
            className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] px-3 font-mono text-[12px] text-[#F4F7FC] placeholder-[#94A8C5]/60 focus:border-[#168BFA] focus:outline-none"
          />
          <button
            type="submit"
            className="shrink-0 rounded-[6px] border border-[#21334F] bg-[#14243D] px-3 text-[12px] font-medium text-[#F4F7FC] hover:border-[#168BFA]"
          >
            Apply
          </button>
        </div>
      </form>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : events.length === 0 ? (
        <EmptyState
          icon={<Clock className="h-5 w-5" />}
          title="No timeline events"
          description="Parse an ingested evidence artifact in the Evidence & Vault module to populate the case timeline."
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
                    <th className="px-4 py-3">Source</th>
                    <th className="px-4 py-3">Host</th>
                    <th className="px-4 py-3">Event Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#21334F]/60">
                  {events.map((ev) => {
                    const isSelected = activeEvent?.event_uid === ev.event_uid;
                    return (
                      <tr
                        key={ev.event_uid}
                        onClick={() => void handleSelectEvent(ev)}
                        className={`cursor-pointer transition-colors duration-100 hover:bg-[#14243D]/70 ${
                          isSelected ? "bg-[#00315F]/30" : ""
                        }`}
                      >
                        <td className="px-4 py-3 font-mono text-[11px] text-[#F4F7FC] whitespace-nowrap">
                          {formatUtcTimestamp(ev.timestamp)}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant="info">
                            {ev.source}-{ev.event_code}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 font-mono text-[12px] text-[#94A8C5]">
                          {ev.host || "—"}
                        </td>
                        <td className="px-4 py-3 text-[#F4F7FC]">{ev.summary}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Mobile Cards */}
          <div className="space-y-3 lg:hidden">
            {events.map((ev) => (
              <div
                key={ev.event_uid}
                onClick={() => void handleSelectEvent(ev)}
                className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="info">
                    {ev.source}-{ev.event_code}
                  </Badge>
                  <span className="font-mono text-[11px] text-[#94A8C5]">
                    {ev.host || "—"}
                  </span>
                </div>
                <p className="mt-2 text-[13px] font-medium text-[#F4F7FC]">
                  {ev.summary}
                </p>
                <p className="mt-1 font-mono text-[11px] text-[#94A8C5]">
                  {formatUtcTimestamp(ev.timestamp)}
                </p>
              </div>
            ))}
          </div>

          {/* Event Detail Inspector */}
          {activeEvent && (
            <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-4 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[12px] text-[#27C7F5]">
                    {activeEvent.event_uid}
                  </span>
                  <h2 className="mt-0.5 text-[15px] font-semibold text-[#F4F7FC]">
                    {activeEvent.source} · Code {activeEvent.event_code}
                  </h2>
                </div>
                <Badge variant="info">UTC</Badge>
              </div>

              <div className="grid grid-cols-2 gap-3 text-[12px]">
                <div>
                  <p className="text-[#94A8C5]">Timestamp (UTC)</p>
                  <p className="mt-0.5 font-mono text-[11px] text-[#F4F7FC]">
                    {formatUtcTimestamp(activeEvent.timestamp)}
                  </p>
                </div>
                <div>
                  <p className="text-[#94A8C5]">Host</p>
                  <p className="mt-0.5 font-mono text-[#F4F7FC]">
                    {activeEvent.host || "—"}
                  </p>
                </div>
                <div className="col-span-2">
                  <p className="text-[#94A8C5]">Source Evidence</p>
                  <p className="mt-0.5 font-mono text-[#27C7F5]">
                    {activeEvent.evidence_id}
                  </p>
                </div>
              </div>

              <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3">
                <p className="mb-1.5 text-[11px] font-medium text-[#94A8C5]">
                  Raw Event Payload
                </p>
                {loadingSource ? (
                  <div className="flex items-center gap-2 py-2 text-[12px] text-[#94A8C5]">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Loading source record...
                  </div>
                ) : (
                  <pre className="max-h-48 overflow-auto font-mono text-[11px] text-[#F4F7FC]/90 whitespace-pre-wrap break-all">
                    {sourcePayload
                      ? JSON.stringify(sourcePayload, null, 2)
                      : activeEvent.summary}
                  </pre>
                )}
              </div>

              <button
                type="button"
                onClick={() => onSendToAi(activeEvent)}
                className="flex min-h-[40px] w-full items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-3 py-2 text-[13px] font-semibold text-[#050B18] transition-colors hover:bg-[#27C7F5]"
              >
                <Bot className="h-4 w-4" />
                Send to AI Investigation
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
