import {
  AlertTriangle,
  CheckCircle2,
  Info,
  OctagonAlert,
  X,
} from "lucide-react";
import { useToast, type ToastVariant } from "@/hooks/useToast";
import { cn } from "@/lib/utils";
import { Button } from "./ui";

const VARIANT_STYLES: Record<ToastVariant, string> = {
  default: "border-border bg-card text-foreground",
  success:
    "border-emerald-500/50 bg-emerald-950/90 text-emerald-100 dark:bg-emerald-950/95",
  warning:
    "border-amber-500/50 bg-amber-950/90 text-amber-100 dark:bg-amber-950/95",
  error: "border-red-500/50 bg-red-950/90 text-red-100 dark:bg-red-950/95",
  info: "border-blue-500/50 bg-blue-950/90 text-blue-100 dark:bg-blue-950/95",
};

function ToastIcon({ variant }: { variant: ToastVariant }) {
  switch (variant) {
    case "success":
      return <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />;
    case "warning":
      return <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />;
    case "error":
      return <OctagonAlert className="h-4 w-4 text-red-400" aria-hidden="true" />;
    default:
      return <Info className="h-4 w-4 text-blue-400" aria-hidden="true" />;
  }
}

export function Toaster() {
  const { toasts, dismiss } = useToast();
  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 no-print"
      aria-live="polite"
    >
      {toasts.map((item) => (
        <div
          key={item.id}
          className={cn(
            "flex items-start justify-between gap-3 rounded-lg border p-3 shadow-xl",
            VARIANT_STYLES[item.variant]
          )}
        >
          <div className="flex items-start gap-2.5">
            <div className="mt-0.5 shrink-0">
              <ToastIcon variant={item.variant} />
            </div>
            <div className="text-xs">
              <p className="font-semibold">{item.title}</p>
              {item.description && (
                <p className="mt-0.5 opacity-90">{item.description}</p>
              )}
              {item.retryAction && (
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-2 h-7 text-xs"
                  onClick={() => {
                    item.retryAction?.();
                    dismiss(item.id);
                  }}
                >
                  Retry
                </Button>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={() => dismiss(item.id)}
            aria-label="Dismiss notification"
            className="rounded p-0.5 opacity-75 hover:opacity-100"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}

