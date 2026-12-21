import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  RefreshCw,
  RotateCcw,
  Sliders,
} from "lucide-react";
import {
  extractApiError,
  fetchWeeklyPredictions,
  postSimulate,
} from "../api/client";
import { InertiaBadge } from "../components/InertiaBadge";
import { RiskSemaphoreBadge } from "../components/RiskSemaphoreBadge";
import { ThresholdGauge } from "../components/ThresholdGauge";
import type { EscalaTemporal, SimulateRequest } from "../types/api";
import { formatIsoDateShort, formatNumber } from "../utils/epidemiology";

interface SimulatorViewProps {
  defaultDailyDate: string;
  defaultWeeklyDate: string;
}

interface SliderValues {
  pm25_mean: number;
  so2_mean: number;
  temp_mean: number;
  dtr: number;
  humedad_mean: number;
  humedad_relativa_pct: number;
}

const DEFAULT_SLIDERS: SliderValues = {
  pm25_mean: 12.0,
  so2_mean: 0.6,
  temp_mean: 23.0,
  dtr: 5.5,
  humedad_mean: 14.5,
  humedad_relativa_pct: 78,
};

export function SimulatorView({
  defaultDailyDate,
  defaultWeeklyDate,
}: SimulatorViewProps) {
  const [escala, setEscala] = useState<EscalaTemporal>("DIARIA");
  const [fechaBase, setFechaBase] = useState<string>(defaultDailyDate);
  const [ventanaDias, setVentanaDias] = useState<number>(7);
  const [humidityMode, setHumidityMode] = useState<"gkg" | "rh">("gkg");
  const [sliders, setSliders] = useState<SliderValues>(DEFAULT_SLIDERS);
  const [hasEdits, setHasEdits] = useState<boolean>(false);
  const [debouncedPayload, setDebouncedPayload] = useState<SimulateRequest>({
    escala: "DIARIA",
    fecha_base: defaultDailyDate,
    ventana_exposicion_dias: 7,
    top_n: 10,
  });

  const weeklyListQuery = useQuery({
    queryKey: ["weekly-options-simulate"],
    queryFn: () => fetchWeeklyPredictions(24),
  });

  // Ajustar fecha por defecto al cambiar escala
  useEffect(() => {
    setHasEdits(false);
    if (escala === "DIARIA") {
      setFechaBase(defaultDailyDate);
    } else {
      const weeks = weeklyListQuery.data?.predicciones;
      setFechaBase(
        defaultWeeklyDate ||
          (weeks && weeks.length > 0
            ? weeks[weeks.length - 1].fecha_domingo
            : ""),
      );
    }
  }, [escala, defaultDailyDate, defaultWeeklyDate, weeklyListQuery.data]);

  // Consulta base sin perturbaciones para inicializar sliders con condiciones reales de Chiclayo
  const baseConditionsQuery = useQuery({
    queryKey: ["simulate-base", escala, fechaBase, ventanaDias],
    queryFn: () =>
      postSimulate({
        escala,
        fecha_base: fechaBase || null,
        ventana_exposicion_dias: ventanaDias,
        top_n: 10,
      }),
    enabled: escala === "DIARIA" ? Boolean(fechaBase) : Boolean(fechaBase),
  });

  useEffect(() => {
    const cond = baseConditionsQuery.data?.condiciones_base;
    if (cond && !hasEdits) {
      setSliders((prev) => ({
        ...prev,
        pm25_mean: Number((cond["PM2.5_mean"] ?? prev.pm25_mean).toFixed(2)),
        so2_mean: Number((cond["SO2_mean"] ?? prev.so2_mean).toFixed(2)),
        temp_mean: Number((cond["Temp_mean"] ?? prev.temp_mean).toFixed(2)),
        dtr: Number((cond["DTR"] ?? prev.dtr).toFixed(2)),
        humedad_mean: Number(
          (cond["Humedad_mean"] ?? prev.humedad_mean).toFixed(2),
        ),
      }));
    }
  }, [baseConditionsQuery.data, hasEdits]);

  // Debounce de 250 ms para recálculo en vivo
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (!hasEdits) {
        setDebouncedPayload({
          escala,
          fecha_base: fechaBase || null,
          ventana_exposicion_dias: ventanaDias,
          top_n: 10,
        });
        return;
      }

      setDebouncedPayload({
        escala,
        fecha_base: fechaBase || null,
        ventana_exposicion_dias: ventanaDias,
        pm25_mean: sliders.pm25_mean,
        so2_mean: sliders.so2_mean,
        temp_mean: sliders.temp_mean,
        dtr: sliders.dtr,
        ...(humidityMode === "gkg"
          ? { humedad_mean: sliders.humedad_mean }
          : { humedad_relativa_pct: sliders.humedad_relativa_pct }),
        top_n: 10,
      });
    }, 250);

    return () => window.clearTimeout(timer);
  }, [escala, fechaBase, ventanaDias, sliders, humidityMode, hasEdits]);

  const simQuery = useQuery({
    queryKey: ["simulate-live", debouncedPayload],
    queryFn: () => postSimulate(debouncedPayload),
    enabled: Boolean(debouncedPayload.fecha_base),
  });

  const handleReset = () => {
    setHasEdits(false);
    setHumidityMode("gkg");
    const cond = baseConditionsQuery.data?.condiciones_base;
    if (cond) {
      setSliders({
        pm25_mean: Number((cond["PM2.5_mean"] ?? 12).toFixed(2)),
        so2_mean: Number((cond["SO2_mean"] ?? 0.6).toFixed(2)),
        temp_mean: Number((cond["Temp_mean"] ?? 23).toFixed(2)),
        dtr: Number((cond["DTR"] ?? 5.5).toFixed(2)),
        humedad_mean: Number((cond["Humedad_mean"] ?? 14.5).toFixed(2)),
        humedad_relativa_pct: 78,
      });
    }
  };

  const simData = simQuery.data ?? baseConditionsQuery.data;
  const errInfo = simQuery.isError
    ? extractApiError(simQuery.error)
    : baseConditionsQuery.isError
      ? extractApiError(baseConditionsQuery.error)
      : null;

  return (
    <div className="space-y-6">
      {/* Encabezado y controles de escala / fecha */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-[#0F2942]">
              <Sliders className="h-5 w-5 text-[#0F766E]" />
              Simulador de Escenarios ("¿Qué pasaría si...?")
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Ajuste contaminantes y variables meteorológicas para simular escenarios preventivos sin alterar los datos oficiales.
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
                Semanal (Lun–Dom)
              </button>
            </div>

            {escala === "DIARIA" ? (
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                Fecha base
                <input
                  type="date"
                  value={fechaBase}
                  onChange={(e) => {
                    setHasEdits(false);
                    setFechaBase(e.target.value);
                  }}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
                />
              </label>
            ) : (
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                Domingo de cierre base
                <select
                  value={fechaBase}
                  onChange={(e) => {
                    setHasEdits(false);
                    setFechaBase(e.target.value);
                  }}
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
              Ventana de exposición
              <select
                value={ventanaDias}
                onChange={(e) => setVentanaDias(Number(e.target.value))}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
              >
                <option value={1}>1 día</option>
                <option value={3}>3 días</option>
                <option value={7}>7 días (recomendado)</option>
                <option value={14}>14 días</option>
              </select>
            </label>
          </div>
        </div>
      </section>

      {errInfo && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errInfo.message}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Panel izquierdo: Controles deslizantes ambientales */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#0F2942]">
              Variables Ambientales Ajustables
            </h3>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reiniciar a base
            </button>
          </div>

          <div className="mt-4 space-y-4">
            {/* PM2.5 */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800">
                  PM2.5 promedio (µg/m³)
                </span>
                <span className="font-bold text-[#0F2942]">
                  {formatNumber(sliders.pm25_mean, 2)} µg/m³
                </span>
              </div>
              <input
                type="range"
                min={2}
                max={80}
                step={0.5}
                value={sliders.pm25_mean}
                onChange={(e) => {
                  setHasEdits(true);
                  setSliders((p) => ({
                    ...p,
                    pm25_mean: Number(e.target.value),
                  }));
                }}
                className="clinical-slider mt-2 w-full"
              />
              <div className="flex justify-between text-[11px] text-slate-500">
                <span>2 µg/m³</span>
                <span className="text-amber-700">Guía OMS: 15</span>
                <span>80 µg/m³</span>
              </div>
            </div>

            {/* SO2 */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800">
                  SO₂ promedio (µg/m³)
                </span>
                <span className="font-bold text-[#0F2942]">
                  {formatNumber(sliders.so2_mean, 2)} µg/m³
                </span>
              </div>
              <input
                type="range"
                min={0.1}
                max={20}
                step={0.1}
                value={sliders.so2_mean}
                onChange={(e) => {
                  setHasEdits(true);
                  setSliders((p) => ({
                    ...p,
                    so2_mean: Number(e.target.value),
                  }));
                }}
                className="clinical-slider mt-2 w-full"
              />
              <div className="flex justify-between text-[11px] text-slate-500">
                <span>0.1</span>
                <span>10</span>
                <span>20 µg/m³</span>
              </div>
            </div>

            {/* Temperatura */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800">
                  Temperatura promedio (°C)
                </span>
                <span className="font-bold text-[#0F2942]">
                  {formatNumber(sliders.temp_mean, 1)} °C
                </span>
              </div>
              <input
                type="range"
                min={14}
                max={32}
                step={0.2}
                value={sliders.temp_mean}
                onChange={(e) => {
                  setHasEdits(true);
                  setSliders((p) => ({
                    ...p,
                    temp_mean: Number(e.target.value),
                  }));
                }}
                className="clinical-slider mt-2 w-full"
              />
              <div className="flex justify-between text-[11px] text-slate-500">
                <span>14 °C</span>
                <span>23 °C</span>
                <span>32 °C</span>
              </div>
            </div>

            {/* DTR */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800">
                  Amplitud Térmica DTR (°C)
                </span>
                <span className="font-bold text-[#0F2942]">
                  {formatNumber(sliders.dtr, 1)} °C
                </span>
              </div>
              <input
                type="range"
                min={1}
                max={16}
                step={0.2}
                value={sliders.dtr}
                onChange={(e) => {
                  setHasEdits(true);
                  setSliders((p) => ({
                    ...p,
                    dtr: Number(e.target.value),
                  }));
                }}
                className="clinical-slider mt-2 w-full"
              />
              <div className="flex justify-between text-[11px] text-slate-500">
                <span>1 °C</span>
                <span>8.5 °C</span>
                <span>16 °C</span>
              </div>
            </div>

            {/* Humedad específica g/kg o % HR psicrométrica */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-slate-800">
                  {humidityMode === "gkg"
                    ? "Humedad específica (g/kg)"
                    : "Humedad relativa (%) → g/kg"}
                </span>
                <div className="inline-flex rounded bg-white p-0.5 ring-1 ring-slate-200">
                  <button
                    type="button"
                    onClick={() => {
                      setHasEdits(true);
                      setHumidityMode("gkg");
                    }}
                    className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
                      humidityMode === "gkg"
                        ? "bg-[#0F2942] text-white"
                        : "text-slate-600"
                    }`}
                  >
                    g/kg
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setHasEdits(true);
                      setHumidityMode("rh");
                    }}
                    className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
                      humidityMode === "rh"
                        ? "bg-[#0F2942] text-white"
                        : "text-slate-600"
                    }`}
                  >
                    % HR
                  </button>
                </div>
              </div>

              {humidityMode === "gkg" ? (
                <>
                  <div className="mt-1 flex justify-end text-xs font-bold text-[#0F2942]">
                    {formatNumber(sliders.humedad_mean, 2)} g/kg
                  </div>
                  <input
                    type="range"
                    min={8}
                    max={22}
                    step={0.1}
                    value={sliders.humedad_mean}
                    onChange={(e) => {
                      setHasEdits(true);
                      setSliders((p) => ({
                        ...p,
                        humedad_mean: Number(e.target.value),
                      }));
                    }}
                    className="clinical-slider mt-1 w-full"
                  />
                  <div className="flex justify-between text-[11px] text-slate-500">
                    <span>8.0 g/kg</span>
                    <span>Histórico: 9.8–19.4</span>
                    <span>22.0 g/kg</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="mt-1 flex items-center justify-between text-xs">
                    <span className="text-[11px] text-slate-500">
                      Conversión psicrométrica en vivo
                      {simData?.humedad_especifica_calculada_gkg
                        ? `: ${formatNumber(simData.humedad_especifica_calculada_gkg, 2)} g/kg`
                        : ""}
                    </span>
                    <strong className="text-[#0F2942]">
                      {sliders.humedad_relativa_pct} %
                    </strong>
                  </div>
                  <input
                    type="range"
                    min={35}
                    max={98}
                    step={1}
                    value={sliders.humedad_relativa_pct}
                    onChange={(e) => {
                      setHasEdits(true);
                      setSliders((p) => ({
                        ...p,
                        humedad_relativa_pct: Number(e.target.value),
                      }));
                    }}
                    className="clinical-slider mt-1 w-full"
                  />
                </>
              )}
            </div>
          </div>
        </section>

        {/* Panel derecho: Comparativa Base vs Simulada y TreeSHAP simulado */}
        <section className="space-y-6 xl:col-span-7">
          {simData ? (
            <>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-[#0F2942]">
                      Comparativa de Escenario ({simData.escala} ·{" "}
                      {formatIsoDateShort(simData.fecha_objetivo)})
                    </h3>
                    <p className="text-xs text-slate-500">
                      Ventana aplicada: {simData.ventana_exposicion_dias} día(s) ·
                      Alerta preventiva: {formatNumber(simData.corte_calibrado_f1, 1)} ·
                      Alerta crítica: {formatNumber(simData.umbral_alerta_p75, 0)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {(simQuery.isFetching || baseConditionsQuery.isFetching) && (
                      <RefreshCw className="h-4 w-4 animate-spin text-[#0F766E]" />
                    )}
                    <InertiaBadge
                      modo={simData.modo_inercia}
                      diasSinDatoOficial={simData.dias_sin_dato_oficial}
                      compact
                    />
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                    <p className="text-xs font-semibold text-slate-500">
                      Predicción Base Real
                    </p>
                    <p className="mt-1 text-3xl font-bold text-slate-800">
                      {formatNumber(simData.prediccion_base, 2)}
                    </p>
                    <div className="mt-2">
                      <RiskSemaphoreBadge
                        nivel={simData.nivel_riesgo_base}
                        alertaActiva={simData.alerta_activa_base}
                        compact
                      />
                    </div>
                  </div>

                  <div className="flex flex-col items-center justify-center rounded-lg border border-slate-200 bg-white p-4 text-center">
                    <ArrowRight className="hidden h-5 w-5 text-slate-400 md:block" />
                    <p className="mt-1 text-xs font-semibold text-slate-500">
                      Impacto del Escenario
                    </p>
                    <p
                      className={`mt-1 text-2xl font-bold ${
                        simData.diferencia_casos > 0.005
                          ? "text-[#EA580C]"
                          : simData.diferencia_casos < -0.005
                            ? "text-[#15803D]"
                            : "text-slate-700"
                      }`}
                    >
                      {simData.diferencia_casos > 0 ? "+" : ""}
                      {formatNumber(simData.diferencia_casos, 2)} casos
                    </p>
                    <span className="text-xs font-medium text-slate-600">
                      ({simData.variacion_porcentual > 0 ? "+" : ""}
                      {formatNumber(simData.variacion_porcentual, 2)} %)
                    </span>
                  </div>

                  <div className="rounded-lg border-2 border-[#0F766E]/30 bg-teal-50/40 p-4">
                    <p className="text-xs font-semibold text-teal-900">
                      Predicción Simulada
                    </p>
                    <p className="mt-1 text-3xl font-bold text-[#0F2942]">
                      {formatNumber(simData.prediccion_simulada, 2)}
                    </p>
                    <div className="mt-2">
                      <RiskSemaphoreBadge
                        nivel={simData.nivel_riesgo_simulada}
                        alertaActiva={simData.alerta_activa_simulada}
                        compact
                      />
                    </div>
                  </div>
                </div>

                <div className="mt-5 grid grid-cols-1 gap-4 border-t border-slate-100 pt-4 md:grid-cols-2">
                  <div>
                    <p className="mb-1.5 text-xs font-semibold text-slate-600">
                      Escenario Base vs. Umbrales
                    </p>
                    <ThresholdGauge
                      prediccion={simData.prediccion_base}
                      corteF1={simData.corte_calibrado_f1}
                      umbralP75={simData.umbral_alerta_p75}
                      nivel={simData.nivel_riesgo_base}
                      unidad={simData.escala === "DIARIA" ? "casos/día" : "casos/sem"}
                    />
                  </div>
                  <div>
                    <p className="mb-1.5 text-xs font-semibold text-teal-900">
                      Escenario Simulado vs. Umbrales
                    </p>
                    <ThresholdGauge
                      prediccion={simData.prediccion_simulada}
                      corteF1={simData.corte_calibrado_f1}
                      umbralP75={simData.umbral_alerta_p75}
                      nivel={simData.nivel_riesgo_simulada}
                      unidad={simData.escala === "DIARIA" ? "casos/día" : "casos/sem"}
                    />
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-sm font-bold text-[#0F2942]">
                  Resumen de Parámetros Simulados
                </h3>
                <p className="text-xs text-slate-500">
                  Comparación directa entre las condiciones reales base y los valores ingresados en el escenario.
                </p>

                <div className="mt-3 overflow-x-auto">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="py-2 pr-3 font-semibold">Variable ambiental</th>
                        <th className="py-2 pr-3 font-semibold">Valor base</th>
                        <th className="py-2 pr-3 font-semibold">Valor simulado</th>
                        <th className="py-2 text-right font-semibold">Variación</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(
                        [
                          {
                            label: "PM2.5 medio (µg/m³)",
                            base: simData.condiciones_base["PM2.5_mean"],
                            sim: simData.condiciones_simuladas["PM2.5_mean"],
                            decimals: 2,
                          },
                          {
                            label: "SO₂ medio (µg/m³)",
                            base: simData.condiciones_base["SO2_mean"],
                            sim: simData.condiciones_simuladas["SO2_mean"],
                            decimals: 2,
                          },
                          {
                            label: "Temperatura media (°C)",
                            base: simData.condiciones_base["Temp_mean"],
                            sim: simData.condiciones_simuladas["Temp_mean"],
                            decimals: 1,
                          },
                          {
                            label: "Amplitud térmica DTR (°C)",
                            base: simData.condiciones_base["DTR"],
                            sim: simData.condiciones_simuladas["DTR"],
                            decimals: 1,
                          },
                          {
                            label: "Humedad específica (g/kg)",
                            base: simData.condiciones_base["Humedad_mean"],
                            sim: simData.condiciones_simuladas["Humedad_mean"],
                            decimals: 2,
                          },
                        ] as const
                      ).map((row) => {
                        const baseVal = row.base ?? 0;
                        const simVal = row.sim ?? baseVal;
                        const delta = simVal - baseVal;
                        return (
                          <tr key={row.label} className="hover:bg-slate-50">
                            <td className="py-2 pr-3 font-medium text-slate-800">
                              {row.label}
                            </td>
                            <td className="py-2 pr-3 text-slate-600">
                              {formatNumber(baseVal, row.decimals)}
                            </td>
                            <td className="py-2 pr-3 font-semibold text-[#0F2942]">
                              {formatNumber(simVal, row.decimals)}
                            </td>
                            <td
                              className={`py-2 text-right font-semibold ${
                                delta > 0.005
                                  ? "text-[#EA580C]"
                                  : delta < -0.005
                                    ? "text-[#15803D]"
                                    : "text-slate-500"
                              }`}
                            >
                              {delta > 0 ? "+" : ""}
                              {formatNumber(delta, row.decimals)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
              <RefreshCw className="mx-auto h-6 w-6 animate-spin text-[#0F766E]" />
              <p className="mt-2 text-xs text-slate-600">
                Cargando escenario base de Chiclayo...
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
