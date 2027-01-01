const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export interface CaseItem {
  case_id: string;
  title: string;
  created_by: string;
  created_at: string;
}

export interface EvidenceItem {
  evidence_id: string;
  case_id: string;
  filename: string;
  sha256_hex: string;
  size_bytes: number;
  ingested_at: string;
}

export interface VerifyResult {
  evidence_id: string;
  passed: boolean;
  expected_sha256: string;
  actual_sha256: string;
  verified_at: string;
}

export interface ParseResult {
  parse_run_id: string;
  evidence_id: string;
  status: string;
  record_count: number;
  event_count: number;
  diagnostic_count: number;
}

export interface CustodyEntry {
  entry_id: string;
  case_id: string;
  action: string;
  actor: string;
  target_id: string;
  timestamp: string;
  details: Record<string, unknown>;
}

export interface TimelineEvent {
  event_uid: string;
  case_id: string;
  evidence_id: string;
  timestamp: string;
  host: string;
  source: string;
  event_code: number;
  summary: string;
}

export interface Finding {
  finding_id: string;
  case_id: string;
  title: string;
  severity: string;
  confidence: number;
  summary: string;
  cited_event_uids: string[];
  status: "proposed" | "verified" | "rejected";
  created_at: string;
}

export interface InvestigateResponse {
  run_id: string;
  status: string;
  findings: Finding[];
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  login: (username: string, password: string) =>
    request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),

  listCases: (token: string) => request<CaseItem[]>("/cases", {}, token),

  listEvidence: (token: string, caseId: string) =>
    request<EvidenceItem[]>(`/cases/${encodeURIComponent(caseId)}/evidence`, {}, token),

  verifyCustody: (token: string, caseId: string) =>
    request<{ valid: boolean; entry_count: number; reason: string | null }>(
      `/cases/${encodeURIComponent(caseId)}/custody/verify`,
      {},
      token,
    ),

  createCase: (token: string, case_id: string, title: string) =>
    request<CaseItem>(
      "/cases",
      { method: "POST", body: JSON.stringify({ case_id, title }) },
      token,
    ),

  ingestEvidence: (
    token: string,
    caseId: string,
    filename: string,
    content_b64: string,
    expected_sha256: string,
  ) =>
    request<EvidenceItem>(
      `/cases/${encodeURIComponent(caseId)}/evidence`,
      {
        method: "POST",
        body: JSON.stringify({ filename, content_b64, expected_sha256 }),
      },
      token,
    ),

  verifyEvidence: (token: string, caseId: string, evidenceId: string) =>
    request<VerifyResult>(
      `/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/verify`,
      { method: "POST" },
      token,
    ),

  parseEvidence: (token: string, caseId: string, evidenceId: string) =>
    request<ParseResult>(
      `/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/parse`,
      { method: "POST" },
      token,
    ),

  getCustody: (token: string, caseId: string) =>
    request<CustodyEntry[]>(`/cases/${encodeURIComponent(caseId)}/custody`, {}, token),

  getTimeline: async (
    token: string,
    caseId: string,
    params?: { q?: string; host?: string; event_code?: string },
  ): Promise<TimelineEvent[]> => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set("q", params.q);
    if (params?.host) qs.set("host", params.host);
    if (params?.event_code) qs.set("event_code", params.event_code);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<{ items?: TimelineEvent[] } | TimelineEvent[]>(
      `/cases/${encodeURIComponent(caseId)}/timeline${suffix}`,
      {},
      token,
    );
    return Array.isArray(res) ? res : (res.items ?? []);
  },

  getEventSource: (token: string, caseId: string, eventUid: string) =>
    request<Record<string, unknown>>(
      `/cases/${encodeURIComponent(caseId)}/events/${encodeURIComponent(eventUid)}/source`,
      {},
      token,
    ),

  getEventLinks: (token: string, caseId: string, eventUid: string) =>
    request<Record<string, unknown>[]>(
      `/cases/${encodeURIComponent(caseId)}/events/${encodeURIComponent(eventUid)}/links`,
      {},
      token,
    ),

  investigate: (
    token: string,
    caseId: string,
    question: string,
    host?: string,
    event_code?: number,
  ) =>
    request<InvestigateResponse>(
      `/cases/${encodeURIComponent(caseId)}/ai/investigate`,
      {
        method: "POST",
        body: JSON.stringify({
          question,
          host: host || null,
          event_code: event_code ?? null,
        }),
      },
      token,
    ),

  listFindings: (token: string, caseId: string) =>
    request<Finding[]>(`/cases/${encodeURIComponent(caseId)}/findings`, {}, token),

  reviewFinding: (
    token: string,
    caseId: string,
    findingId: string,
    decision: "verified" | "rejected",
  ) =>
    request<Finding>(
      `/cases/${encodeURIComponent(caseId)}/findings/${encodeURIComponent(findingId)}/review`,
      { method: "POST", body: JSON.stringify({ decision }) },
      token,
    ),

  generateReport: (token: string, caseId: string, selectedEvidenceIds?: string[]) =>
    request<{ case_id: string; markdown: string; html: string; generated_at: string }>(
      `/cases/${encodeURIComponent(caseId)}/reports/generate`,
      {
        method: "POST",
        body: JSON.stringify({ selected_evidence_ids: selectedEvidenceIds ?? null }),
      },
      token,
    ),

  exportPackage: async (token: string, caseId: string, selectedEvidenceIds?: string[]) => {
    const res = await fetch(`${API_BASE}/cases/${encodeURIComponent(caseId)}/export`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ selected_evidence_ids: selectedEvidenceIds ?? null }),
    });
    if (!res.ok) {
      throw new ApiError(res.status, `Export failed (HTTP ${res.status})`);
    }
    return res.blob();
  },
};
