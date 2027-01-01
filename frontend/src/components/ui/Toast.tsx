import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

export interface ToastMessage {
  id: string;
  type: "success" | "error" | "info";
  message: string;
}

export function ToastContainer({
  toasts,
  onDismiss,
}: {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}) {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed right-4 bottom-4 z-50 flex max-w-sm flex-col gap-2"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`flex items-start gap-2.5 rounded-[8px] border px-3.5 py-2.5 text-[13px] shadow-lg ${
            t.type === "success"
              ? "border-[#22C58B]/40 bg-[#0B2922] text-[#7EE6BA]"
              : t.type === "error"
                ? "border-[#F05252]/40 bg-[#331116] text-[#FCA5A5]"
                : "border-[#168BFA]/40 bg-[#14243D] text-[#F4F7FC]"
          }`}
        >
          {t.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#22C58B]" />
          ) : t.type === "error" ? (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#F05252]" />
          ) : (
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#27C7F5]" />
          )}
          <span className="flex-1">{t.message}</span>
          <button
            type="button"
            onClick={() => onDismiss(t.id)}
            aria-label="Dismiss notification"
            className="rounded p-0.5 opacity-70 hover:opacity-100"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}
