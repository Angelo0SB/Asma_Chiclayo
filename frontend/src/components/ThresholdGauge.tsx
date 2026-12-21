import type { NivelRiesgo } from "../types/api";
import { formatNumber, RISK_META } from "../utils/epidemiology";

interface ThresholdGaugeProps {
  prediccion: number;
  corteF1: number;
  umbralP75: number;
  nivel: NivelRiesgo;
  unidad: string;
}

export function ThresholdGauge({
  prediccion,
  corteF1,
  umbralP75,
  nivel,
  unidad,
}: ThresholdGaugeProps) {
  const maxScale = Math.max(umbralP75 * 1.35, prediccion * 1.15, 1);
  const predPct = Math.min(100, Math.max(0, (prediccion / maxScale) * 100));
  const f1Pct = Math.min(100, (corteF1 / maxScale) * 100);
  const p75Pct = Math.min(100, (umbralP75 / maxScale) * 100);
  const meta = RISK_META[nivel];

  return (
    <div className="space-y-1.5">
      <div className="relative h-3 w-full overflow-visible rounded-full bg-slate-100 ring-1 ring-slate-200">
        <div
          className="h-full rounded-full transition-all duration-300"
          style={{
            width: `${predPct}%`,
            backgroundColor: meta.hex,
          }}
        />
        <div
          className="absolute -top-1 bottom-[-4px] w-0.5 bg-[#EA580C]"
          style={{ left: `${f1Pct}%` }}
          title={`Umbral de alerta preventiva calibrado: ${formatNumber(corteF1, 2)} ${unidad}`}
        />
        <div
          className="absolute -top-1 bottom-[-4px] w-0.5 bg-[#DC2626]"
          style={{ left: `${p75Pct}%` }}
          title={`Umbral de alerta crítica histórica: ${formatNumber(umbralP75, 0)} ${unidad}`}
        />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
        <span>
          Alerta preventiva:{" "}
          <strong className="text-[#EA580C]">
            {formatNumber(corteF1, 1)}
          </strong>
        </span>
        <span>
          Alerta crítica:{" "}
          <strong className="text-[#DC2626]">
            {formatNumber(umbralP75, 0)}
          </strong>{" "}
          {unidad}
        </span>
      </div>
    </div>
  );
}
