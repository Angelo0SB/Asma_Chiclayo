import {
  Calendar,
  CloudSun,
  Droplets,
  Flame,
  RefreshCw,
  Thermometer,
  Wind,
} from "lucide-react";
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

import { InertiaBadge } from "../components/InertiaBadge";
import { RiskSemaphoreBadge } from "../components/RiskSemaphoreBadge";
import { ThresholdGauge } from "../components/ThresholdGauge";
import type { DashboardSummary } from "../types/api";
import {
  formatDateTimeLima,
  formatIsoDateLong,
  formatIsoDateShort,
  formatNumber,
  RISK_META,
} from "../utils/epidemiology";

interface DashboardViewProps {
  summary?: DashboardSummary;
  isLoading: boolean;
  isError: boolean;
  errorMessage?: string;
  onRetry: () => void;
  onInspectExplainDaily: (fecha: string) => void;
  onInspectExplainWeekly: (fechaDomingo: string) => void;
}

export function DashboardView({
  summary,
  isLoading,
  isError,
  errorMessage,
  onRetry,
  onInspectExplainDaily,
  onInspectExplainWeekly,
}: DashboardViewProps) {
  if (isLoading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <RefreshCw className="mx-auto h-7 w-7 animate-spin text-[#0F766E]" />
        <p className="mt-3 text-sm font-medium text-slate-700">
          Cargando tablero epidemiológico de Chiclayo...
        </p>
      </div>
    );
  }

  if (isError || !summary) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-red-900">
        <p className="text-sm font-semibold">
          No se pudo cargar el resumen epidemiológico desde la API.
        </p>
        {errorMessage && <p className="mt-1 text-xs">{errorMessage}</p>}
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-red-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-800"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Reintentar
        </button>
      </div>
    );
  }

  const {
    hoy,
    manana,
    semana_epidemiologica_actual: semana,
    pronostico_7_dias: pronostico7,
    condiciones_ambientales_chiclayo: amb,
    estado_datos: estado,
  } = summary;

  const chartData = pronostico7.map((d) => ({
    fecha: d.fecha,
    fechaCorta: formatIsoDateShort(d.fecha).slice(0, 5),
    prediccion: Number(d.prediccion.toFixed(2)),
    nivel_riesgo: d.nivel_riesgo,
    modo_inercia: d.modo_inercia,
    pm25: d.pm25_mean,
  }));

  return (
    <div className="space-y-6">
      {/* Encabezado contextual de fecha de referencia y brecha */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1 font-medium text-slate-800">
              <Calendar className="h-3.5 w-3.5 text-[#0F766E]" />
              Fecha de referencia: {formatIsoDateLong(summary.fecha_referencia)}
            </span>
            <span>·</span>
            <span>
              Último cierre oficial MINSA:{" "}
              <strong className="text-slate-800">
                {formatIsoDateShort(estado.ultima_fecha_asma_oficial)}
              </strong>
            </span>
            <span>·</span>
            <span>
              Cobertura climática hasta:{" "}
              <strong className="text-slate-800">
                {formatIsoDateShort(estado.ultima_fecha_clima)}
              </strong>
            </span>
          </div>
          <p className="text-xs text-slate-500">
            Sincronización MINSA:{" "}
            {formatDateTimeLima(estado.ultima_sincronizacion_minsa)} (
            {estado.estado_ultima_sincronizacion_minsa || "Sin registro"}) ·
            Open-Meteo: {formatDateTimeLima(estado.ultima_sincronizacion_clima)}
          </p>
        </div>

        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 sm:self-center"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Actualizar tablero
        </button>
      </div>

      {/* Tarjetas KPI de Doble Escala: Hoy, Mañana y Semana Epidemiológica */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Tarjeta Hoy */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Escala Diaria · Hoy
                </p>
                <p className="mt-0.5 text-sm font-medium text-slate-700">
                  {formatIsoDateLong(hoy.fecha)}
                </p>
              </div>
              <RiskSemaphoreBadge
                nivel={hoy.nivel_riesgo}
                alertaActiva={hoy.alerta_activa}
              />
            </div>

            <div className="mt-4 flex items-baseline gap-2">
              <span className="text-4xl font-bold tracking-tight text-[#0F2942]">
                {formatNumber(hoy.prediccion, 2)}
              </span>
              <span className="text-sm font-medium text-slate-500">
                emergencias esperadas
              </span>
            </div>
            {hoy.asma_real !== null && (
              <p className="mt-1 text-xs font-medium text-emerald-700">
                Conteo real registrado ({hoy.fuente_asma}): {hoy.asma_real} casos
              </p>
            )}

            <div className="mt-4">
              <ThresholdGauge
                prediccion={hoy.prediccion}
                corteF1={hoy.corte_calibrado_f1}
                umbralP75={hoy.umbral_alerta_p75}
                nivel={hoy.nivel_riesgo}
                unidad="casos/día"
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
            <InertiaBadge
              modo={hoy.modo_inercia}
              diasSinDatoOficial={hoy.dias_sin_dato_oficial}
            />
            <button
              type="button"
              onClick={() => onInspectExplainDaily(hoy.fecha)}
              className="text-xs font-semibold text-[#0F766E] hover:underline"
            >
              Ver factores de riesgo →
            </button>
          </div>
        </section>

        {/* Tarjeta Mañana */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          {manana ? (
            <>
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Escala Diaria · Mañana (+24 h)
                    </p>
                    <p className="mt-0.5 text-sm font-medium text-slate-700">
                      {formatIsoDateLong(manana.fecha)}
                    </p>
                  </div>
                  <RiskSemaphoreBadge
                    nivel={manana.nivel_riesgo}
                    alertaActiva={manana.alerta_activa}
                  />
                </div>

                <div className="mt-4 flex items-baseline gap-2">
                  <span className="text-4xl font-bold tracking-tight text-[#0F2942]">
                    {formatNumber(manana.prediccion, 2)}
                  </span>
                  <span className="text-sm font-medium text-slate-500">
                    emergencias esperadas
                  </span>
                </div>

                <div className="mt-4">
                  <ThresholdGauge
                    prediccion={manana.prediccion}
                    corteF1={manana.corte_calibrado_f1}
                    umbralP75={manana.umbral_alerta_p75}
                    nivel={manana.nivel_riesgo}
                    unidad="casos/día"
                  />
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <InertiaBadge
                  modo={manana.modo_inercia}
                  diasSinDatoOficial={manana.dias_sin_dato_oficial}
                />
                <button
                  type="button"
                  onClick={() => onInspectExplainDaily(manana.fecha)}
                  className="text-xs font-semibold text-[#0F766E] hover:underline"
                >
                  Ver factores de riesgo →
                </button>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-500">
              Sin pronóstico disponible para mañana. Sincronice Open-Meteo.
            </p>
          )}
        </section>

        {/* Tarjeta Semana Epidemiológica W-SUN */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          {semana ? (
            <>
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Semana Epidemiológica (Lun–Dom)
                    </p>
                    <p className="mt-0.5 text-sm font-medium text-slate-700">
                      SE {semana.semana_iso} · {semana.anio_iso} (cierre{" "}
                      {formatIsoDateShort(semana.fecha_domingo)})
                    </p>
                  </div>
                  <RiskSemaphoreBadge
                    nivel={semana.nivel_riesgo}
                    alertaActiva={semana.alerta_activa}
                  />
                </div>

                <div className="mt-4 flex items-baseline gap-2">
                  <span className="text-4xl font-bold tracking-tight text-[#0F2942]">
                    {formatNumber(semana.prediccion, 2)}
                  </span>
                  <span className="text-sm font-medium text-slate-500">
                    casos acumulados / sem
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Días con cierre de asma observado en la semana:{" "}
                  <strong className="text-slate-700">
                    {semana.asma_dias_observados}/7
                  </strong>
                </p>

                <div className="mt-4">
                  <ThresholdGauge
                    prediccion={semana.prediccion}
                    corteF1={semana.corte_calibrado_f1}
                    umbralP75={semana.umbral_alerta_p75}
                    nivel={semana.nivel_riesgo}
                    unidad="casos/sem"
                  />
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <InertiaBadge
                  modo={semana.modo_inercia}
                  diasSinDatoOficial={semana.dias_sin_dato_oficial}
                />
                <button
                  type="button"
                  onClick={() => onInspectExplainWeekly(semana.fecha_domingo)}
                  className="text-xs font-semibold text-[#0F766E] hover:underline"
                >
                  Ver factores de riesgo →
                </button>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-500">
              No hay semana epidemiológica completa disponible.
            </p>
          )}
        </section>
      </div>

      {/* Pronóstico 7 días + Panel Ambiental de Chiclayo */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-7">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-bold text-[#0F2942]">
                Pronóstico Diario — Próximos 7 Días
              </h2>
              <p className="text-xs text-slate-500">
                Comparación de atenciones estimadas frente a alerta preventiva (9.8) y alerta crítica (11)
              </p>
            </div>
            <span className="text-xs font-medium text-slate-500">
              Clic en un día para ver los factores de riesgo
            </span>
          </div>

          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                margin={{ top: 12, right: 16, left: -12, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  dataKey="fechaCorta"
                  tick={{ fontSize: 12, fill: "#475569" }}
                />
                <YAxis
                  domain={[0, (dataMax: number) => Math.max(13, Math.ceil(dataMax + 2))]}
                  tick={{ fontSize: 12, fill: "#475569" }}
                />
                <Tooltip
                  formatter={(value: number) => [
                    `${formatNumber(value, 2)} casos/día`,
                    "Predicción LightGBM",
                  ]}
                  labelFormatter={(_, payload) => {
                    const row = payload?.[0]?.payload as
                      | (typeof chartData)[number]
                      | undefined;
                    return row
                      ? `${formatIsoDateLong(row.fecha)} · ${row.modo_inercia}`
                      : "";
                  }}
                />
                <ReferenceLine
                  y={hoy.corte_calibrado_f1}
                  stroke="#EA580C"
                  strokeDasharray="5 5"
                  label={{
                    value: "Alerta preventiva (9.8)",
                    position: "insideTopRight",
                    fill: "#EA580C",
                    fontSize: 11,
                  }}
                />
                <ReferenceLine
                  y={hoy.umbral_alerta_p75}
                  stroke="#DC2626"
                  strokeDasharray="3 3"
                  label={{
                    value: "Alerta crítica (11)",
                    position: "insideTopLeft",
                    fill: "#DC2626",
                    fontSize: 11,
                  }}
                />
                <Bar dataKey="prediccion" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry) => (
                    <Cell
                      key={entry.fecha}
                      fill={RISK_META[entry.nivel_riesgo].hex}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Fecha</th>
                  <th className="py-2 pr-3 font-semibold">Predicción</th>
                  <th className="py-2 pr-3 font-semibold">Semáforo</th>
                  <th className="py-2 pr-3 font-semibold">Inercia</th>
                  <th className="py-2 pr-3 font-semibold">PM2.5</th>
                  <th className="py-2 text-right font-semibold">Detalle</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pronostico7.map((d) => (
                  <tr
                    key={d.fecha}
                    className="transition-colors hover:bg-slate-50"
                  >
                    <td className="py-2 pr-3 font-medium text-slate-800">
                      {formatIsoDateShort(d.fecha)}
                    </td>
                    <td className="py-2 pr-3 font-bold text-[#0F2942]">
                      {formatNumber(d.prediccion, 2)}
                    </td>
                    <td className="py-2 pr-3">
                      <RiskSemaphoreBadge
                        nivel={d.nivel_riesgo}
                        alertaActiva={d.alerta_activa}
                        compact
                      />
                    </td>
                    <td className="py-2 pr-3">
                      <InertiaBadge
                        modo={d.modo_inercia}
                        diasSinDatoOficial={d.dias_sin_dato_oficial}
                        compact
                      />
                    </td>
                    <td className="py-2 pr-3 text-slate-600">
                      {formatNumber(d.pm25_mean, 1)} µg/m³
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => onInspectExplainDaily(d.fecha)}
                        className="font-semibold text-[#0F766E] hover:underline"
                      >
                        SHAP
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Condiciones Ambientales en Chiclayo */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#0F2942]">
                Condiciones Ambientales — Chiclayo
              </h2>
              <p className="text-xs text-slate-500">
                Fecha: {formatIsoDateShort(amb.fecha)} · Fuente:{" "}
                <strong className="text-slate-700">{amb.fuente_clima}</strong>
              </p>
            </div>
            <CloudSun className="h-5 w-5 text-[#0F766E]" />
          </div>

          <div className="mt-4 space-y-3">
            {/* PM2.5 vs OMS 15 µg/m³ */}
            <div
              className={`rounded-lg border p-3.5 ${
                amb.pm25_supera_oms_15
                  ? "border-red-200 bg-red-50/70"
                  : "border-emerald-200 bg-emerald-50/60"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  <Wind className="h-4 w-4 text-slate-700" />
                  Material Particulado PM2.5
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                    amb.pm25_supera_oms_15
                      ? "bg-red-100 text-[#DC2626]"
                      : "bg-emerald-100 text-[#15803D]"
                  }`}
                >
                  {amb.pm25_supera_oms_15
                    ? "Supera guía OMS (15 µg/m³)"
                    : "Dentro de guía OMS (≤ 15 µg/m³)"}
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-2xl font-bold text-[#0F2942]">
                  {formatNumber(amb.pm25_mean, 2)}{" "}
                  <span className="text-xs font-normal text-slate-600">
                    µg/m³
                  </span>
                </span>
                <span className="text-xs text-slate-600">
                  Mín {formatNumber(amb.pm25_min, 1)} · Máx{" "}
                  {formatNumber(amb.pm25_max, 1)} µg/m³
                </span>
              </div>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-white/80 ring-1 ring-slate-200">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${Math.min(100, (amb.pm25_mean / 30) * 100)}%`,
                    backgroundColor: amb.pm25_supera_oms_15
                      ? "#DC2626"
                      : "#15803D",
                  }}
                />
              </div>
            </div>

            {/* Grid de 4 métricas ambientales restantes */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Flame className="h-4 w-4 text-amber-600" />
                  Dióxido de Azufre (SO₂)
                </div>
                <p className="mt-1.5 text-xl font-bold text-[#0F2942]">
                  {formatNumber(amb.so2_mean, 2)}{" "}
                  <span className="text-xs font-normal text-slate-500">
                    µg/m³
                  </span>
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Rango: {formatNumber(amb.so2_min, 2)} –{" "}
                  {formatNumber(amb.so2_max, 2)}
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Thermometer className="h-4 w-4 text-rose-600" />
                  Temperatura del Aire
                </div>
                <p className="mt-1.5 text-xl font-bold text-[#0F2942]">
                  {formatNumber(amb.temp_mean, 2)}{" "}
                  <span className="text-xs font-normal text-slate-500">°C</span>
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Mín {formatNumber(amb.temp_min, 1)} °C · Máx{" "}
                  {formatNumber(amb.temp_max, 1)} °C
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <CloudSun className="h-4 w-4 text-orange-600" />
                  Amplitud Térmica (DTR)
                </div>
                <p className="mt-1.5 text-xl font-bold text-[#0F2942]">
                  {formatNumber(amb.dtr, 2)}{" "}
                  <span className="text-xs font-normal text-slate-500">°C</span>
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Temp. máx − Temp. mín diaria
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Droplets className="h-4 w-4 text-sky-600" />
                  Humedad Específica
                </div>
                <p className="mt-1.5 text-xl font-bold text-[#0F2942]">
                  {formatNumber(amb.humedad_mean, 2)}{" "}
                  <span className="text-xs font-normal text-slate-500">
                    {amb.unidad_humedad}
                  </span>
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Mín {formatNumber(amb.humedad_min, 2)} · Máx{" "}
                  {formatNumber(amb.humedad_max, 2)} {amb.unidad_humedad}
                </p>
              </div>
            </div>

            {/* Leyenda semáforo oficial */}
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600">
              <p className="font-semibold text-slate-800">
                Semáforo Epidemiológico Oficial (LightGBM Poisson):
              </p>
              <div className="mt-1.5 grid grid-cols-2 gap-1.5">
                <span className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#15803D]" />
                  Bajo (rango habitual)
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#D97706]" />
                  Moderado (en vigilancia)
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#EA580C]" />
                  Alerta Preventiva (≥ 9.8 / ≥ 72.3)
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#DC2626]" />
                  Alerta Crítica (≥ 11 / ≥ 73)
                </span>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
