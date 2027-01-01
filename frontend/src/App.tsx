import React, { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  type CaseItem,
  type CustodyEntry,
  type EvidenceItem,
  type Finding,
  type TimelineEvent,
} from "./api/client";
import { AppShell, type NavTab } from "./components/layout/AppShell";
import { Modal } from "./components/ui/Modal";
import { ToastContainer, type ToastMessage } from "./components/ui/Toast";
import { ErrorState } from "./components/ui/States";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { CasesPage } from "./pages/CasesPage";
import { EvidencePage } from "./pages/EvidencePage";
import { TimelinePage } from "./pages/TimelinePage";
import { CustodyPage } from "./pages/CustodyPage";
import { AiInvestigationPage } from "./pages/AiInvestigationPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem("vdf_token"),
  );
  const [username, setUsername] = useState<string>(
    () => localStorage.getItem("vdf_user") ?? "investigator",
  );
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loginLoading, setLoginLoading] = useState(false);

  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const [backendHealthy, setBackendHealthy] = useState<boolean | null>(null);
  const [globalSearch, setGlobalSearch] = useState("");

  const [cases, setCases] = useState<CaseItem[]>([]);
  const [activeCaseId, setActiveCaseId] = useState<string>("");
  const [evidence, setEvidence] = useState<EvidenceItem[]>([]);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [custody, setCustody] = useState<CustodyEntry[]>([]);
  const [custodyVerify, setCustodyVerify] = useState<{
    valid: boolean;
    entry_count: number;
    reason: string | null;
  } | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);

  const [loadingCases, setLoadingCases] = useState(false);
  const [loadingCaseData, setLoadingCaseData] = useState(false);
  const [dataError, setDataError] = useState<string | null>(null);

  const [newCaseModalOpen, setNewCaseModalOpen] = useState(false);
  const [newCaseId, setNewCaseId] = useState("");
  const [newCaseTitle, setNewCaseTitle] = useState("");
  const [creatingCase, setCreatingCase] = useState(false);
  const [createCaseError, setCreateCaseError] = useState<string | null>(null);

  const [aiInitialPrompt, setAiInitialPrompt] = useState("");
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = useCallback(
    (type: "success" | "error" | "info", message: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, type, message }]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    },
    [],
  );

  // Check backend health
  useEffect(() => {
    api
      .health()
      .then((res) => setBackendHealthy(res.status === "ok"))
      .catch(() => setBackendHealthy(false));
  }, []);

  const handleLogout = useCallback(() => {
    localStorage.removeItem("vdf_token");
    localStorage.removeItem("vdf_user");
    setToken(null);
    setCases([]);
    setActiveCaseId("");
    setEvidence([]);
    setTimeline([]);
    setCustody([]);
    setFindings([]);
  }, []);

  const loadCases = useCallback(
    async (authToken: string) => {
      setLoadingCases(true);
      setDataError(null);
      try {
        const list = await api.listCases(authToken);
        setCases(list);
        setActiveCaseId((prev) => {
          if (prev && list.some((c) => c.case_id === prev)) return prev;
          return list[0]?.case_id ?? "";
        });
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleLogout();
          return;
        }
        setDataError(
          err instanceof Error ? err.message : "Failed to load cases.",
        );
      } finally {
        setLoadingCases(false);
      }
    },
    [handleLogout],
  );

  const loadCaseData = useCallback(
    async (authToken: string, caseId: string) => {
      if (!caseId) {
        setEvidence([]);
        setTimeline([]);
        setCustody([]);
        setCustodyVerify(null);
        setFindings([]);
        return;
      }
      setLoadingCaseData(true);
      setDataError(null);
      try {
        const [evList, tlList, cusList, fList] = await Promise.all([
          api.listEvidence(authToken, caseId),
          api.getTimeline(authToken, caseId),
          api.getCustody(authToken, caseId),
          api.listFindings(authToken, caseId),
        ]);
        setEvidence(evList);
        setTimeline(tlList);
        setCustody(cusList);
        setFindings(fList);
        setCustodyVerify(null);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleLogout();
          return;
        }
        setDataError(
          err instanceof Error ? err.message : "Failed to load case data.",
        );
      } finally {
        setLoadingCaseData(false);
      }
    },
    [handleLogout],
  );

  useEffect(() => {
    if (token) {
      void loadCases(token);
    }
  }, [token, loadCases]);

  useEffect(() => {
    if (token && activeCaseId) {
      void loadCaseData(token, activeCaseId);
    }
  }, [token, activeCaseId, loadCaseData]);

  const handleLogin = async (user: string, pass: string) => {
    setLoginLoading(true);
    setLoginError(null);
    try {
      const res = await api.login(user, pass);
      localStorage.setItem("vdf_token", res.access_token);
      localStorage.setItem("vdf_user", user);
      setUsername(user);
      setToken(res.access_token);
    } catch (err) {
      setLoginError(
        err instanceof Error ? err.message : "Authentication failed.",
      );
    } finally {
      setLoginLoading(false);
    }
  };

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !newCaseId.trim() || !newCaseTitle.trim()) return;
    setCreatingCase(true);
    setCreateCaseError(null);
    try {
      const created = await api.createCase(
        token,
        newCaseId.trim(),
        newCaseTitle.trim(),
      );
      setCases((prev) => [created, ...prev]);
      setActiveCaseId(created.case_id);
      setNewCaseModalOpen(false);
      setNewCaseId("");
      setNewCaseTitle("");
      notify("success", `Case ${created.case_id} created.`);
    } catch (err) {
      setCreateCaseError(
        err instanceof Error ? err.message : "Failed to create case.",
      );
    } finally {
      setCreatingCase(false);
    }
  };

  if (!token) {
    return (
      <LoginPage
        onLogin={handleLogin}
        error={loginError}
        loading={loginLoading}
      />
    );
  }

  const activeCase = cases.find((c) => c.case_id === activeCaseId) ?? null;

  return (
    <AppShell
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      cases={cases}
      activeCaseId={activeCaseId}
      onSelectCase={setActiveCaseId}
      username={username}
      onLogout={handleLogout}
      globalSearch={globalSearch}
      onGlobalSearchChange={setGlobalSearch}
      backendHealthy={backendHealthy}
    >
      {dataError && (
        <div className="mb-4">
          <ErrorState
            message={dataError}
            onRetry={() => {
              void loadCases(token);
              if (activeCaseId) void loadCaseData(token, activeCaseId);
            }}
          />
        </div>
      )}

      {activeTab === "dashboard" && (
        <DashboardPage
          cases={cases}
          activeCaseId={activeCaseId}
          evidence={evidence}
          timeline={timeline}
          custody={custody}
          findings={findings}
          custodyValid={custodyVerify?.valid ?? null}
          loading={loadingCases || loadingCaseData}
          onSelectCase={setActiveCaseId}
          onNavigate={setActiveTab}
          onOpenNewCase={() => setNewCaseModalOpen(true)}
        />
      )}

      {activeTab === "cases" && (
        <CasesPage
          cases={cases}
          activeCaseId={activeCaseId}
          evidence={evidence}
          timeline={timeline}
          custody={custody}
          loading={loadingCases}
          onSelectCase={setActiveCaseId}
          onOpenNewCase={() => setNewCaseModalOpen(true)}
          onNavigate={setActiveTab}
        />
      )}

      {activeTab === "evidence" && (
        <EvidencePage
          activeCaseId={activeCaseId}
          evidence={evidence}
          loading={loadingCaseData}
          onIngest={async (filename, b64, sha256) => {
            await api.ingestEvidence(token, activeCaseId, filename, b64, sha256);
            notify("success", `Ingested ${filename} into vault.`);
            await loadCaseData(token, activeCaseId);
          }}
          onVerify={async (evidenceId) => {
            const res = await api.verifyEvidence(token, activeCaseId, evidenceId);
            notify(
              res.passed ? "success" : "error",
              res.passed
                ? `SHA-256 verified for ${evidenceId}.`
                : `Verification failed for ${evidenceId}!`,
            );
            await loadCaseData(token, activeCaseId);
            return res;
          }}
          onParse={async (evidenceId) => {
            const res = await api.parseEvidence(token, activeCaseId, evidenceId);
            notify(
              "success",
              `Parsed ${res.event_count} events from ${evidenceId}.`,
            );
            await loadCaseData(token, activeCaseId);
            return res;
          }}
          onNavigate={setActiveTab}
          onNotify={notify}
        />
      )}

      {activeTab === "timeline" && (
        <TimelinePage
          activeCaseId={activeCaseId}
          events={timeline}
          loading={loadingCaseData}
          onFilter={async (params) => {
            const filtered = await api.getTimeline(token, activeCaseId, params);
            setTimeline(filtered);
          }}
          onLoadSource={(eventUid) =>
            api.getEventSource(token, activeCaseId, eventUid)
          }
          onSendToAi={(ev) => {
            setAiInitialPrompt(
              `Analyze timeline event ${ev.event_uid} (${ev.source}-${ev.event_code} on ${ev.host} at ${ev.timestamp}): ${ev.summary}`,
            );
            setActiveTab("ai");
          }}
        />
      )}

      {activeTab === "custody" && (
        <CustodyPage
          activeCaseId={activeCaseId}
          entries={custody}
          verifyResult={custodyVerify}
          loading={loadingCaseData}
          onVerifyChain={async () => {
            const res = await api.verifyCustody(token, activeCaseId);
            setCustodyVerify(res);
            notify(
              res.valid ? "success" : "error",
              res.valid
                ? `Chain of custody verified (${res.entry_count} entries).`
                : `Chain verification failed: ${res.reason ?? "Mismatch"}`,
            );
          }}
        />
      )}

      {activeTab === "ai" && (
        <AiInvestigationPage
          activeCaseId={activeCaseId}
          evidence={evidence}
          findings={findings}
          initialPrompt={aiInitialPrompt}
          onInvestigate={async (question, host, eventCode) => {
            const res = await api.investigate(
              token,
              activeCaseId,
              question,
              host,
              eventCode,
            );
            notify(
              "success",
              `AI investigation completed (${res.findings.length} findings).`,
            );
            await loadCaseData(token, activeCaseId);
          }}
          onReviewFinding={async (findingId, decision) => {
            await api.reviewFinding(token, activeCaseId, findingId, decision);
            notify("success", `Finding ${findingId} marked as ${decision}.`);
            await loadCaseData(token, activeCaseId);
          }}
        />
      )}

      {activeTab === "reports" && (
        <ReportsPage
          activeCase={activeCase}
          evidence={evidence}
          timeline={timeline}
          custody={custody}
          findings={findings}
          username={username}
        />
      )}

      {activeTab === "settings" && (
        <SettingsPage
          username={username}
          backendHealthy={backendHealthy}
          onNotify={notify}
        />
      )}

      {/* Create Case Modal */}
      <Modal
        open={newCaseModalOpen}
        onClose={() => setNewCaseModalOpen(false)}
        title="Create Forensic Case"
        subtitle="Register a new investigation in the VaultDFIR database."
      >
        <form onSubmit={(e) => void handleCreateCase(e)} className="space-y-4">
          {createCaseError && (
            <div className="rounded-[6px] border border-[#F05252]/40 bg-[#331116] p-3 text-[12px] text-[#FCA5A5]">
              {createCaseError}
            </div>
          )}
          <div>
            <label
              htmlFor="new-case-id"
              className="mb-1.5 block text-[12px] font-medium text-[#F4F7FC]"
            >
              Case ID
            </label>
            <input
              id="new-case-id"
              type="text"
              required
              value={newCaseId}
              onChange={(e) => setNewCaseId(e.target.value)}
              placeholder="CASE-2026-0001"
              className="h-10 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] px-3 font-mono text-[13px] text-[#F4F7FC] focus:border-[#168BFA] focus:outline-none"
            />
          </div>
          <div>
            <label
              htmlFor="new-case-title"
              className="mb-1.5 block text-[12px] font-medium text-[#F4F7FC]"
            >
              Case Title
            </label>
            <input
              id="new-case-title"
              type="text"
              required
              value={newCaseTitle}
              onChange={(e) => setNewCaseTitle(e.target.value)}
              placeholder="FIN7 Lateral Movement — DC01"
              className="h-10 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] px-3 text-[13px] text-[#F4F7FC] focus:border-[#168BFA] focus:outline-none"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setNewCaseModalOpen(false)}
              className="rounded-[6px] border border-[#21334F] bg-[#14243D] px-4 py-2 text-[13px] font-medium text-[#F4F7FC]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creatingCase}
              className="rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] hover:bg-[#27C7F5] disabled:opacity-50"
            >
              {creatingCase ? "Creating..." : "Create case"}
            </button>
          </div>
        </form>
      </Modal>

      <ToastContainer
        toasts={toasts}
        onDismiss={(id) =>
          setToasts((prev) => prev.filter((t) => t.id !== id))
        }
      />
    </AppShell>
  );
}

export default App;
