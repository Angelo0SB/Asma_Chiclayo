import axios from "axios";

import type {
  DailyPredictionsResponse,
  DashboardSummary,
  EtlSyncLogsPaginated,
  ExplainResponse,
  HealthResponse,
  HistoryDailyResponse,
  HistoryWeeklyResponse,
  ManualCasesRequest,
  ManualCasesResponse,
  SimulateRequest,
  SimulateResponse,
  SyncMinsaResponse,
  SyncWeatherRequest,
  SyncWeatherResponse,
  TipoEtl,
  WeeklyPredictionsResponse,
} from "../types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export interface ApiErrorInfo {
  status: number | null;
  message: string;
}

export function extractApiError(error: unknown): ApiErrorInfo {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? null;
    const data = error.response?.data as
      | { detail?: string | Array<{ msg?: string; loc?: unknown[] }> }
      | undefined;

    if (typeof data?.detail === "string" && data.detail.trim().length > 0) {
      return { status, message: data.detail };
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      const msgs = data.detail
        .map((item) => item.msg || "Dato inválido")
        .join("; ");
      return { status, message: msgs };
    }
    if (error.code === "ECONNABORTED") {
      return {
        status,
        message: "La solicitud excedió el tiempo de espera del servidor.",
      };
    }
    return {
      status,
      message:
        error.message || "Error de comunicación con la API epidemiológica.",
    };
  }
  if (error instanceof Error) {
    return { status: null, message: error.message };
  }
  return {
    status: null,
    message: "Ocurrió un error inesperado al consultar el servidor.",
  };
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary");
  return data;
}

export async function fetchDailyPredictions(
  days = 7,
  startDate?: string,
): Promise<DailyPredictionsResponse> {
  const { data } = await apiClient.get<DailyPredictionsResponse>(
    "/predictions/daily",
    {
      params: {
        days,
        ...(startDate ? { start_date: startDate } : {}),
      },
    },
  );
  return data;
}

export async function fetchWeeklyPredictions(
  weeks = 12,
): Promise<WeeklyPredictionsResponse> {
  const { data } = await apiClient.get<WeeklyPredictionsResponse>(
    "/predictions/weekly",
    {
      params: { weeks },
    },
  );
  return data;
}

export async function fetchDailyHistory(params: {
  start_date?: string;
  end_date?: string;
  include_2020?: boolean;
}): Promise<HistoryDailyResponse> {
  const { data } = await apiClient.get<HistoryDailyResponse>("/history/daily", {
    params,
  });
  return data;
}

export async function fetchWeeklyHistory(params: {
  start_date?: string;
  end_date?: string;
}): Promise<HistoryWeeklyResponse> {
  const { data } = await apiClient.get<HistoryWeeklyResponse>(
    "/history/weekly",
    { params },
  );
  return data;
}

export async function fetchExplainDaily(
  fecha: string,
  topN = 15,
): Promise<ExplainResponse> {
  const { data } = await apiClient.get<ExplainResponse>(
    `/explain/daily/${fecha}`,
    {
      params: { top_n: topN },
    },
  );
  return data;
}

export async function fetchExplainWeekly(
  fechaDomingo: string,
  topN = 15,
): Promise<ExplainResponse> {
  const { data } = await apiClient.get<ExplainResponse>(
    `/explain/weekly/${fechaDomingo}`,
    {
      params: { top_n: topN },
    },
  );
  return data;
}

export async function postSimulate(
  payload: SimulateRequest,
): Promise<SimulateResponse> {
  const { data } = await apiClient.post<SimulateResponse>(
    "/simulate",
    payload,
  );
  return data;
}

export async function postSyncWeather(
  payload?: SyncWeatherRequest,
): Promise<SyncWeatherResponse> {
  const { data } = await apiClient.post<SyncWeatherResponse>(
    "/sync/weather",
    payload ?? {},
    { timeout: 120000 },
  );
  return data;
}

export async function postSyncMinsa(
  force = false,
): Promise<SyncMinsaResponse> {
  const { data } = await apiClient.post<SyncMinsaResponse>(
    "/sync/minsa",
    { force },
    {
      params: { force },
      timeout: 600000,
    },
  );
  return data;
}

export async function fetchSyncLogs(
  page = 1,
  pageSize = 15,
  tipo?: TipoEtl | "",
): Promise<EtlSyncLogsPaginated> {
  const { data } = await apiClient.get<EtlSyncLogsPaginated>("/sync/logs", {
    params: {
      page,
      page_size: pageSize,
      ...(tipo ? { tipo } : {}),
    },
  });
  return data;
}

export async function postManualCases(
  payload: ManualCasesRequest,
): Promise<ManualCasesResponse> {
  const { data } = await apiClient.post<ManualCasesResponse>(
    "/cases/manual",
    payload,
  );
  return data;
}

export async function postUploadCasesCsv(
  file: File,
  allowOverrideOfficial = false,
): Promise<ManualCasesResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<ManualCasesResponse>(
    "/cases/upload-csv",
    formData,
    {
      params: { allow_override_official: allowOverrideOfficial },
    },
  );
  return data;
}
