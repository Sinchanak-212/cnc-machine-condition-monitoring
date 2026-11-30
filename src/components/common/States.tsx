import { AlertCircle, Inbox, RefreshCw } from "lucide-react";
import { normalizeApiError } from "@/api/client";
import { cn } from "@/lib/utils";
import { Button, Card, CardContent } from "./ui";

export function PanelSkeleton({
  rows = 3,
  className,
}: {
  rows?: number;
  className?: string;
}) {
  return (
    <Card className={cn("animate-pulse", className)}>
      <CardContent className="space-y-3 p-4">
        <div className="h-4 w-1/3 rounded bg-muted" />
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-8 w-full rounded bg-muted/70" />
        ))}
      </CardContent>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  icon,
  action,
  className,
}: {
  title: string;
  description?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-6 text-center",
        className
      )}
    >
      <div className="mb-2 text-muted-foreground">
        {icon ?? <Inbox className="h-7 w-7" aria-hidden="true" />}
      </div>
      <p className="text-sm font-medium text-foreground">{title}</p>
      {description && (
        <p className="mt-1 max-w-md text-xs text-muted-foreground">
          {description}
        </p>
      )}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Unable to load data",
  error,
  onRetry,
  className,
}: {
  title?: string;
  error: unknown;
  onRetry?: () => void;
  className?: string;
}) {
  const normalized = normalizeApiError(error, true);

  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-start justify-between gap-3 rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-sm",
        className
      )}
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle
          className="mt-0.5 h-4 w-4 shrink-0 text-red-500 dark:text-red-400"
          aria-hidden="true"
        />
        <div>
          <p className="font-semibold text-red-700 dark:text-red-300">{title}</p>
          <p className="mt-0.5 text-xs text-red-600/90 dark:text-red-300/90">
            [{normalized.code}] {normalized.message}
          </p>
        </div>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </Button>
      )}
    </div>
  );
}

