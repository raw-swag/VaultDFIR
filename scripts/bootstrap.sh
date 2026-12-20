#!/usr/bin/env bash
# Check presence and versions of required VaultDFIR development tools.
# Never installs anything silently.
set -euo pipefail

check_tool() {
  local name="$1"
  local cmd="$2"
  if command -v "$name" >/dev/null 2>&1; then
    printf '[OK]      %-12s %s\n' "$name" "$($cmd 2>&1 | head -n 1)"
  else
    printf '[MISSING] %-12s (not found in PATH)\n' "$name"
  fi
}

echo "VaultDFIR toolchain check:"
check_tool git "git --version"
check_tool rustc "rustc --version"
check_tool cargo "cargo --version"
check_tool python3 "python3 --version"
check_tool uv "uv --version"
check_tool node "node --version"
check_tool npm "npm --version"
check_tool docker "docker --version"
check_tool gitleaks "gitleaks version"
