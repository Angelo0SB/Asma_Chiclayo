import { Activity } from "lucide-react";

import type { ModoInercia } from "../types/api";
import { INERTIA_META } from "../utils/epidemiology";

interface InertiaBadgeProps {
  modo: ModoInercia;
  diasSinDatoOficial: number;
  compact?: boolean;
}

export function InertiaBadge({
  modo,
  diasSinDatoOficial,
  compact = false,
}: InertiaBadgeProps) {
  const meta = INERTIA_META[modo];

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium ${meta.badgeClass}`}
      title={`${meta.detailPrefix}. Días sin cierre oficial MINSA: ${diasSinDatoOficial}.`}
    >
      <Activity className="h-3.5 w-3.5 shrink-0" />
      <span>
        {meta.label}
        {!compact && modo === "RECURSIVO"
          ? " (pendiente de cierre mensual MINSA)"
          : ""}
      </span>
      <span className="rounded bg-white/75 px-1.5 py-0.2 font-semibold">
        {diasSinDatoOficial} d sin cierre
      </span>
    </span>
  );
}
