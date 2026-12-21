import type { ReactNode } from "react";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  Database,
  LayoutDashboard,
  Sliders,
} from "lucide-react";

import type { HealthResponse } from "../types/api";

export type NavTabId =
  | "dashboard"
  | "history"
  | "explain"
  | "simulate"
  | "data";

interface AppShellProps {
  activeTab: NavTabId;
  onSelectTab: (tab: NavTabId) => void;
  health?: HealthResponse;
  children: ReactNode;
}

const NAV_ITEMS: Array<{
  id: NavTabId;
  label: string;
  shortLabel: string;
  icon: typeof LayoutDashboard;
}> = [
  {
    id: "dashboard",
    label: "Tablero Principal",
    shortLabel: "Tablero",
    icon: LayoutDashboard,
  },
  {
    id: "history",
    label: "Pronóstico e Histórico",
    shortLabel: "Histórico",
    icon: BarChart3,
  },
  {
    id: "explain",
    label: "Explicabilidad TreeSHAP",
    shortLabel: "TreeSHAP",
    icon: BrainCircuit,
  },
  {
    id: "simulate",
    label: "Simulador de Escenarios",
    shortLabel: "Simulador",
    icon: Sliders,
  },
  {
    id: "data",
    label: "Gestión de Datos y ETL MINSA",
    shortLabel: "Datos y ETL",
    icon: Database,
  },
];

export function AppShell({
  activeTab,
  onSelectTab,
  health,
  children,
}: AppShellProps) {
  const dbOk = health?.base_datos.conectado ?? false;
  const modelsOk = health?.modelos_activos.cargados ?? false;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white shadow-sm">
        <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#0F2942] text-white shadow-sm">
                <Activity className="h-6 w-6" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-lg font-bold tracking-tight text-[#0F2942] sm:text-xl">
                    Alerta Temprana de Emergencias por Asma — Chiclayo
                  </h1>
                  <span className="rounded-md bg-teal-50 px-2 py-0.5 text-xs font-semibold text-teal-800 ring-1 ring-teal-200">
                    CIE-10: J45–J46
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-slate-600 sm:text-sm">
                  GERESA Lambayeque · Vigilancia Epidemiológica y Ambiental ·{" "}
                  <strong className="font-semibold text-slate-800">
                    LightGBM Poisson — Doble Escala
                  </strong>
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-medium ${
                  dbOk && modelsOk
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-amber-200 bg-amber-50 text-amber-800"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    dbOk && modelsOk ? "bg-[#15803D]" : "bg-[#D97706]"
                  }`}
                />
                {health
                  ? dbOk && modelsOk
                    ? `API operativa · ${health.base_datos.registros_diarios_cargados.toLocaleString("es-PE")} días en MariaDB`
                    : "Verificando servicio"
                  : "Conectando con API..."}
              </span>
              <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 font-medium text-slate-700">
                109 vars. diarias · 48 vars. W-SUN
              </span>
            </div>
          </div>

          <nav
            aria-label="Navegación principal"
            className="mt-4 flex gap-1.5 overflow-x-auto pb-1"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectTab(item.id)}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#0F2942] text-white shadow-sm"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="hidden sm:inline">{item.label}</span>
                  <span className="sm:hidden">{item.shortLabel}</span>
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {children}
      </main>

      <footer className="mt-10 border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-1 px-4 py-4 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <span>
            Sistema Predictivo Epidemiológico · Provincia de Chiclayo (lat −6.7714, lon −79.8409)
          </span>
          <span>
            Modelo oficial: LightGBM Poisson (Doble Escala) · Humedad específica en g/kg
          </span>
        </div>
      </footer>
    </div>
  );
}
