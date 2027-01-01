import React from "react";

export type BadgeVariant =
  | "verified"
  | "failed"
  | "processing"
  | "pending"
  | "critical"
  | "warning"
  | "info"
  | "neutral";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  verified: "bg-[#0B2922] text-[#7EE6BA] border-[#22C58B]/30",
  failed: "bg-[#331116] text-[#FCA5A5] border-[#F05252]/30",
  critical: "bg-[#331116] text-[#FCA5A5] border-[#F05252]/40",
  processing: "bg-[#2B1E08] text-[#FCD074] border-[#F5A524]/30",
  warning: "bg-[#2B1E08] text-[#FCD074] border-[#F5A524]/30",
  pending: "bg-[#14243D] text-[#94A8C5] border-[#21334F]",
  info: "bg-[#00315F] text-[#D5E3FF] border-[#168BFA]/30",
  neutral: "bg-[#14243D] text-[#94A8C5] border-[#21334F]",
};

interface BadgeProps {
  variant?: BadgeVariant;
  children: React.ReactNode;
  className?: string;
  dot?: boolean;
}

export function Badge({
  variant = "neutral",
  children,
  className = "",
  dot = false,
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-[4px] border px-2 py-0.5 text-[11px] font-semibold tracking-[0.2px] whitespace-nowrap ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {dot && (
        <span
          className={`h-1.5 w-1.5 rounded-full ${
            variant === "verified"
              ? "bg-[#22C58B]"
              : variant === "failed" || variant === "critical"
                ? "bg-[#F05252]"
                : variant === "processing" || variant === "warning"
                  ? "bg-[#F5A524]"
                  : variant === "info"
                    ? "bg-[#27C7F5]"
                    : "bg-[#94A8C5]"
          }`}
        />
      )}
      {children}
    </span>
  );
}
