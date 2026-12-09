import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { ThemeProvider } from "@/hooks/useTheme";
import { ToastProvider } from "@/hooks/useToast";
import { AboutPage } from "@/pages/AboutPage";
import { AlarmsPage } from "@/pages/AlarmsPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { DatasetsPage } from "@/pages/DatasetsPage";
import { FailurePredictionPage } from "@/pages/FailurePredictionPage";
import { HydraulicAnalyticsPage } from "@/pages/HydraulicAnalyticsPage";
import { MachineStatusPage } from "@/pages/MachineStatusPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { SensorMonitoringPage } from "@/pages/SensorMonitoringPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { TroubleshootingPage } from "@/pages/TroubleshootingPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <Routes>
              <Route element={<AppShell />}>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/sensors" element={<SensorMonitoringPage />} />
                <Route
                  path="/machine-monitoring"
                  element={<SensorMonitoringPage />}
                />
                <Route
                  path="/machine-status"
                  element={<MachineStatusPage />}
                />
                <Route path="/alarms" element={<AlarmsPage />} />
                <Route path="/failure-prediction" element={<FailurePredictionPage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route
                  path="/hydraulic-experiment"
                  element={<HydraulicAnalyticsPage />}
                />
                <Route path="/troubleshooting" element={<TroubleshootingPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/datasets" element={<DatasetsPage />} />
                <Route path="/about" element={<AboutPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </QueryClientProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;

