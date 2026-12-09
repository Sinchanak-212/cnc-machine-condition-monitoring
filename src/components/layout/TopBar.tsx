import {
  Bell,
  Clock,
  Menu,
  Moon,
  Sun,
  Wifi,
  WifiOff,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { DataSource } from "@/api/types";
import { DataSourceBadge } from "@/components/common/DataSourceBadge";
import { ENV } from "@/config/env";
import { useHealth } from "@/hooks/useHealth";
import { useTheme } from "@/hooks/useTheme";
import { cn, formatShortTime } from "@/lib/utils";

export function TopBar({
  pageTitle,
  dataSource,
  lastUpdated,
  unacknowledgedCount,
  onOpenMobileNav,
}: {
  pageTitle: string;
  dataSource?: DataSource;
  lastUpdated?: string;
  unacknowledgedCount: number;
  onOpenMobileNav: () => void;
}) {
  const { theme, toggleTheme } = useTheme();
  const healthQuery = useHealth();

  const backendHealthy = healthQuery.isSuccess && !healthQuery.isError;
  const backendLoading = !ENV.USE_MOCK && healthQuery.isLoading;

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/90 px-4 backdrop-blur no-print">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
          className="inline-flex rounded p-1.5 text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <h1 className="truncate text-sm font-semibold tracking-tight text-foreground sm:text-base">
          {pageTitle}
        </h1>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <DataSourceBadge source={dataSource} />

        <div
          className={cn(
            "hidden items-center gap-1.5 rounded border px-2 py-1 text-xs md:inline-flex",
            ENV.USE_MOCK
              ? "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300"
              : backendLoading
              ? "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300"
              : backendHealthy
              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
              : "border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300"
          )}
          role="status"
          title={
            ENV.USE_MOCK
              ? "Using local frontend mock adapter"
              : backendHealthy
              ? `FastAPI backend reachable (${healthQuery.data?.status ?? "ok"})`
              : "FastAPI backend unreachable"
          }
        >
          {ENV.USE_MOCK || backendHealthy ? (
            <Wifi className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>
            {ENV.USE_MOCK
              ? "Backend: Mock"
              : backendLoading
              ? "Backend: Checking"
              : backendHealthy
              ? "Backend: Connected"
              : "Backend: Offline"}
          </span>
        </div>

        <div
          className="hidden items-center gap-1.5 font-mono text-xs text-muted-foreground sm:inline-flex"
          title="Last telemetry update"
        >
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{formatShortTime(lastUpdated)}</span>
        </div>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={
            theme === "dark" ? "Switch to light theme" : "Switch to dark theme"
          }
          className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-background text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {theme === "dark" ? (
            <Sun className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Moon className="h-4 w-4" aria-hidden="true" />
          )}
        </button>

        <Link
          to="/alarms"
          aria-label={`Alarms (${unacknowledgedCount} unacknowledged)`}
          className={cn(
            "relative inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-background hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            unacknowledgedCount > 0
              ? "border-red-500/50 text-red-500 dark:text-red-400"
              : "text-muted-foreground"
          )}
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
          {unacknowledgedCount > 0 && (
            <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 font-mono text-[10px] font-bold text-white">
              {unacknowledgedCount}
            </span>
          )}
        </Link>
      </div>
    </header>
  );
}

