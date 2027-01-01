import React, { useState } from "react";
import {
  LayoutDashboard,
  FolderKanban,
  ShieldCheck,
  Clock,
  Link2,
  Bot,
  FileText,
  Settings,
  LogOut,
  Search,
  Bell,
  HelpCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  X,
  ChevronDown,
  Shield,
} from "lucide-react";
import type { CaseItem } from "../../api/client";
import { getInitials } from "../../utils/format";

export type NavTab =
  | "dashboard"
  | "cases"
  | "evidence"
  | "timeline"
  | "custody"
  | "ai"
  | "reports"
  | "settings";

interface NavItem {
  id: NavTab;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "cases", label: "Cases", icon: FolderKanban },
  { id: "evidence", label: "Evidence & Vault", icon: ShieldCheck },
  { id: "timeline", label: "Timeline & Events", icon: Clock },
  { id: "custody", label: "Chain of Custody", icon: Link2 },
  { id: "ai", label: "AI Investigation", icon: Bot },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

interface AppShellProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  cases: CaseItem[];
  activeCaseId: string;
  onSelectCase: (caseId: string) => void;
  username: string;
  onLogout: () => void;
  globalSearch: string;
  onGlobalSearchChange: (q: string) => void;
  backendHealthy: boolean | null;
  children: React.ReactNode;
}

