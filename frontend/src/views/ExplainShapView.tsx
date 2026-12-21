import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ArrowRight, BrainCircuit, RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  extractApiError,
  fetchExplainDaily,
  fetchExplainWeekly,
  fetchWeeklyPredictions,
} from "../api/client";
import { InertiaBadge } from "../components/InertiaBadge";
import { RiskSemaphoreBadge } from "../components/RiskSemaphoreBadge";
import type { EscalaTemporal } from "../types/api";
import { formatIsoDateShort, formatNumber } from "../utils/epidemiology";

interface ExplainShapViewProps {
  initialScale: EscalaTemporal;
  initialDailyDate: string;
  initialWeeklyDate: string;
  lastOfficialDate: string | null;
}

export function ExplainShapView({
  initialScale,
  initialDailyDate,
  initialWeeklyDate,
  lastOfficialDate,
}: ExplainShapViewProps) {
  const [escala, setEscala] = useState<EscalaTemporal>(initialScale);
  const [fechaDiaria, setFechaDiaria] = useState<string>(initialDailyDate);
  const [fechaSemanal, setFechaSemanal] = useState<string>(initialWeeklyDate);
  const [topN, setTopN] = useState<number>(15);

  useEffect(() => {
    setEscala(initialScale);
  }, [initialScale]);

  useEffect(() => {
    setFechaDiaria(initialDailyDate);
  }, [initialDailyDate]);

  useEffect(() => {
    if (initialWeeklyDate) {
      setFechaSemanal(initialWeeklyDate);
    }
  }, [initialWeeklyDate]);

  const weeklyListQuery = useQuery({
    queryKey: ["weekly-options-explain"],
    queryFn: () => fetchWeeklyPredictions(24),
  });

  useEffect(() => {
    const semanas = weeklyListQuery.data?.predicciones;
    if (semanas && semanas.length > 0 && !fechaSemanal) {
      setFechaSemanal(semanas[semanas.length - 1].fecha_domingo);
    }
  }, [weeklyListQuery.data, fechaSemanal]);

  const explainQuery = useQuery({
    queryKey: [
      "explain-shap",
      escala,
      escala === "DIARIA" ? fechaDiaria : fechaSemanal,
      topN,
    ],
    queryFn: () =>
      escala === "DIARIA"
        ? fetchExplainDaily(fechaDiaria, topN)
        : fetchExplainWeekly(fechaSemanal, topN),
    enabled:
      escala === "DIARIA" ? Boolean(fechaDiaria) : Boolean(fechaSemanal),
  });

  const data = explainQuery.data;
  const errInfo = explainQuery.isError
    ? extractApiError(explainQuery.error)
    : null;

  const barData = (data?.explicacion.top_factores ?? []).map((f) => ({
    nombreCorto:
      f.etiqueta.length > 36 ? `${f.etiqueta.slice(0, 34)}…` : f.etiqueta,
    etiqueta: f.etiqueta,
    variable: f.variable,
    bloque: f.bloque,
    impacto_porcentual: f.impacto_porcentual,
    valor_shap: f.valor_shap,
    valor_variable: f.valor_variable,
  }));

  return (
    <div className="space-y-6">
      {/* Selector de escala, fecha y cantidad de factores */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-[#0F2942]">
              <BrainCircuit className="h-5 w-5 text-[#0F766E]" />
              Explicabilidad Local TreeSHAP (Espacio Log-Margin ln(ŷ))
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Desglose multiplicativo de cada variable y contribución por los 4 bloques de la tesis.
            </p>
          </div>

          <div className="flex flex-wrap items-end gap-3">
            <div className="inline-flex rounded-lg bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setEscala("DIARIA")}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  escala === "DIARIA"
                    ? "bg-[#0F2942] text-white"
                    : "text-slate-700"
                }`}
              >
                Escala Diaria
              </button>
              <button
                type="button"
                onClick={() => setEscala("SEMANAL")}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  escala === "SEMANAL"
                    ? "bg-[#0F2942] text-white"
                    : "text-slate-700"
                }`}
              >
                Semanal (W-SUN)
              </button>
            </div>

            {escala === "DIARIA" ? (
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                Fecha objetivo
                <input
                  type="date"
                  value={fechaDiaria}
                  onChange={(e) => setFechaDiaria(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
                />
              </label>
            ) : (
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                Domingo W-SUN
                <select
                  value={fechaSemanal}
                  onChange={(e) => setFechaSemanal(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
                >
                  {(weeklyListQuery.data?.predicciones ?? [])
                    .slice()
                    .reverse()
                    .map((w) => (
                      <option key={w.fecha_domingo} value={w.fecha_domingo}>
                        {formatIsoDateShort(w.fecha_domingo)} (SE {w.semana_iso}{" "}
                        · {w.anio_iso})
                      </option>
                    ))}
                </select>
              </label>
            )}

            <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
              Top factores
              <select
                value={topN}
                onChange={(e) => setTopN(Number(e.target.value))}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
              >
                <option value={10}>Top 10</option>
                <option value={15}>Top 15</option>
                <option value={20}>Top 20</option>
              </select>
            </label>
          </div>
        </div>

        {escala === "DIARIA" && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-500">Accesos rápidos:</span>
            <button
              type="button"
              onClick={() => setFechaDiaria(initialDailyDate)}
              className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
            >
              Hoy ({formatIsoDateShort(initialDailyDate)})
            </button>
            {lastOfficialDate && (
              <button
                type="button"
                onClick={() => setFechaDiaria(lastOfficialDate)}
                className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
              >
                Último cierre MINSA ({formatIsoDateShort(lastOfficialDate)})
              </button>
            )}
            <button
              type="button"
              onClick={() => setFechaDiaria("2026-08-31")}
              className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
            >
              Corte Tesis (31/08/2026)
            </button>
          </div>
        )}
      </section>

      {explainQuery.isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <RefreshCw className="mx-auto h-6 w-6 animate-spin text-[#0F766E]" />
          <p className="mt-2 text-xs font-medium text-slate-600">
            Calculando valores TreeSHAP en espacio log-margin...
          </p>
        </div>
      ) : errInfo ? (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">No se pudo explicar la fecha solicitada</p>
            <p className="mt-0.5">{errInfo.message}</p>
          </div>
        </div>
      ) : data ? (
        <>
          {/* Tarjeta resumen de predicción y aditividad exacta */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-[#0F2942]">
                    {data.escala === "DIARIA"
                      ? `Explicación Diaria · ${formatIsoDateShort(data.fecha_objetivo)}`
                      : `Explicación Semanal W-SUN · ${formatIsoDateShort(data.fecha_objetivo)}`}
                  </span>
                  <RiskSemaphoreBadge
                    nivel={data.nivel_riesgo}
                    alertaActiva={data.alerta_activa}
                  />
                  <InertiaBadge
                    modo={data.modo_inercia}
                    diasSinDatoOficial={data.dias_sin_dato_oficial}
                  />
                </div>
                <p className="text-xs text-slate-500">
                  {data.asma_real !== null
                    ? `Atenciones reales registradas: ${data.asma_real} casos`
                    : "Fecha sin cierre oficial MINSA (predicción operativa)"}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs">
                <div>
                  <span className="block text-[11px] text-slate-500">
                    Valor base exp(E[ln ŷ])
                  </span>
                  <strong className="text-sm text-slate-800">
                    {formatNumber(data.explicacion.base_value_casos, 3)} casos
                  </strong>
                  <span className="ml-1 text-[11px] text-slate-400">
                    ({formatNumber(data.explicacion.base_value, 4)})
                  </span>
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400" />
                <div>
                  <span className="block text-[11px] text-slate-500">
                    Aditividad exp(base + Σφ)
                  </span>
                  <strong className="text-sm text-[#0F766E]">
                    {formatNumber(
                      data.explicacion.verificacion_aditividad_casos,
                      4,
                    )}{" "}
                    casos
                  </strong>
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400" />
                <div>
                  <span className="block text-[11px] text-slate-500">
                    Predicción oficial
                  </span>
                  <strong className="text-base text-[#0F2942]">
                    {formatNumber(data.prediccion, 4)} casos
                  </strong>
                </div>
              </div>
            </div>
          </section>

          {/* Gráfico divergente + 4 bloques */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-7">
              <h3 className="text-sm font-bold text-[#0F2942]">
                Top {topN} Factores Impulsores (Impacto Multiplicativo %)
              </h3>
              <p className="text-xs text-slate-500">
                Barras positivas incrementan el riesgo esperado; negativas lo reducen.
              </p>

              <div className="mt-4 h-[430px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={barData}
                    layout="vertical"
                    margin={{ top: 6, right: 24, left: 10, bottom: 6 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      type="number"
                      tickFormatter={(v: number) => `${v > 0 ? "+" : ""}${v}%`}
                      tick={{ fontSize: 11, fill: "#475569" }}
                    />
                    <YAxis
                      type="category"
                      dataKey="nombreCorto"
                      width={215}
                      tick={{ fontSize: 11, fill: "#1E293B" }}
                    />
                    <ReferenceLine x={0} stroke="#64748B" />
                    <Tooltip
                      formatter={(val: number) => [
                        `${val > 0 ? "+" : ""}${formatNumber(val, 2)} %`,
                        "Impacto multiplicativo",
                      ]}
                      labelFormatter={(_, payload) => {
                        const row = payload?.[0]?.payload as
                          | (typeof barData)[number]
                          | undefined;
                        return row
                          ? `${row.etiqueta} (${row.variable}=${formatNumber(row.valor_variable, 3)}, SHAP=${formatNumber(row.valor_shap, 4)})`
                          : "";
                      }}
                    />
                    <Bar dataKey="impacto_porcentual" radius={[4, 4, 4, 4]}>
                      {barData.map((entry) => (
                        <Cell
                          key={entry.variable}
                          fill={
                            entry.impacto_porcentual >= 0
                              ? "#EA580C"
                              : "#0F766E"
                          }
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Resumen de los 4 Bloques de la Tesis */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-5">
              <h3 className="text-sm font-bold text-[#0F2942]">
                Contribución por los 4 Bloques de la Tesis
              </h3>
              <p className="text-xs text-slate-500">
                Participación en la importancia local (Σ|φ| = 100 %) y efecto neto sobre ŷ.
              </p>

              <div className="mt-4 space-y-3">
                {data.explicacion.resumen_bloques.map((b) => {
                  const positivo = b.impacto_porcentual_neto >= 0;
                  return (
                    <div
                      key={b.bloque}
                      className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-800">
                          {b.bloque}{" "}
                          <span className="font-normal text-slate-500">
                            ({b.n_variables} vars.)
                          </span>
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-bold ${
                            positivo
                              ? "bg-orange-100 text-[#EA580C]"
                              : "bg-teal-100 text-[#0F766E]"
                          }`}
                        >
                          {positivo ? "+" : ""}
                          {formatNumber(b.impacto_porcentual_neto, 2)} % neto
                        </span>
                      </div>

                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                        <div
                          className="h-full rounded-full bg-[#0F2942]"
                          style={{
                            width: `${Math.min(100, b.participacion_importancia_pct)}%`,
                          }}
                        />
                      </div>

                      <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-600">
                        <span>
                          Peso explicativo:{" "}
                          <strong className="text-slate-800">
                            {formatNumber(b.participacion_importancia_pct, 2)} %
                          </strong>
                        </span>
                        <span>
                          SHAP log neto: {formatNumber(b.shap_log_neto, 4)}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>

          {/* Tabla detallada de factores */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-bold text-[#0F2942]">
              Detalle Numérico TreeSHAP ({data.explicacion.top_factores.length} factores)
            </h3>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-semibold">Variable</th>
                    <th className="py-2 pr-3 font-semibold">Descripción clínica</th>
                    <th className="py-2 pr-3 font-semibold">Bloque</th>
                    <th className="py-2 pr-3 font-semibold">Valor</th>
                    <th className="py-2 pr-3 font-semibold">SHAP (ln ŷ)</th>
                    <th className="py-2 text-right font-semibold">
                      Efecto multiplicativo
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.explicacion.top_factores.map((f) => (
                    <tr key={f.variable} className="hover:bg-slate-50">
                      <td className="py-2 pr-3 font-mono text-[11px] text-slate-700">
                        {f.variable}
                      </td>
                      <td className="py-2 pr-3 font-medium text-slate-800">
                        {f.etiqueta}
                      </td>
                      <td className="py-2 pr-3 text-slate-600">{f.bloque}</td>
                      <td className="py-2 pr-3 text-slate-700">
                        {formatNumber(f.valor_variable, 4)}
                      </td>
                      <td className="py-2 pr-3 font-mono text-slate-700">
                        {f.valor_shap > 0 ? "+" : ""}
                        {formatNumber(f.valor_shap, 5)}
                      </td>
                      <td
                        className={`py-2 text-right font-bold ${
                          f.impacto_porcentual >= 0
                            ? "text-[#EA580C]"
                            : "text-[#0F766E]"
                        }`}
                      >
                        {f.impacto_porcentual > 0 ? "+" : ""}
                        {formatNumber(f.impacto_porcentual, 2)} % (×
                        {formatNumber(f.impacto_multiplicativo, 3)})
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
