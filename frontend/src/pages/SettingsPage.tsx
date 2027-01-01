import { useState } from "react";
import { CheckCircle2, Server, Shield, Sliders } from "lucide-react";

interface SettingsPageProps {
  username: string;
  backendHealthy: boolean | null;
  onNotify: (type: "success" | "error" | "info", message: string) => void;
}

export function SettingsPage({
  username,
  backendHealthy,
  onNotify,
}: SettingsPageProps) {
  const [utcDisplay, setUtcDisplay] = useState(
    () => localStorage.getItem("vdf_utc_display") !== "false",
  );
  const [strictCitation, setStrictCitation] = useState(
    () => localStorage.getItem("vdf_strict_citation") !== "false",
  );

  const handleSave = () => {
    localStorage.setItem("vdf_utc_display", String(utcDisplay));
    localStorage.setItem("vdf_strict_citation", String(strictCitation));
    onNotify("success", "Workstation display preferences saved locally.");
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#F4F7FC] sm:text-[24px]">
            Workstation Settings
          </h1>
          <p className="mt-0.5 text-[13px] text-[#94A8C5]">
            Inspect active session identity, backend connectivity, and local display preferences.
          </p>
        </div>
        <button
          type="button"
          onClick={handleSave}
          className="inline-flex min-h-[40px] items-center justify-center rounded-[6px] bg-[#168BFA] px-4 py-2 text-[13px] font-semibold text-[#050B18] hover:bg-[#27C7F5]"
        >
          Save preferences
        </button>
      </div>

      {/* Account & Session */}
      <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-5 space-y-4">
        <div className="flex items-center gap-2 text-[15px] font-semibold text-[#F4F7FC]">
          <Shield className="h-4 w-4 text-[#27C7F5]" />
          <h2>Account & Session</h2>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-[12px] text-[#94A8C5]">
              Authenticated Investigator
            </label>
            <input
              type="text"
              readOnly
              value={username}
              className="mt-1.5 h-10 w-full rounded-[6px] border border-[#21334F] bg-[#0A1426] px-3 font-mono text-[13px] text-[#F4F7FC]"
            />
          </div>
          <div>
            <label className="block text-[12px] text-[#94A8C5]">
              Session Mode
            </label>
            <input
              type="text"
              readOnly
              value="Bearer Token (Local-First)"
              className="mt-1.5 h-10 w-full rounded-[6px] border border-[#21334F] bg-[#0A1426] px-3 font-mono text-[13px] text-[#94A8C5]"
            />
          </div>
        </div>
      </div>

      {/* Display Preferences */}
      <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-5 space-y-4">
        <div className="flex items-center gap-2 text-[15px] font-semibold text-[#F4F7FC]">
          <Sliders className="h-4 w-4 text-[#27C7F5]" />
          <h2>Forensic Display Preferences</h2>
        </div>
        <label className="flex items-start justify-between gap-4 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3.5 cursor-pointer">
          <div>
            <p className="text-[13px] font-medium text-[#F4F7FC]">
              Display all timestamps in UTC (ISO-8601)
            </p>
            <p className="text-[12px] text-[#94A8C5]">
              Prevents timezone drift across multi-host timeline correlation.
            </p>
          </div>
          <input
            type="checkbox"
            checked={utcDisplay}
            onChange={(e) => setUtcDisplay(e.target.checked)}
            className="mt-1 h-4 w-4 accent-[#168BFA]"
          />
        </label>

        <label className="flex items-start justify-between gap-4 rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3.5 cursor-pointer">
          <div>
            <p className="text-[13px] font-medium text-[#F4F7FC]">
              Strict Citation Mode (AI Investigation)
            </p>
            <p className="text-[12px] text-[#94A8C5]">
              Highlight cited Evidence IDs and Timeline Event UIDs on every AI finding.
            </p>
          </div>
          <input
            type="checkbox"
            checked={strictCitation}
            onChange={(e) => setStrictCitation(e.target.checked)}
            className="mt-1 h-4 w-4 accent-[#168BFA]"
          />
        </label>
      </div>

      {/* System Health */}
      <div className="rounded-[12px] border border-[#21334F] bg-[#101C32] p-5 space-y-4">
        <div className="flex items-center gap-2 text-[15px] font-semibold text-[#F4F7FC]">
          <Server className="h-4 w-4 text-[#27C7F5]" />
          <h2>System & Audit Configuration</h2>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3.5">
            <p className="text-[12px] text-[#94A8C5]">Backend API Status</p>
            <div className="mt-1 flex items-center gap-2 text-[13px] font-medium text-[#F4F7FC]">
              <CheckCircle2
                className={`h-4 w-4 ${
                  backendHealthy === true
                    ? "text-[#22C58B]"
                    : backendHealthy === false
                      ? "text-[#F05252]"
                      : "text-[#F5A524]"
                }`}
              />
              <span>
                {backendHealthy === true
                  ? "Connected (/health OK)"
                  : backendHealthy === false
                    ? "Unreachable"
                    : "Checking..."}
              </span>
            </div>
          </div>
          <div className="rounded-[8px] border border-[#21334F] bg-[#0A1426] p-3.5">
            <p className="text-[12px] text-[#94A8C5]">Hash Algorithm</p>
            <p className="mt-1 font-mono text-[13px] text-[#F4F7FC]">
              SHA-256 (Web Crypto + Vault Core)
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
