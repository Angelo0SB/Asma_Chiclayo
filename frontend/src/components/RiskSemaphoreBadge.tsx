import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";

import type { NivelRiesgo } from "../types/api";
import { RISK_META } from "../utils/epidemiology";

interface RiskSemaphoreBadgeProps {
  nivel: NivelRiesgo;
  alertaActiva: boolean;
  compact?: boolean;
}

export function RiskSemaphoreBadge({
  nivel,
  alertaActiva,
  compact = false,
}: RiskSemaphoreBadgeProps) {
  const meta = RISK_META[nivel];
  const Icon =
    nivel === "BAJO"
      ? CheckCircle2
      : nivel === "MODERADO"
        ? ShieldAlert
        : AlertTriangle;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${meta.bgClass} ${meta.textClass} ${meta.borderClass} ${
        compact ? "px-2.5 py-0.5 text-xs" : "px-3 py-1 text-xs"
      }`}
      title={meta.description}
    >
      <span className={`h-2 w-2 rounded-full ${meta.dotClass}`} />
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{compact ? meta.shortLabel : meta.label}</span>
      {alertaActiva && !compact && (
        <span className="ml-1 rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide">
          Alerta activa
        </span>
      )}
    </span>
  );
}
