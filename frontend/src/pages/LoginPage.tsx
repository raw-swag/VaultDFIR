import React, { useState } from "react";
import { Shield, Mail, Lock, Eye, EyeOff, AlertCircle, Loader2 } from "lucide-react";

interface LoginPageProps {
  onLogin: (username: string, password: string) => Promise<void>;
  error: string | null;
  loading: boolean;
}

export function LoginPage({ onLogin, error, loading }: LoginPageProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) return;
    await onLogin(username.trim(), password);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#050B18] px-4 py-8">
      <div className="w-full max-w-[420px] rounded-[12px] border border-[#21334F] bg-[#101C32] p-6 sm:p-8 shadow-2xl">
        {/* Logo & Tagline */}
        <div className="flex flex-col items-center text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-[10px] border border-[#168BFA]/40 bg-[#00315F] text-[#27C7F5]">
            <Shield className="h-6 w-6" />
          </div>
          <h1
            aria-label="VaultDFIR"
            className="text-[22px] font-bold tracking-tight text-[#F4F7FC]"
          >
            Vault<span className="text-[#168BFA]">DFIR</span>
          </h1>
          <p className="mt-1 text-[13px] text-[#94A8C5]">
            Every finding traceable. Every investigation reproducible.
          </p>
        </div>

        {/* Error Alert */}
        {error && (
          <div
            role="alert"
            className="mt-5 flex items-start gap-2.5 rounded-[8px] border border-[#F05252]/40 bg-[#331116] p-3 text-[13px] text-[#FCA5A5]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#F05252]" />
            <span>{error}</span>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="login-username"
              className="mb-1.5 block text-[12px] font-medium text-[#F4F7FC]"
            >
              Username or Investigator ID
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
              <input
                id="login-username"
                type="text"
                autoComplete="username"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="investigator"
                className="h-11 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-3 pl-9 text-[14px] text-[#F4F7FC] placeholder-[#94A8C5]/50 focus:border-[#168BFA] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="login-password"
              className="mb-1.5 block text-[12px] font-medium text-[#F4F7FC]"
            >
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#94A8C5]" />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="h-11 w-full rounded-[6px] border border-[#21334F] bg-[#050B18] pr-10 pl-9 text-[14px] text-[#F4F7FC] placeholder-[#94A8C5]/50 focus:border-[#168BFA] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((s) => !s)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute top-1/2 right-2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded text-[#94A8C5] hover:text-[#F4F7FC]"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading || !username.trim() || !password}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-[6px] bg-[#168BFA] px-4 text-[14px] font-semibold text-[#050B18] transition-colors duration-100 hover:bg-[#27C7F5] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Authenticating...
              </>
            ) : (
              "Sign in to workstation"
            )}
          </button>
        </form>

        {/* Footer Metadata */}
        <div className="mt-6 flex items-center justify-between border-t border-[#21334F] pt-4 font-mono text-[11px] text-[#94A8C5]">
          <span>Local-First DFIR</span>
          <span>Audit Active</span>
        </div>
      </div>
    </div>
  );
}
