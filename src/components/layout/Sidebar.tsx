import {
  Activity,
  AlertTriangle,
  Bell,
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  Info,
  LayoutDashboard,
  Sliders,
  Wrench,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { APP_NAME } from "@/config/constants";
import { cn } from "@/lib/utils";

export const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/sensors", label: "Sensor Monitoring", icon: Activity },
  { to: "/machine-status", label: "Machine Status (PLC/HMI)", icon: Cpu },
  { to: "/alarms", label: "Alarms", icon: Bell },
  {
    to: "/analytics",
    label: "Deep Learning Analytics",
    icon: BrainCircuit,
  },
  {
    to: "/failure-prediction",
    label: "Bosch Failure Prediction",
    icon: BrainCircuit,
  },
  {
    to: "/hydraulic-experiment",
    label: "UCI Hydraulic Experiment",
    icon: BrainCircuit,
  },
  { to: "/troubleshooting", label: "Troubleshooting", icon: Wrench },
  { to: "/settings", label: "Thresholds & Settings", icon: Sliders },
  { to: "/datasets", label: "Datasets", icon: Database },
  { to: "/about", label: "About & Limitations", icon: Info },
] as const;

export function Sidebar({
  collapsed,
  onToggleCollapse,
  activeAlarmsCount,
  mobileOpen,
  onCloseMobile,
}: {
  collapsed: boolean;
  onToggleCollapse: () => void;
  activeAlarmsCount: number;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        aria-label="Primary navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r border-border bg-card/95 backdrop-blur transition-all duration-200 lg:static lg:translate-x-0 no-print",
          collapsed ? "w-16" : "w-64",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-3">
          {!collapsed && (
            <div className="flex items-center gap-2 overflow-hidden">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-primary/40 bg-primary/15 text-primary">
                <Activity className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold uppercase tracking-wider text-foreground">
                  {APP_NAME}
                </p>
                <p className="truncate text-[10px] text-muted-foreground">
                  Monitoring Prototype
                </p>
              </div>
            </div>
          )}
          {collapsed && (
            <div className="mx-auto flex h-8 w-8 items-center justify-center rounded-md border border-primary/40 bg-primary/15 text-primary">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </div>
          )}
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden rounded p-1 text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:inline-flex"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-2">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={"end" in item ? item.end : false}
                onClick={onCloseMobile}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    isActive
                      ? "border border-primary/35 bg-primary/15 text-primary"
                      : "border border-transparent text-muted-foreground hover:bg-secondary hover:text-foreground",
                    collapsed && "justify-center px-2"
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!collapsed && <span className="truncate">{item.label}</span>}
                {!collapsed && item.to === "/alarms" && activeAlarmsCount > 0 && (
                  <span className="ml-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1.5 font-mono text-[10px] font-bold text-white">
                    {activeAlarmsCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="border-t border-border p-3">
            <div className="flex items-start gap-2 rounded-md border border-border bg-muted/40 p-2 text-[11px] text-muted-foreground">
              <AlertTriangle
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500"
                aria-hidden="true"
              />
              <span>
                Read-only monitoring UI. Does not control a CNC machine or
                bypass safety interlocks.
              </span>
            </div>
          </div>
        )}
      </aside>
    </>
  );
}

