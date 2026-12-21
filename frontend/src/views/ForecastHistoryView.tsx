import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, Info, RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  extractApiError,
  fetchDailyHistory,
  fetchDailyPredictions,
  fetchWeeklyHistory,
  fetchWeeklyPredictions,
} from "../api/client";
import { RiskSemaphoreBadge } from "../components/RiskSemaphoreBadge";
import type { EscalaTemporal } from "../types/api";
import {
  formatIsoDateShort,
  formatNumber,
  OFFICIAL_THRESHOLDS,
} from "../utils/epidemiology";

interface ForecastHistoryViewProps {
  referenceDate: string;
  onSelectExplainDaily: (fecha: string) => void;
  onSelectExplainWeekly: (fechaDomingo: string) => void;
}

type PresetRange = "30d" | "90d" | "1y" | "all";

function shiftIsoDays(isoDate: string, deltaDays: number): string {
  const dt = new Date(`${isoDate.slice(0, 10)}T12:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + deltaDays);
  return dt.toISOString().slice(0, 10);
}

export function ForecastHistoryView({
  referenceDate,
  onSelectExplainDaily,
  onSelectExplainWeekly,
}: ForecastHistoryViewProps) {
  const [escala, setEscala] = useState<EscalaTemporal>("DIARIA");
  const [preset, setPreset] = useState<PresetRange>("90d");
  const [startDate, setStartDate] = useState<string>(() =>
    shiftIsoDays(referenceDate, -89),
  );
  const [endDate, setEndDate] = useState<string>(() =>
    shiftIsoDays(referenceDate, 7),
  );
  const [include2020, setInclude2020] = useState<boolean>(true);
  const rangeOverlaps2020 =
    startDate <= "2020-12-31" && endDate >= "2020-01-01";
  const effectiveInclude2020 = rangeOverlaps2020 && include2020;

  const applyPreset = (p: PresetRange) => {
    setPreset(p);
    if (p === "30d") {
      setStartDate(shiftIsoDays(referenceDate, -29));
      setEndDate(shiftIsoDays(referenceDate, 7));
    } else if (p === "90d") {
      setStartDate(shiftIsoDays(referenceDate, -89));
      setEndDate(shiftIsoDays(referenceDate, 7));
    } else if (p === "1y") {
      setStartDate(shiftIsoDays(referenceDate, -364));
      setEndDate(shiftIsoDays(referenceDate, 7));
    } else {
      setStartDate("2017-01-01");
      setEndDate(shiftIsoDays(referenceDate, 7));
    }
  };

  const dailyHistoryQuery = useQuery({
    queryKey: ["history-daily", startDate, endDate, effectiveInclude2020],
    queryFn: () =>
      fetchDailyHistory({
        start_date: startDate,
        end_date: endDate,
        include_2020: effectiveInclude2020,
      }),
    enabled: escala === "DIARIA",
  });

  const weeklyHistoryQuery = useQuery({
    queryKey: ["history-weekly", startDate, endDate],
    queryFn: () =>
      fetchWeeklyHistory({
        start_date: startDate,
        end_date: endDate,
      }),
    enabled: escala === "SEMANAL",
  });

  const dailyForecastQuery = useQuery({
    queryKey: ["predictions-daily-7"],
    queryFn: () => fetchDailyPredictions(7),
    enabled: escala === "DIARIA",
  });

  const weeklyForecastQuery = useQuery({
    queryKey: ["predictions-weekly-12"],
    queryFn: () => fetchWeeklyPredictions(12),
    enabled: escala === "SEMANAL",
  });

  const chartData = useMemo(() => {
    if (escala === "DIARIA") {
      return (dailyHistoryQuery.data?.registros ?? []).map((r) => ({
        fecha: r.fecha,
        label: formatIsoDateShort(r.fecha),
        real: r.asma_real,
        prediccion: r.prediccion,
        excluido2020: r.excluido_modelado_covid19,
        modoInercia: r.modo_inercia ?? "—",
        fuenteAsma: r.fuente_asma,
      }));
    }
    return (weeklyHistoryQuery.data?.semanas ?? []).map((w) => ({
      fecha: w.fecha_domingo,
      label: `SE ${w.semana_iso}/${String(w.anio_iso).slice(2)}`,
      real: w.asma_real_semanal,
      prediccion: w.prediccion,
      excluido2020: false,
      modoInercia: w.modo_inercia,
      fuenteAsma: `${w.asma_dias_observados}/7 días`,
    }));
  }, [escala, dailyHistoryQuery.data, weeklyHistoryQuery.data]);

  const span2020 = useMemo(() => {
    if (escala !== "DIARIA" || !effectiveInclude2020) return null;
    const rows2020 = chartData.filter((d) => d.excluido2020);
    if (rows2020.length === 0) return null;
    return {
      x1: rows2020[0].fecha,
      x2: rows2020[rows2020.length - 1].fecha,
    };
  }, [escala, effectiveInclude2020, chartData]);

  const thresholds = OFFICIAL_THRESHOLDS[escala];
  const activeQuery =
    escala === "DIARIA" ? dailyHistoryQuery : weeklyHistoryQuery;
  const errInfo = activeQuery.isError
    ? extractApiError(activeQuery.error)
    : null;

  return (
    <div className="space-y-6">
      {/* Controles de escala y rango */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="text-base font-bold text-[#0F2942]">
              Pronóstico 7 Días y Serie Histórica (2017–2026)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Comparación interactiva entre atenciones reales (MINSA / GERESA) y estimaciones de{" "}
              <strong className="text-slate-700">LightGBM Poisson</strong>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setEscala("DIARIA")}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  escala === "DIARIA"
                    ? "bg-[#0F2942] text-white shadow-sm"
                    : "text-slate-700 hover:text-slate-900"
                }`}
              >
                Escala Diaria
              </button>
              <button
                type="button"
                onClick={() => setEscala("SEMANAL")}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  escala === "SEMANAL"
                    ? "bg-[#0F2942] text-white shadow-sm"
                    : "text-slate-700 hover:text-slate-900"
                }`}
              >
                Semana Epidemiológica (Lun–Dom)
              </button>
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-slate-100 pt-4">
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                { id: "30d", label: "Últimos 30 días" },
                { id: "90d", label: "Últimos 90 días" },
                { id: "1y", label: "Último año" },
                { id: "all", label: "Todo 2017–2026" },
              ] as const
            ).map((btn) => (
              <button
                key={btn.id}
                type="button"
                onClick={() => applyPreset(btn.id)}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                  preset === btn.id
                    ? "border-[#0F766E] bg-teal-50 text-teal-900"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {btn.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <label className="flex flex-col gap-1 font-medium text-slate-600">
              Desde
              <input
                type="date"
                value={startDate}
                onChange={(e) => {
                  setPreset("all");
                  setStartDate(e.target.value);
                }}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
              />
            </label>
            <label className="flex flex-col gap-1 font-medium text-slate-600">
              Hasta
              <input
                type="date"
                value={endDate}
                onChange={(e) => {
                  setPreset("all");
                  setEndDate(e.target.value);
                }}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
              />
            </label>
          </div>

          {escala === "DIARIA" && (
            <label
              className={`ml-auto inline-flex items-center gap-2 text-xs font-medium ${
                rangeOverlaps2020
                  ? "cursor-pointer text-slate-700"
                  : "cursor-not-allowed text-slate-400"
              }`}
            >
              <input
                type="checkbox"
                disabled={!rangeOverlaps2020}
                checked={effectiveInclude2020}
                onChange={(e) => setInclude2020(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-[#0F766E] disabled:opacity-50"
              />
              {rangeOverlaps2020
                ? "Mostrar año 2020 (auditoría visual)"
                : "Mostrar año 2020 (solo aplica si el rango incluye 2020)"}
            </label>
          )}
        </div>

        {/* Nota metodológica transparente sobre 2020 */}
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-sky-200 bg-sky-50/70 p-3 text-xs text-sky-950">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
          <div>
            <strong>Transparencia metodológica (Regla anti-salto temporal):</strong>{" "}
            {dailyHistoryQuery.data?.nota_metodologica ??
              "El año 2020 se conserva en la base histórica para auditoría visual epidemiológica (anomalía pandémica COVID-19), pero se excluye estrictamente de rezagos y predicciones separando los bloques <= 2019 y >= 2021."}
          </div>
        </div>
      </section>

      {/* Gráfico principal histórico + pronóstico */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-[#0F2942]">
            Serie Real vs. Predicción LightGBM Poisson ({chartData.length}{" "}
            {escala === "DIARIA" ? "días" : "semanas"})
          </h3>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
            <span>
              Alerta preventiva:{" "}
              <strong className="text-[#EA580C]">
                {formatNumber(thresholds.corteF1, 1)}
              </strong>
            </span>
            <span>
              Alerta crítica:{" "}
              <strong className="text-[#DC2626]">
                {formatNumber(thresholds.umbralP75, 0)} {thresholds.unidad}
              </strong>
            </span>
          </div>
        </div>

        {activeQuery.isLoading ? (
          <div className="flex h-80 items-center justify-center">
            <RefreshCw className="h-6 w-6 animate-spin text-[#0F766E]" />
          </div>
        ) : errInfo ? (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errInfo.message}</span>
          </div>
        ) : (
          <div className="mt-4 h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={chartData}
                margin={{ top: 12, right: 20, left: -10, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  dataKey="fecha"
                  tickFormatter={(val: string) => formatIsoDateShort(val)}
                  minTickGap={30}
                  tick={{ fontSize: 11, fill: "#475569" }}
                />
                <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                <Tooltip
                  labelFormatter={(val: string) =>
                    `${escala === "SEMANAL" ? "Cierre domingo: " : "Fecha: "}${formatIsoDateShort(val)}`
                  }
                  formatter={(value, name) => {
                    if (value === null || value === undefined) {
                      return ["Excluido / Pendiente", String(name)];
                    }
                    const num = Number(value);
                    return [
                      Number.isNaN(num) ? String(value) : formatNumber(num, 2),
                      String(name),
                    ];
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />

                {span2020 && (
                  <ReferenceArea
                    x1={span2020.x1}
                    x2={span2020.x2}
                    fill="#CBD5E1"
                    fillOpacity={0.35}
                    label={{
                      value: "2020 excluido del modelo",
                      position: "insideTop",
                      fill: "#475569",
                      fontSize: 11,
                    }}
                  />
                )}

                <ReferenceLine
                  y={thresholds.corteF1}
                  stroke="#EA580C"
                  strokeDasharray="5 5"
                  label={{
                    value: `Alerta preventiva (${formatNumber(thresholds.corteF1, 1)})`,
                    position: "insideTopRight",
                    fill: "#EA580C",
                    fontSize: 11,
                  }}
                />
                <ReferenceLine
                  y={thresholds.umbralP75}
                  stroke="#DC2626"
                  strokeDasharray="3 3"
                  label={{
                    value: `Alerta crítica (${formatNumber(thresholds.umbralP75, 0)})`,
                    position: "insideTopLeft",
                    fill: "#DC2626",
                    fontSize: 11,
                  }}
                />

                <Line
                  type="monotone"
                  dataKey="real"
                  name="Asma real (MINSA / GERESA)"
                  stroke="#0F2942"
                  strokeWidth={1.75}
                  dot={chartData.length <= 95 ? { r: 2 } : false}
                  connectNulls={false}
                />
                <Line
                  type="monotone"
                  dataKey="prediccion"
                  name="Predicción LightGBM Poisson"
                  stroke="#0F766E"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* Tabla de horizonte reciente / pronóstico */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-bold text-[#0F2942]">
          {escala === "DIARIA"
            ? "Horizonte de Pronóstico Diario (7 días)"
            : "Últimas 12 Semanas Epidemiológicas"}
        </h3>

        <div className="mt-3 overflow-x-auto">
          {escala === "DIARIA" ? (
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Fecha</th>
                  <th className="py-2 pr-3 font-semibold">Predicción</th>
                  <th className="py-2 pr-3 font-semibold">Semáforo</th>
                  <th className="py-2 pr-3 font-semibold">Tipo de estimación</th>
                  <th className="py-2 pr-3 font-semibold">PM2.5 (µg/m³)</th>
                  <th className="py-2 pr-3 font-semibold">Temp (°C)</th>
                  <th className="py-2 pr-3 font-semibold">Humedad (g/kg)</th>
                  <th className="py-2 text-right font-semibold">Factores</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(dailyForecastQuery.data?.predicciones ?? []).map((item) => (
                  <tr key={item.fecha} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-800">
                      {formatIsoDateShort(item.fecha)}
                    </td>
                    <td className="py-2 pr-3 font-bold text-[#0F2942]">
                      {formatNumber(item.prediccion, 2)}
                    </td>
                    <td className="py-2 pr-3">
                      <RiskSemaphoreBadge
                        nivel={item.nivel_riesgo}
                        alertaActiva={item.alerta_activa}
                        compact
                      />
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {item.modo_inercia} ({item.dias_sin_dato_oficial} d)
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {formatNumber(item.pm25_mean, 2)}
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {formatNumber(item.temp_mean, 1)}
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {formatNumber(item.humedad_mean, 2)}
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectExplainDaily(item.fecha)}
                        className="font-semibold text-[#0F766E] hover:underline"
                      >
                        Explicar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Cierre domingo</th>
                  <th className="py-2 pr-3 font-semibold">Semana ISO</th>
                  <th className="py-2 pr-3 font-semibold">Asma Real</th>
                  <th className="py-2 pr-3 font-semibold">Predicción</th>
                  <th className="py-2 pr-3 font-semibold">Semáforo</th>
                  <th className="py-2 pr-3 font-semibold">Estimación</th>
                  <th className="py-2 text-right font-semibold">Factores</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(weeklyForecastQuery.data?.predicciones ?? []).map((w) => (
                  <tr key={w.fecha_domingo} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-800">
                      {formatIsoDateShort(w.fecha_domingo)}
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      SE {w.semana_iso} · {w.anio_iso}
                    </td>
                    <td className="py-2 pr-3 text-slate-700">
                      {w.asma_real_semanal !== null
                        ? `${w.asma_real_semanal} (${w.asma_dias_observados}/7 d)`
                        : `Pendiente (${w.asma_dias_observados}/7 d)`}
                    </td>
                    <td className="py-2 pr-3 font-bold text-[#0F2942]">
                      {formatNumber(w.prediccion, 2)}
                    </td>
                    <td className="py-2 pr-3">
                      <RiskSemaphoreBadge
                        nivel={w.nivel_riesgo}
                        alertaActiva={w.alerta_activa}
                        compact
                      />
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {w.modo_inercia} ({w.dias_sin_dato_oficial} d)
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectExplainWeekly(w.fecha_domingo)}
                        className="font-semibold text-[#0F766E] hover:underline"
                      >
                        Explicar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
