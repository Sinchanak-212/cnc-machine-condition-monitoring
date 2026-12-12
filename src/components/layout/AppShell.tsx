import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Toaster } from "@/components/common/Toaster";
import { APP_NAME } from "@/config/constants";
import { useActiveAlarms } from "@/hooks/useActiveAlarms";
import { useHealth } from "@/hooks/useHealth";
import { useMachineStatus } from "@/hooks/useMachineStatus";
import { useSensorsCurrent } from "@/hooks/useSensorsCurrent";
import { AlarmBanner } from "./AlarmBanner";
import { DemoBanner } from "./DemoBanner";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

const ROUTE_TITLES: Record<string, string> = {
  "/": "Overview",
  "/sensors": "Sensor Monitoring",
  "/machine-monitoring": "Sensor Monitoring",
  "/machine-status": "Machine Status (PLC / HMI View)",
  "/alarms": "Alarms & Audit Trail",
  "/failure-prediction": "Bosch Failure Prediction",
  "/analytics": "Deep Learning Analytics",
  "/hydraulic-experiment": "UCI Hydraulic Experiment",
  "/troubleshooting": "Troubleshooting & Safety",
  "/settings": "Thresholds & Settings",
  "/datasets": "Datasets",
  "/about": "About & Limitations",
};

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const activeAlarmsQuery = useActiveAlarms();
  const machineStatusQuery = useMachineStatus();
  const sensorsCurrentQuery = useSensorsCurrent();
  const healthQuery = useHealth();

  const activeAlarms = activeAlarmsQuery.data?.items ?? [];
  const unacknowledgedCount = activeAlarms.filter((alarm) => !alarm.acknowledged).length;
  const pageTitle = ROUTE_TITLES[location.pathname] ?? APP_NAME;
  const dataSource =
    sensorsCurrentQuery.data?.source ?? machineStatusQuery.data?.data_source;
  const lastUpdated =
    sensorsCurrentQuery.data?.as_of ?? machineStatusQuery.data?.as_of;

  const demoMode = healthQuery.data?.demo_mode ?? false;
  const simulatorRunning = healthQuery.data?.simulator_running ?? false;

  return (
    <div className="flex min-h-screen w-full bg-background text-foreground">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        activeAlarmsCount={activeAlarms.length}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          pageTitle={pageTitle}
          dataSource={dataSource}
          lastUpdated={lastUpdated}
          unacknowledgedCount={unacknowledgedCount}
          onOpenMobileNav={() => setMobileOpen(true)}
        />
        <DemoBanner demoMode={demoMode} simulatorRunning={simulatorRunning} />
        <AlarmBanner alarms={activeAlarms} />
        <main className="flex-1 p-4 md:p-6">
          <div className="mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>
      </div>

      <Toaster />
    </div>
  );
}