export function AppShell({
  activeTab,
  onSelectTab,
  cases,
  activeCaseId,
  onSelectCase,
  username,
  onLogout,
  globalSearch,
  onGlobalSearchChange,
  backendHealthy,
  children,
}: AppShellProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const initials = getInitials(username);
  const activeCase = cases.find((c) => c.case_id === activeCaseId);

  const handleNavClick = (tab: NavTab) => {
    onSelectTab(tab);
    setMobileMenuOpen(false);
  };

  return (
    <div className="flex min-h-screen bg-[#050B18] text-[#F4F7FC]">
      {/* Desktop Persistent Sidebar */}
      <aside
        aria-label="Primary navigation"
        className={`hidden lg:flex flex-col shrink-0 border-r border-[#21334F] bg-[#091326] transition-[width] duration-150 ${
          sidebarCollapsed ? "w-[68px]" : "w-[240px]"
        }`}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-[#21334F] px-3.5">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[8px] border border-[#168BFA]/40 bg-[#00315F] text-[#27C7F5]">
              <Shield className="h-4 w-4" />
            </div>
            {!sidebarCollapsed && (
              <span className="text-[16px] font-bold tracking-tight text-[#F4F7FC] whitespace-nowrap">
                Vault<span className="text-[#168BFA]">DFIR</span>
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => setSidebarCollapsed((c) => !c)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[#94A8C5] transition-colors duration-100 hover:bg-[#14243D] hover:text-[#F4F7FC]"
          >
            {sidebarCollapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1 p-2.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavClick(item.id)}
                title={sidebarCollapsed ? item.label : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`flex w-full items-center gap-3 rounded-[8px] px-3 py-2.5 text-[13px] font-medium transition-colors duration-100 ${
                  isActive
                    ? "border border-[#168BFA]/40 bg-[#00315F]/70 text-[#F4F7FC]"
                    : "border border-transparent text-[#94A8C5] hover:bg-[#14243D]/70 hover:text-[#F4F7FC]"
                } ${sidebarCollapsed ? "justify-center px-0" : ""}`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? "text-[#27C7F5]" : "text-[#94A8C5]"
                  }`}
                />
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {/* User Footer */}
        <div className="border-t border-[#21334F] p-3">
          <div
            className={`flex items-center gap-2.5 ${
              sidebarCollapsed ? "justify-center" : ""
            }`}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#21334F] bg-[#14243D] text-[12px] font-semibold text-[#27C7F5]">
              {initials}
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-medium text-[#F4F7FC]">
                  {username}
                </p>
                <p className="truncate text-[11px] text-[#94A8C5]">
                  DFIR Investigator
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onLogout}
            title="Sign out"
            className={`mt-2.5 flex w-full items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-[12px] font-medium text-[#94A8C5] transition-colors duration-100 hover:bg-[#14243D] hover:text-[#F4F7FC] ${
              sidebarCollapsed ? "justify-center px-0" : ""
            }`}
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>Sign out</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Slide-Out Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#050B18]/80 backdrop-blur-[2px]"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 flex w-[260px] flex-col border-r border-[#21334F] bg-[#091326]">
            <div className="flex h-14 items-center justify-between border-b border-[#21334F] px-4">
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-[6px] border border-[#168BFA]/40 bg-[#00315F] text-[#27C7F5]">
                  <Shield className="h-4 w-4" />
                </div>
                <span className="text-[15px] font-bold text-[#F4F7FC]">
                  Vault<span className="text-[#168BFA]">DFIR</span>
                </span>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="flex h-10 w-10 items-center justify-center rounded-[6px] text-[#94A8C5] hover:bg-[#14243D] hover:text-[#F4F7FC]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNavClick(item.id)}
                    className={`flex min-h-[44px] w-full items-center gap-3 rounded-[8px] px-3 py-2.5 text-[14px] font-medium ${
                      isActive
                        ? "border border-[#168BFA]/40 bg-[#00315F]/70 text-[#F4F7FC]"
                        : "text-[#94A8C5] hover:bg-[#14243D] hover:text-[#F4F7FC]"
                    }`}
                  >
                    <Icon
                      className={`h-4 w-4 ${
                        isActive ? "text-[#27C7F5]" : "text-[#94A8C5]"
                      }`}
                    />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
            <div className="border-t border-[#21334F] p-3">
              <button
                type="button"
                onClick={onLogout}
                className="flex min-h-[44px] w-full items-center gap-3 rounded-[8px] px-3 py-2 text-[14px] font-medium text-[#94A8C5] hover:bg-[#14243D] hover:text-[#F4F7FC]"
              >
                <LogOut className="h-4 w-4" />
                <span>Sign out ({username})</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Desktop Top Utility Bar */}
        <header className="hidden lg:flex h-16 shrink-0 items-center justify-between gap-4 border-b border-[#21334F] bg-[#0A1426] px-6">
          {/* Global Search */}
          <div className="relative max-w-md flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
            <input
              type="search"
              value={globalSearch}
              onChange={(e) => onGlobalSearchChange(e.target.value)}
              placeholder="Search SHA-256, Evidence ID, host, or event..."
              aria-label="Global forensic search"
              className="h-9 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-10 pl-9 text-[13px] text-[#F4F7FC] placeholder-[#94A8C5]/70 focus:border-[#168BFA] focus:outline-none"
            />
            <kbd className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 rounded border border-[#21334F] bg-[#101C32] px-1.5 py-0.5 font-mono text-[10px] text-[#94A8C5]">
              ⌘K
            </kbd>
          </div>

          {/* Right Controls: Active Case Selector + Utility Icons */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 rounded-[6px] border border-[#21334F] bg-[#101C32] px-3 py-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  backendHealthy === true
                    ? "bg-[#22C58B]"
                    : backendHealthy === false
                      ? "bg-[#F05252]"
                      : "bg-[#F5A524]"
                }`}
                title={
                  backendHealthy === true
                    ? "Backend connected"
                    : backendHealthy === false
                      ? "Backend unreachable"
                      : "Checking backend"
                }
              />
              <span className="text-[11px] font-medium text-[#94A8C5]">
                Active Case:
              </span>
              <div className="relative">
                <select
                  aria-label="Active case selector"
                  value={activeCaseId}
                  onChange={(e) => onSelectCase(e.target.value)}
                  className="appearance-none bg-transparent pr-5 font-mono text-[12px] font-medium text-[#F4F7FC] focus:outline-none"
                >
                  {cases.length === 0 ? (
                    <option value="" className="bg-[#101C32]">
                      No cases available
                    </option>
                  ) : (
                    cases.map((c) => (
                      <option
                        key={c.case_id}
                        value={c.case_id}
                        className="bg-[#101C32] text-[#F4F7FC]"
                      >
                        {c.case_id} — {c.title}
                      </option>
                    ))
                  )}
                </select>
                <ChevronDown className="pointer-events-none absolute top-1/2 right-0 h-3.5 w-3.5 -translate-y-1/2 text-[#94A8C5]" />
              </div>
            </div>

            <button
              type="button"
              onClick={() => onSelectTab("custody")}
              aria-label="Chain of custody notifications"
              title="View Chain of Custody"
              className="flex h-9 w-9 items-center justify-center rounded-[6px] border border-[#21334F] bg-[#101C32] text-[#94A8C5] transition-colors duration-100 hover:bg-[#14243D] hover:text-[#F4F7FC]"
            >
              <Bell className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => onSelectTab("settings")}
              aria-label="Workstation settings and status"
              title="Workstation Settings"
              className="flex h-9 w-9 items-center justify-center rounded-[6px] border border-[#21334F] bg-[#101C32] text-[#94A8C5] transition-colors duration-100 hover:bg-[#14243D] hover:text-[#F4F7FC]"
            >
              <HelpCircle className="h-4 w-4" />
            </button>

            <div className="flex h-9 items-center gap-2 rounded-[6px] border border-[#21334F] bg-[#101C32] px-2.5">
              <span className="text-[12px] font-semibold text-[#27C7F5]">
                {initials}
              </span>
            </div>
          </div>
        </header>

        {/* Mobile Top Bar */}
        <header className="flex lg:hidden flex-col border-b border-[#21334F] bg-[#0A1426]">
          <div className="flex h-14 items-center justify-between px-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
                className="flex h-11 w-11 items-center justify-center rounded-[6px] border border-[#21334F] bg-[#101C32] text-[#F4F7FC]"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-[6px] border border-[#168BFA]/40 bg-[#00315F] text-[#27C7F5]">
                  <Shield className="h-4 w-4" />
                </div>
                <span className="text-[15px] font-bold text-[#F4F7FC]">
                  Vault<span className="text-[#168BFA]">DFIR</span>
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onSelectTab("custody")}
                aria-label="Custody log"
                className="flex h-11 w-11 items-center justify-center rounded-[6px] border border-[#21334F] bg-[#101C32] text-[#94A8C5]"
              >
                <Bell className="h-4 w-4" />
              </button>
              <div className="flex h-10 w-10 items-center justify-center rounded-full border border-[#21334F] bg-[#14243D] text-[12px] font-semibold text-[#27C7F5]">
                {initials}
              </div>
            </div>
          </div>

          {/* Mobile Active Case Bar */}
          <div className="flex items-center justify-between gap-2 border-t border-[#21334F]/70 bg-[#050B18] px-3 py-2">
            <div className="flex min-w-0 flex-1 items-center gap-2">
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${
                  backendHealthy === true
                    ? "bg-[#22C58B]"
                    : backendHealthy === false
                      ? "bg-[#F05252]"
                      : "bg-[#F5A524]"
                }`}
              />
              <select
                aria-label="Mobile active case selector"
                value={activeCaseId}
                onChange={(e) => onSelectCase(e.target.value)}
                className="min-w-0 flex-1 truncate bg-transparent font-mono text-[12px] text-[#F4F7FC] focus:outline-none"
              >
                {cases.length === 0 ? (
                  <option value="" className="bg-[#101C32]">
                    No cases
                  </option>
                ) : (
                  cases.map((c) => (
                    <option
                      key={c.case_id}
                      value={c.case_id}
                      className="bg-[#101C32] text-[#F4F7FC]"
                    >
                      {c.case_id} · {c.title}
                    </option>
                  ))
                )}
              </select>
            </div>
            {activeCase && (
              <span className="shrink-0 text-[11px] text-[#94A8C5]">
                {cases.length} {cases.length === 1 ? "case" : "cases"}
              </span>
            )}
          </div>
        </header>

        {/* Main Workspace Canvas */}
        <main className="flex-1 overflow-x-hidden p-4 sm:p-6">
          <div className="mx-auto max-w-[1440px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
