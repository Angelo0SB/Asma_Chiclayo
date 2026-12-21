import type { ModoInercia, NivelRiesgo } from "../types/api";

export const OFFICIAL_THRESHOLDS = {
  DIARIA: {
    corteF1: 9.8008,
    umbralP75: 11.0,
    unidad: "casos/día",
  },
  SEMANAL: {
    corteF1: 72.2816,
    umbralP75: 73.0,
    unidad: "casos/semana",
  },
} as const;

export const RISK_META: Record<
  NivelRiesgo,
  {
    label: string;
    shortLabel: string;
    hex: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    dotClass: string;
    description: string;
  }
> = {
  BAJO: {
    label: "Riesgo Bajo",
    shortLabel: "Bajo",
    hex: "#15803D",
    bgClass: "bg-emerald-50",
    textClass: "text-[#15803D]",
    borderClass: "border-emerald-200",
    dotClass: "bg-[#15803D]",
    description: "Demanda dentro del rango habitual esperado.",
  },
  MODERADO: {
    label: "Vigilancia Moderada",
    shortLabel: "Moderado",
    hex: "#D97706",
    bgClass: "bg-amber-50",
    textClass: "text-[#D97706]",
    borderClass: "border-amber-200",
    dotClass: "bg-[#D97706]",
    description: "Acercamiento al umbral de alerta preventiva.",
  },
  ALERTA_CALIBRADA: {
    label: "Alerta Preventiva",
    shortLabel: "Alerta Preventiva",
    hex: "#EA580C",
    bgClass: "bg-orange-50",
    textClass: "text-[#EA580C]",
    borderClass: "border-orange-200",
    dotClass: "bg-[#EA580C]",
    description: "Supera el umbral de alerta preventiva (9.8 casos/día o 72.3 casos/sem).",
  },
  ALERTA_ALTA_P75: {
    label: "Alerta Crítica",
    shortLabel: "Alerta Crítica",
    hex: "#DC2626",
    bgClass: "bg-red-50",
    textClass: "text-[#DC2626]",
    borderClass: "border-red-200",
    dotClass: "bg-[#DC2626]",
    description: "Supera el umbral crítico de alta demanda histórica (11 casos/día o 73 casos/sem).",
  },
};

export const INERTIA_META: Record<
  ModoInercia,
  {
    label: string;
    badgeClass: string;
    detailPrefix: string;
  }
> = {
  REAL: {
    label: "Datos oficiales al día",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    detailPrefix: "Calculado con reportes oficiales recientes de MINSA/GERESA",
  },
  MIXTO: {
    label: "Estimación combinada",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
    detailPrefix: "Combina reportes oficiales recientes con proyecciones de los días pendientes",
  },
  RECURSIVO: {
    label: "Estimación proyectada",
    badgeClass: "bg-sky-50 text-sky-900 border-sky-200",
    detailPrefix: "Sin cierre oficial reciente; proyecta la tendencia con clima y calidad del aire",
  },
};

export function formatIsoDateShort(isoDate: string | null | undefined): string {
  if (!isoDate) return "—";
  const parts = isoDate.slice(0, 10).split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function formatIsoDateLong(isoDate: string | null | undefined): string {
  if (!isoDate) return "—";
  const dt = new Date(`${isoDate.slice(0, 10)}T12:00:00-05:00`);
  if (Number.isNaN(dt.getTime())) return isoDate;
  return new Intl.DateTimeFormat("es-PE", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(dt);
}

export function formatDateTimeLima(
  isoDateTime: string | null | undefined,
): string {
  if (!isoDateTime) return "Sin registro";
  const dt = new Date(isoDateTime);
  if (Number.isNaN(dt.getTime())) return isoDateTime;
  return new Intl.DateTimeFormat("es-PE", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dt);
}

export function formatNumber(val: number | null | undefined, decimals = 2): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return val.toLocaleString("es-PE", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}
