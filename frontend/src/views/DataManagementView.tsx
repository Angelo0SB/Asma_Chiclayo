import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  CloudDownload,
  DatabaseZap,
  Download,
  FileSpreadsheet,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";

import {
  extractApiError,
  fetchSyncLogs,
  postManualCases,
  postSyncMinsa,
  postSyncWeather,
  postUploadCasesCsv,
} from "../api/client";
import type {
  DashboardSummary,
  ManualCasesResponse,
  SyncMinsaResponse,
  SyncWeatherResponse,
  TipoEtl,
} from "../types/api";
import { formatDateTimeLima, formatIsoDateShort } from "../utils/epidemiology";

interface DataManagementViewProps {
  summary?: DashboardSummary;
}

interface ManualRowForm {
  id: number;
  fecha: string;
  asma: string;
}

export function DataManagementView({ summary }: DataManagementViewProps) {
  const queryClient = useQueryClient();
  const [forceMinsa, setForceMinsa] = useState<boolean>(false);
  const [minsaResult, setMinsaResult] = useState<SyncMinsaResponse | null>(
    null,
  );
  const [weatherResult, setWeatherResult] =
    useState<SyncWeatherResponse | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  // Registro manual
  const [manualRows, setManualRows] = useState<ManualRowForm[]>([
    { id: 1, fecha: summary?.fecha_referencia ?? "2026-12-09", asma: "" },
  ]);
  const [allowOverrideManual, setAllowOverrideManual] =
    useState<boolean>(false);
  const [manualResult, setManualResult] = useState<ManualCasesResponse | null>(
    null,
  );
  const [manualError, setManualError] = useState<string | null>(null);

  // Carga CSV
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [allowOverrideCsv, setAllowOverrideCsv] = useState<boolean>(false);
  const [csvResult, setCsvResult] = useState<ManualCasesResponse | null>(null);
  const [csvError, setCsvError] = useState<string | null>(null);

  // Historial de logs ETL
  const [logPage, setLogPage] = useState<number>(1);
  const [logTipo, setLogTipo] = useState<TipoEtl | "">("");

  const logsQuery = useQuery({
    queryKey: ["etl-sync-logs", logPage, logTipo],
    queryFn: () => fetchSyncLogs(logPage, 12, logTipo),
  });

  const invalidateAllClinicalQueries = () => {
    void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["health"] });
    void queryClient.invalidateQueries({ queryKey: ["etl-sync-logs"] });
    void queryClient.invalidateQueries({ queryKey: ["history-daily"] });
    void queryClient.invalidateQueries({ queryKey: ["history-weekly"] });
    void queryClient.invalidateQueries({ queryKey: ["predictions-daily-7"] });
    void queryClient.invalidateQueries({ queryKey: ["predictions-weekly-12"] });
    void queryClient.invalidateQueries({ queryKey: ["explain-shap"] });
  };

  const minsaMutation = useMutation({
    mutationFn: (force: boolean) => postSyncMinsa(force),
    onMutate: () => {
      setSyncError(null);
      setMinsaResult(null);
    },
    onSuccess: (data) => {
      setMinsaResult(data);
      invalidateAllClinicalQueries();
    },
    onError: (err) => {
      const info = extractApiError(err);
      setSyncError(
        info.status === 409
          ? `Conflicto de concurrencia (HTTP 409): ${info.message}`
          : info.message,
      );
    },
  });

  const weatherMutation = useMutation({
    mutationFn: () => postSyncWeather(),
    onMutate: () => {
      setSyncError(null);
      setWeatherResult(null);
    },
    onSuccess: (data) => {
      setWeatherResult(data);
      invalidateAllClinicalQueries();
    },
    onError: (err) => {
      const info = extractApiError(err);
      setSyncError(info.message);
    },
  });

  const manualMutation = useMutation({
    mutationFn: postManualCases,
    onMutate: () => {
      setManualError(null);
      setManualResult(null);
    },
    onSuccess: (data) => {
      setManualResult(data);
      invalidateAllClinicalQueries();
    },
    onError: (err) => {
      const info = extractApiError(err);
      setManualError(
        info.status === 409
          ? `Registro protegido (HTTP 409): ${info.message}`
          : info.message,
      );
    },
  });

  const csvMutation = useMutation({
    mutationFn: ({ file, allow }: { file: File; allow: boolean }) =>
      postUploadCasesCsv(file, allow),
    onMutate: () => {
      setCsvError(null);
      setCsvResult(null);
    },
    onSuccess: (data) => {
      setCsvResult(data);
      invalidateAllClinicalQueries();
    },
    onError: (err) => {
      const info = extractApiError(err);
      setCsvError(
        info.status === 409
          ? `Registro protegido (HTTP 409): ${info.message}`
          : info.message,
      );
    },
  });

  const handleManualSubmit = (e: FormEvent) => {
    e.preventDefault();
    setManualError(null);

    const registros = manualRows
      .filter((r) => r.fecha.trim() !== "" && r.asma.trim() !== "")
      .map((r) => ({
        fecha: r.fecha,
        asma: Number.parseInt(r.asma, 10),
      }));

    if (
      registros.length === 0 ||
      registros.some((r) => Number.isNaN(r.asma) || r.asma < 0)
    ) {
      setManualError(
        "Ingrese al menos una fecha válida y un número entero no negativo de atenciones.",
      );
      return;
    }

    manualMutation.mutate({
      registros,
      allow_override_official: allowOverrideManual,
    });
  };

  const handleCsvSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!csvFile) {
      setCsvError("Seleccione un archivo CSV con columnas 'fecha,asma'.");
      return;
    }
    csvMutation.mutate({ file: csvFile, allow: allowOverrideCsv });
  };

  const handleDownloadCsvTemplate = () => {
    const refDate = summary?.fecha_referencia ?? "2026-12-09";
    const csvSample = `fecha,asma\n${refDate},5\n`;
    const blob = new Blob([csvSample], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "plantilla_casos_geresa.csv");
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const estado = summary?.estado_datos;

  return (
    <div className="space-y-6">
      {/* Tarjetas de sincronización ETL MINSA y Open-Meteo */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Cubo MINSA */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-base font-bold text-[#0F2942]">
                <DatabaseZap className="h-5 w-5 text-[#0F766E]" />
                Actualización de Datos Oficiales MINSA
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Descarga y actualiza los registros oficiales de emergencias por asma (CIE-10: J45–J46) en la provincia de Chiclayo.
              </p>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <div>
              <span className="text-slate-500">Último cierre oficial:</span>
              <p className="font-bold text-slate-800">
                {formatIsoDateShort(estado?.ultima_fecha_asma_oficial)}
              </p>
            </div>
            <div>
              <span className="text-slate-500">Última actualización:</span>
              <p className="font-semibold text-slate-800">
                {formatDateTimeLima(estado?.ultima_sincronizacion_minsa)} (
                {estado?.estado_ultima_sincronizacion_minsa ?? "—"})
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={forceMinsa}
                onChange={(e) => setForceMinsa(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-[#0F766E]"
              />
              Forzar actualización aunque no haya cambios nuevos
            </label>

            <button
              type="button"
              disabled={minsaMutation.isPending}
              onClick={() => minsaMutation.mutate(forceMinsa)}
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {minsaMutation.isPending ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  Verificando actualización MINSA...
                </>
              ) : (
                <>
                  <CloudDownload className="h-4 w-4" />
                  Sincronizar MINSA ahora
                </>
              )}
            </button>
          </div>

          {minsaResult && (
            <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <p className="font-semibold">{minsaResult.mensaje}</p>
              {!minsaResult.omitido_por_hash &&
                minsaResult.reconciliacion_tesis && (
                  <p className="mt-1 text-[11px] text-emerald-800">
                    Fecha máxima MINSA:{" "}
                    {formatIsoDateShort(minsaResult.fecha_max_publicada_minsa)} ·
                    Reconciliación semilla:{" "}
                    {minsaResult.reconciliacion_tesis.dias_coincidentes_exactos}
                    /{minsaResult.reconciliacion_tesis.dias_evaluados} días (
                    {
                      minsaResult.reconciliacion_tesis
                        .porcentaje_coincidencia_exacta
                    }
                    %)
                  </p>
                )}
            </div>
          )}
        </section>

        {/* Open-Meteo */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-[#0F2942]">
              <CloudDownload className="h-5 w-5 text-[#0F766E]" />
              Sincronización Clima y Aire (Open-Meteo)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Actualiza PM2.5, SO₂, temperatura, DTR y humedad específica (g/kg) hasta hoy + 7 días.
            </p>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <div>
              <span className="text-slate-500">Cobertura climática:</span>
              <p className="font-bold text-slate-800">
                Hasta {formatIsoDateShort(estado?.ultima_fecha_clima)}
              </p>
            </div>
            <div>
              <span className="text-slate-500">Última ejecución clima:</span>
              <p className="font-semibold text-slate-800">
                {formatDateTimeLima(estado?.ultima_sincronizacion_clima)} (
                {estado?.estado_ultima_sincronizacion ?? "—"})
              </p>
            </div>
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              disabled={weatherMutation.isPending}
              onClick={() => weatherMutation.mutate()}
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {weatherMutation.isPending ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  Sincronizando Open-Meteo...
                </>
              ) : (
                <>
                  <RefreshCw className="h-4 w-4" />
                  Sincronizar Clima y Aire (+7 d)
                </>
              )}
            </button>
          </div>

          {weatherResult && (
            <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <p className="font-semibold">{weatherResult.mensaje}</p>
              <p className="mt-1 text-[11px] text-emerald-800">
                Rango humedad específica:{" "}
                {weatherResult.humedad_especifica_gkg_rango.min} –{" "}
                {weatherResult.humedad_especifica_gkg_rango.max} g/kg
              </p>
            </div>
          )}
        </section>
      </div>

      {syncError && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{syncError}</span>
        </div>
      )}

      {/* Formularios de brecha mensual: Registro Rápido y Carga CSV */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Registro Rápido */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-[#0F2942]">
            Registro Rápido Manual (Brecha Mensual GERESA)
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Registra conteos diarios recientes como <code>MANUAL_GERESA</code>; se sobrescriben automáticamente al llegar el cierre oficial de MINSA.
          </p>

          <form onSubmit={handleManualSubmit} className="mt-4 space-y-3">
            {manualRows.map((row, idx) => (
              <div key={row.id} className="flex items-center gap-2">
                <input
                  type="date"
                  value={row.fecha}
                  onChange={(e) =>
                    setManualRows((prev) =>
                      prev.map((item) =>
                        item.id === row.id
                          ? { ...item, fecha: e.target.value }
                          : item,
                      ),
                    )
                  }
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  required
                />
                <input
                  type="number"
                  min={0}
                  max={1000}
                  placeholder="Casos asma"
                  value={row.asma}
                  onChange={(e) =>
                    setManualRows((prev) =>
                      prev.map((item) =>
                        item.id === row.id
                          ? { ...item, asma: e.target.value }
                          : item,
                      ),
                    )
                  }
                  className="w-32 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  required
                />
                {manualRows.length > 1 && (
                  <button
                    type="button"
                    aria-label={`Quitar fila ${idx + 1}`}
                    onClick={() =>
                      setManualRows((prev) =>
                        prev.filter((item) => item.id !== row.id),
                      )
                    }
                    className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            ))}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <button
                type="button"
                onClick={() =>
                  setManualRows((prev) => [
                    ...prev,
                    {
                      id: Date.now(),
                      fecha: summary?.fecha_referencia ?? "2026-12-09",
                      asma: "",
                    },
                  ])
                }
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3.5 w-3.5" /> Agregar día
              </button>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={allowOverrideManual}
                  onChange={(e) => setAllowOverrideManual(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-[#0F766E]"
                />
                Permitir sobrescribir oficiales
              </label>
            </div>

            <button
              type="submit"
              disabled={manualMutation.isPending}
              className="w-full rounded-lg bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {manualMutation.isPending
                ? "Guardando registros..."
                : "Guardar conteos MANUAL_GERESA"}
            </button>
          </form>

          {manualError && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{manualError}</span>
            </div>
          )}

          {manualResult && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#15803D]" />
              <span>{manualResult.mensaje}</span>
            </div>
          )}
        </section>

        {/* Carga CSV */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="flex items-center gap-1.5 text-sm font-bold text-[#0F2942]">
                <FileSpreadsheet className="h-4 w-4 text-[#0F766E]" />
                Carga Masiva CSV (<code>fecha,asma</code>)
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Formato aceptado: columnas <code>fecha</code> (YYYY-MM-DD o DD/MM/YYYY) y <code>asma</code>.
              </p>
            </div>
            <button
              type="button"
              onClick={handleDownloadCsvTemplate}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Plantilla CSV
            </button>
          </div>

          <form onSubmit={handleCsvSubmit} className="mt-4 space-y-3">
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full rounded-lg border border-slate-300 bg-slate-50 p-2 text-xs text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-[#0F2942] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-slate-800"
            />

            <label className="inline-flex items-center gap-2 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={allowOverrideCsv}
                onChange={(e) => setAllowOverrideCsv(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-[#0F766E]"
              />
              Permitir sobrescribir fechas oficiales cerradas
            </label>

            <button
              type="submit"
              disabled={csvMutation.isPending}
              className="w-full rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {csvMutation.isPending
                ? "Procesando archivo CSV..."
                : "Subir y registrar CSV (MANUAL_GERESA)"}
            </button>
          </form>

          {csvError && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{csvError}</span>
            </div>
          )}

          {csvResult && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#15803D]" />
              <span>{csvResult.mensaje}</span>
            </div>
          )}
        </section>
      </div>

      {/* Historial de ejecuciones ETL */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#0F2942]">
              Historial de Actualizaciones
            </h3>
            <p className="text-xs text-slate-500">
              Registro cronológico de actualizaciones de datos MINSA y Open-Meteo.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={logTipo}
              onChange={(e) => {
                setLogPage(1);
                setLogTipo(e.target.value as TipoEtl | "");
              }}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
            >
              <option value="">Todos los orígenes</option>
              <option value="MINSA_ZIP">MINSA_ZIP</option>
              <option value="OPEN_METEO">OPEN_METEO</option>
            </select>

            <button
              type="button"
              onClick={() => void logsQuery.refetch()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refrescar
            </button>
          </div>
        </div>

        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-semibold">ID</th>
                <th className="py-2 pr-3 font-semibold">Tipo</th>
                <th className="py-2 pr-3 font-semibold">Estado</th>
                <th className="py-2 pr-3 font-semibold">Filas</th>
                <th className="py-2 pr-3 font-semibold">Verificación</th>
                <th className="py-2 pr-3 font-semibold">Detalle</th>
                <th className="py-2 text-right font-semibold">Ejecutado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(logsQuery.data?.items ?? []).map((log) => (
                <tr key={log.id} className="hover:bg-slate-50">
                  <td className="py-2 pr-3 font-mono text-slate-600">
                    #{log.id}
                  </td>
                  <td className="py-2 pr-3 font-semibold text-slate-800">
                    {log.tipo}
                  </td>
                  <td className="py-2 pr-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        log.estado === "COMPLETADO"
                          ? "bg-emerald-100 text-emerald-800"
                          : log.estado === "OMITIDO_SIN_CAMBIOS"
                            ? "bg-sky-100 text-sky-800"
                            : "bg-red-100 text-red-800"
                      }`}
                    >
                      {log.estado}
                    </span>
                  </td>
                  <td className="py-2 pr-3 text-slate-700">
                    {log.filas_procesadas}
                  </td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-slate-500">
                    {log.sha256 ? `${log.sha256.slice(0, 12)}…` : "—"}
                  </td>
                  <td className="max-w-md py-2 pr-3 text-slate-600">
                    {log.detalle ?? "—"}
                  </td>
                  <td className="py-2 text-right text-slate-600">
                    {formatDateTimeLima(log.ejecutado_en)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {logsQuery.data && (
          <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
            <span>
              Total: {logsQuery.data.total} registros · Página{" "}
              {logsQuery.data.page} de {logsQuery.data.total_pages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={logPage <= 1}
                onClick={() => setLogPage((p) => Math.max(1, p - 1))}
                className="rounded border border-slate-300 px-2.5 py-1 font-medium disabled:opacity-40"
              >
                Anterior
              </button>
              <button
                type="button"
                disabled={logPage >= logsQuery.data.total_pages}
                onClick={() => setLogPage((p) => p + 1)}
                className="rounded border border-slate-300 px-2.5 py-1 font-medium disabled:opacity-40"
              >
                Siguiente
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
