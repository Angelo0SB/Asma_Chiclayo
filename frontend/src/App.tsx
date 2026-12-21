import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

import {
  extractApiError,
  fetchDashboardSummary,
  fetchHealth,
} from "./api/client";
import { AppShell, type NavTabId } from "./components/AppShell";
import { DashboardView } from "./views/DashboardView";
import { DataManagementView } from "./views/DataManagementView";
import { ForecastHistoryView } from "./views/ForecastHistoryView";
import { SimulatorView } from "./views/SimulatorView";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTabId>("dashboard");

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    refetchInterval: 60000,
  });

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: fetchDashboardSummary,
  });

  const summary = summaryQuery.data;
  const fallbackDailyDate = summary?.fecha_referencia ?? "2026-12-09";
  const fallbackWeeklyDate =
    summary?.semana_epidemiologica_actual?.fecha_domingo ?? "";

  return (
    <AppShell
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      health={healthQuery.data}
    >
      {activeTab === "dashboard" && (
        <DashboardView
          summary={summary}
          isLoading={summaryQuery.isLoading}
          isError={summaryQuery.isError}
          errorMessage={
            summaryQuery.isError
              ? extractApiError(summaryQuery.error).message
              : undefined
          }
          onRetry={() => void summaryQuery.refetch()}
        />
      )}

      {activeTab === "history" && (
        <ForecastHistoryView referenceDate={fallbackDailyDate} />
      )}

      {activeTab === "simulate" && (
        <SimulatorView
          defaultDailyDate={fallbackDailyDate}
          defaultWeeklyDate={fallbackWeeklyDate}
        />
      )}

      {activeTab === "data" && <DataManagementView summary={summary} />}
    </AppShell>
  );
}

export default App;
