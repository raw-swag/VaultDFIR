import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  type CaseItem,
  type CustodyEntry,
  type EvidenceItem,
  type Finding,
  type ParseResult,
  type TimelineEvent,
  type VerifyResult,
} from "./api/client";

type Tab = "dashboard" | "evidence" | "timeline" | "custody" | "ai";

async function sha256Hex(buffer: ArrayBuffer): Promise<string> {
  const hash = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(hash))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export default function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("vdf_token"));
  const [username, setUsername] = useState("alice");
  const [password, setPassword] = useState("secret-pass");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);

  const [tab, setTab] = useState<Tab>("dashboard");
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [activeCaseId, setActiveCaseId] = useState<string>("");
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Create Case
  const [newCaseId, setNewCaseId] = useState("");
  const [newCaseTitle, setNewCaseTitle] = useState("");

  // Evidence (tracked per-case in session; backend has no GET /cases/{id}/evidence list endpoint)
  const [evidenceByCase, setEvidenceByCase] = useState<Record<string, EvidenceItem[]>>({});
  const [verifyResults, setVerifyResults] = useState<Record<string, VerifyResult>>({});
  const [parseResults, setParseResults] = useState<Record<string, ParseResult>>({});
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  // Timeline
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [filterQ, setFilterQ] = useState("");
  const [filterHost, setFilterHost] = useState("");
  const [filterCode, setFilterCode] = useState("");
  const [selectedEventUid, setSelectedEventUid] = useState<string | null>(null);
  const [eventSource, setEventSource] = useState<Record<string, unknown> | null>(null);
  const [eventLinks, setEventLinks] = useState<Record<string, unknown>[]>([]);

  // Custody
  const [custody, setCustody] = useState<CustodyEntry[]>([]);

  // AI Investigation
  const [aiQuestion, setAiQuestion] = useState("");
  const [findings, setFindings] = useState<Finding[]>([]);

  const handleLogout = useCallback(() => {
    localStorage.removeItem("vdf_token");
    setToken(null);
    setCases([]);
    setActiveCaseId("");
  }, []);

  const loadCases = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setGlobalError(null);
    try {
      const list = await api.listCases(token);
      setCases(list);
      if (list.length > 0 && !list.some((c) => c.case_id === activeCaseId)) {
        setActiveCaseId(list[0].case_id);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        handleLogout();
      } else {
        setGlobalError(err instanceof Error ? err.message : "Failed to load cases");
      }
    } finally {
      setLoading(false);
    }
  }, [token, activeCaseId, handleLogout]);

  const loadCaseData = useCallback(async () => {
    if (!token || !activeCaseId) return;
    setGlobalError(null);
    try {
      const [tl, cust, fnd] = await Promise.all([
        api.getTimeline(token, activeCaseId, {
          q: filterQ || undefined,
          host: filterHost || undefined,
          event_code: filterCode || undefined,
        }),
        api.getCustody(token, activeCaseId),
        api.listFindings(token, activeCaseId),
      ]);
      setTimeline(tl);
      setCustody(cust);
      setFindings(fnd);
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Failed to load case data");
    }
  }, [token, activeCaseId, filterQ, filterHost, filterCode]);

  useEffect(() => {
    if (token) {
      void loadCases();
    }
  }, [token, loadCases]);

  useEffect(() => {
    if (token && activeCaseId) {
      void loadCaseData();
    }
  }, [token, activeCaseId, loadCaseData]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    setAuthLoading(true);
    try {
      const res = await api.login(username.trim(), password);
      localStorage.setItem("vdf_token", res.access_token);
      setToken(res.access_token);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleCreateCase(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !newCaseId.trim() || !newCaseTitle.trim()) return;
    setGlobalError(null);
    setLoading(true);
    try {
      const created = await api.createCase(token, newCaseId.trim(), newCaseTitle.trim());
      setNewCaseId("");
      setNewCaseTitle("");
      await loadCases();
      setActiveCaseId(created.case_id);
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Failed to create case");
    } finally {
      setLoading(false);
    }
  }

  async function handleUploadEvidence(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeCaseId || !selectedFile) return;
    setGlobalError(null);
    setLoading(true);
    try {
      const buf = await selectedFile.arrayBuffer();
      const digest = await sha256Hex(buf);
      const b64 = arrayBufferToBase64(buf);
      const item = await api.ingestEvidence(token, activeCaseId, selectedFile.name, b64, digest);
      setEvidenceByCase((prev) => ({
        ...prev,
        [activeCaseId]: [item, ...(prev[activeCaseId] ?? [])],
      }));
      setSelectedFile(null);
      await loadCaseData();
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Failed to ingest evidence");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerify(evidenceId: string) {
    if (!token || !activeCaseId) return;
    setGlobalError(null);
    try {
      const res = await api.verifyEvidence(token, activeCaseId, evidenceId);
      setVerifyResults((prev) => ({ ...prev, [evidenceId]: res }));
      await loadCaseData();
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Verification failed");
    }
  }

  async function handleParse(evidenceId: string) {
    if (!token || !activeCaseId) return;
    setGlobalError(null);
    setLoading(true);
    try {
      const res = await api.parseEvidence(token, activeCaseId, evidenceId);
      setParseResults((prev) => ({ ...prev, [evidenceId]: res }));
      await loadCaseData();
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Forensic parse failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleInspectEvent(eventUid: string) {
    if (!token || !activeCaseId) return;
    setSelectedEventUid(eventUid);
    try {
      const [src, lnk] = await Promise.all([
        api.getEventSource(token, activeCaseId, eventUid),
        api.getEventLinks(token, activeCaseId, eventUid),
      ]);
      setEventSource(src);
      setEventLinks(lnk);
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Failed to load event details");
    }
  }

  async function handleInvestigate(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeCaseId || !aiQuestion.trim()) return;
    setGlobalError(null);
    setLoading(true);
    try {
      await api.investigate(
        token,
        activeCaseId,
        aiQuestion.trim(),
        filterHost || undefined,
        filterCode ? Number(filterCode) : undefined,
      );
      setAiQuestion("");
      await loadCaseData();
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "AI investigation failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleReviewFinding(findingId: string, decision: "verified" | "rejected") {
    if (!token || !activeCaseId) return;
    setGlobalError(null);
    try {
      await api.reviewFinding(token, activeCaseId, findingId, decision);
      await loadCaseData();
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Review failed");
    }
  }

  if (!token) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6 text-slate-100">
        <form
          onSubmit={handleLogin}
          className="w-full max-w-md rounded-lg border border-slate-800 bg-slate-900 p-8 shadow-xl"
        >
          <h1 className="text-2xl font-semibold tracking-tight text-white">VaultDFIR</h1>
          <p className="mt-1 text-sm text-slate-400">
            Digital Evidence Integrity &amp; Investigation Workstation
          </p>

          {authError && (
            <div className="mt-4 rounded border border-red-800 bg-red-950/60 px-3 py-2 text-sm text-red-200">
              {authError}
            </div>
          )}

          <div className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-medium uppercase tracking-wider text-slate-400">
                Username
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium uppercase tracking-wider text-slate-400">
                Password
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={authLoading}
            className="mt-6 w-full rounded bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            {authLoading ? "Authenticating..." : "Sign In"}
          </button>

          <p className="mt-4 text-xs text-slate-500">
            Dev accounts: <code>alice / secret-pass</code> (investigator),{" "}
            <code>bob / viewer-pass</code> (viewer).
          </p>
        </form>
      </div>
    );
  }

  const caseEvidence = evidenceByCase[activeCaseId] ?? [];

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Sidebar */}
      <aside className="flex w-64 flex-col border-r border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-6">
          <div className="text-lg font-semibold tracking-tight text-white">VaultDFIR</div>
          <div className="text-xs text-slate-400">Forensic Workstation</div>
        </div>

        <div className="mb-6">
          <label className="block text-xs font-medium uppercase tracking-wider text-slate-400">
            Active Case
          </label>
          <select
            value={activeCaseId}
            onChange={(e) => setActiveCaseId(e.target.value)}
            className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-white"
          >
            {cases.length === 0 && <option value="">No cases</option>}
            {cases.map((c) => (
              <option key={c.case_id} value={c.case_id}>
                {c.case_id} — {c.title}
              </option>
            ))}
          </select>
        </div>

        <nav className="flex-1 space-y-1">
          {(
            [
              ["dashboard", "Dashboard"],
              ["evidence", "Evidence & Vault"],
              ["timeline", "Timeline & Events"],
              ["custody", "Chain of Custody"],
              ["ai", "AI Investigation"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`w-full rounded px-3 py-2 text-left text-sm font-medium ${
                tab === id
                  ? "bg-sky-600/20 text-sky-300 border border-sky-500/30"
                  : "text-slate-300 hover:bg-slate-800"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>

        <button
          onClick={handleLogout}
          className="mt-4 rounded border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
        >
          Sign Out
        </button>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-auto p-6">
        {globalError && (
          <div className="mb-4 flex items-center justify-between rounded border border-red-800 bg-red-950/60 px-4 py-2 text-sm text-red-200">
            <span>{globalError}</span>
            <button onClick={() => setGlobalError(null)} className="text-xs underline">
              Dismiss
            </button>
          </div>
        )}

        {tab === "dashboard" && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-white">Investigation Dashboard</h2>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <div className="text-xs uppercase text-slate-400">Cases</div>
                <div className="mt-1 text-2xl font-semibold text-white">{cases.length}</div>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <div className="text-xs uppercase text-slate-400">Timeline Events</div>
                <div className="mt-1 text-2xl font-semibold text-white">{timeline.length}</div>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <div className="text-xs uppercase text-slate-400">Custody Records</div>
                <div className="mt-1 text-2xl font-semibold text-white">{custody.length}</div>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <div className="text-xs uppercase text-slate-400">AI Findings</div>
                <div className="mt-1 text-2xl font-semibold text-white">{findings.length}</div>
              </div>
            </div>

            <form
              onSubmit={handleCreateCase}
              className="rounded border border-slate-800 bg-slate-900 p-4"
            >
              <h3 className="text-sm font-medium text-white">Create New Case</h3>
              <div className="mt-3 flex flex-wrap gap-3">
                <input
                  type="text"
                  placeholder="Case ID (e.g. case-001)"
                  value={newCaseId}
                  onChange={(e) => setNewCaseId(e.target.value)}
                  required
                  className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-white"
                />
                <input
                  type="text"
                  placeholder="Case Title"
                  value={newCaseTitle}
                  onChange={(e) => setNewCaseTitle(e.target.value)}
                  required
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-white"
                />
                <button
                  type="submit"
                  disabled={loading}
                  className="rounded bg-sky-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
                >
                  Create Case
                </button>
              </div>
            </form>

            <div className="rounded border border-slate-800 bg-slate-900 p-4">
              <h3 className="mb-3 text-sm font-medium text-white">Cases</h3>
              {cases.length === 0 ? (
                <p className="text-sm text-slate-400">No cases yet. Create one above.</p>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="py-2">Case ID</th>
                      <th className="py-2">Title</th>
                      <th className="py-2">Created By</th>
                      <th className="py-2">Created At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {cases.map((c) => (
                      <tr
                        key={c.case_id}
                        onClick={() => setActiveCaseId(c.case_id)}
                        className="cursor-pointer hover:bg-slate-800/50"
                      >
                        <td className="py-2 font-mono text-sky-300">{c.case_id}</td>
                        <td className="py-2">{c.title}</td>
                        <td className="py-2 text-slate-400">{c.created_by}</td>
                        <td className="py-2 text-slate-400">{c.created_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}

        {tab === "evidence" && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-white">Evidence &amp; Write-Once Vault</h2>
            {!activeCaseId ? (
              <p className="text-sm text-slate-400">Select or create a case first.</p>
            ) : (
              <>
                <form
                  onSubmit={handleUploadEvidence}
                  className="rounded border border-slate-800 bg-slate-900 p-4"
                >
                  <h3 className="text-sm font-medium text-white">Ingest Evidence</h3>
                  <p className="mt-1 text-xs text-slate-400">
                    SHA-256 is computed client-side before upload and verified by the vault.
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <input
                      type="file"
                      onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                      className="text-sm text-slate-300"
                    />
                    <button
                      type="submit"
                      disabled={!selectedFile || loading}
                      className="rounded bg-sky-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
                    >
                      Ingest to Vault
                    </button>
                  </div>
                </form>

                <div className="rounded border border-slate-800 bg-slate-900 p-4">
                  <h3 className="mb-3 text-sm font-medium text-white">
                    Session Evidence ({caseEvidence.length})
                  </h3>
                  {caseEvidence.length === 0 ? (
                    <p className="text-sm text-slate-400">
                      No evidence ingested in this session yet.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {caseEvidence.map((ev) => {
                        const vr = verifyResults[ev.evidence_id];
                        const pr = parseResults[ev.evidence_id];
                        return (
                          <div
                            key={ev.evidence_id}
                            className="rounded border border-slate-800 bg-slate-950 p-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <div className="font-medium text-white">{ev.filename}</div>
                                <div className="font-mono text-xs text-slate-400">
                                  ID: {ev.evidence_id} | SHA-256: {ev.sha256_hex}
                                </div>
                              </div>
                              <div className="flex gap-2">
                                <button
                                  onClick={() => handleVerify(ev.evidence_id)}
                                  className="rounded border border-emerald-700 bg-emerald-950/50 px-3 py-1 text-xs text-emerald-300 hover:bg-emerald-900/50"
                                >
                                  Verify Integrity
                                </button>
                                <button
                                  onClick={() => handleParse(ev.evidence_id)}
                                  className="rounded border border-sky-700 bg-sky-950/50 px-3 py-1 text-xs text-sky-300 hover:bg-sky-900/50"
                                >
                                  Run Forensic Parse
                                </button>
                              </div>
                            </div>
                            {vr && (
                              <div className="mt-2 text-xs text-emerald-300">
                                Integrity: {vr.passed ? "PASSED" : "FAILED"} ({vr.verified_at})
                              </div>
                            )}
                            {pr && (
                              <div className="mt-1 text-xs text-sky-300">
                                Parse ({pr.status}): {pr.record_count} records, {pr.event_count}{" "}
                                events, {pr.diagnostic_count} diagnostics
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        )}

        {tab === "timeline" && (
          <div className="space-y-4">
            <h2 className="text-xl font-semibold text-white">Forensic Timeline &amp; Events</h2>
            <div className="flex flex-wrap gap-3">
              <input
                type="text"
                placeholder="Search summary..."
                value={filterQ}
                onChange={(e) => setFilterQ(e.target.value)}
                className="rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
              <input
                type="text"
                placeholder="Host"
                value={filterHost}
                onChange={(e) => setFilterHost(e.target.value)}
                className="rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
              <input
                type="text"
                placeholder="Event Code"
                value={filterCode}
                onChange={(e) => setFilterCode(e.target.value)}
                className="w-32 rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
              <button
                onClick={() => void loadCaseData()}
                className="rounded bg-sky-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-sky-500"
              >
                Apply Filters
              </button>
            </div>

            {timeline.length === 0 ? (
              <p className="text-sm text-slate-400">No timeline events found.</p>
            ) : (
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="py-2">Timestamp</th>
                      <th className="py-2">Host</th>
                      <th className="py-2">Code</th>
                      <th className="py-2">Summary</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {timeline.map((ev) => (
                      <tr
                        key={ev.event_uid}
                        onClick={() => void handleInspectEvent(ev.event_uid)}
                        className="cursor-pointer hover:bg-slate-800/50"
                      >
                        <td className="py-2 font-mono text-xs text-slate-300">{ev.timestamp}</td>
                        <td className="py-2 text-slate-300">{ev.host}</td>
                        <td className="py-2 font-mono text-sky-300">{ev.event_code}</td>
                        <td className="py-2">{ev.summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {selectedEventUid && (
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <h3 className="text-sm font-medium text-white">
                  Event Inspector: <span className="font-mono text-sky-300">{selectedEventUid}</span>
                </h3>
                <div className="mt-2 grid grid-cols-1 gap-4 md:grid-cols-2">
                  <pre className="overflow-auto rounded bg-slate-950 p-3 text-xs text-slate-300">
                    {JSON.stringify(eventSource, null, 2)}
                  </pre>
                  <pre className="overflow-auto rounded bg-slate-950 p-3 text-xs text-slate-300">
                    {JSON.stringify(eventLinks, null, 2)}
                  </pre>
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "custody" && (
          <div className="space-y-4">
            <h2 className="text-xl font-semibold text-white">Chain of Custody</h2>
            {custody.length === 0 ? (
              <p className="text-sm text-slate-400">No custody records for this case.</p>
            ) : (
              <div className="rounded border border-slate-800 bg-slate-900 p-4">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="py-2">Timestamp</th>
                      <th className="py-2">Action</th>
                      <th className="py-2">Actor</th>
                      <th className="py-2">Target</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {custody.map((c) => (
                      <tr key={c.entry_id}>
                        <td className="py-2 font-mono text-xs text-slate-300">{c.timestamp}</td>
                        <td className="py-2 font-mono text-sky-300">{c.action}</td>
                        <td className="py-2">{c.actor}</td>
                        <td className="py-2 font-mono text-xs text-slate-400">{c.target_id}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {tab === "ai" && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-white">AI Investigation &amp; Findings</h2>
            <form
              onSubmit={handleInvestigate}
              className="rounded border border-slate-800 bg-slate-900 p-4"
            >
              <h3 className="text-sm font-medium text-white">Run Local AI Investigation</h3>
              <div className="mt-3 flex gap-3">
                <input
                  type="text"
                  placeholder="Ask an investigation question..."
                  value={aiQuestion}
                  onChange={(e) => setAiQuestion(e.target.value)}
                  required
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-white"
                />
                <button
                  type="submit"
                  disabled={loading || !activeCaseId}
                  className="rounded bg-sky-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
                >
                  Investigate
                </button>
              </div>
            </form>

            <div className="space-y-3">
              {findings.length === 0 ? (
                <p className="text-sm text-slate-400">No findings recorded for this case.</p>
              ) : (
                findings.map((f) => (
                  <div
                    key={f.finding_id}
                    className="rounded border border-slate-800 bg-slate-900 p-4"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <div className="font-medium text-white">{f.title}</div>
                        <div className="mt-1 text-xs text-slate-400">
                          Severity: {f.severity} | Confidence: {f.confidence} | Status:{" "}
                          <span className="font-mono text-sky-300">{f.status}</span>
                        </div>
                        <p className="mt-2 text-sm text-slate-300">{f.summary}</p>
                        <div className="mt-2 font-mono text-xs text-slate-400">
                          Cited events: {f.cited_event_uids.join(", ") || "none"}
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => void handleReviewFinding(f.finding_id, "verified")}
                          className="rounded border border-emerald-700 px-3 py-1 text-xs text-emerald-300 hover:bg-emerald-950"
                        >
                          Verify
                        </button>
                        <button
                          onClick={() => void handleReviewFinding(f.finding_id, "rejected")}
                          className="rounded border border-red-700 px-3 py-1 text-xs text-red-300 hover:bg-red-950"
                        >
                          Reject
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
