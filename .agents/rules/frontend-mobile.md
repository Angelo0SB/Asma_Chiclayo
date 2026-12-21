\# Reglas de Frontend Web (React) y App Móvil (Flutter)



\## 1. Identidad Visual y Principios UX (Salud Pública / Epidemiología)

\- Enfoque visual: limpio, clínico, de alta legibilidad para médicos, epidemiólogos de GERESA Lambayeque y tomadores de decisión hospitalaria (estilo dashboard epidemiológico institucional, fondo claro por defecto, tipografía nítida, alto contraste en el semáforo de alertas).

\- Semáforo consistente en Web y Móvil:

&#x20; - Verde (`#15803D`): Riesgo Bajo

&#x20; - Ámbar (`#D97706`): Vigilancia / Moderado

&#x20; - Naranja (`#EA580C`): Alerta Operativa Calibrada (≥ 9.80 casos/día o ≥ 72.28 casos/semana)

&#x20; - Rojo (`#DC2626`): Alerta Alta P75 (≥ 11 casos/día o ≥ 73 casos/semana)

\- Transparencia científica obligatoria: mostrar siempre una insignia clara cuando una predicción utiliza inercia `REAL`, `MIXTA` o `RECURSIVA (pendiente de cierre mensual MINSA)`.

\- Nunca mencionar ni mostrar opciones de Random Forest; mostrar siempre la identificación del modelo: \*\*LightGBM Poisson (Doble Escala)\*\*.



\## 2. Frontend Web (`frontend/` — React + Vite + TypeScript en Kiri)

\- Stack: React 18+, TypeScript estricto, Vite, Tailwind CSS, Recharts (o Apache ECharts) para gráficos interactivos, TanStack Query / Axios para consumo de API.

\- Módulos mínimos del panel web:

&#x20; 1. \*\*Tablero de Alerta Temprana (Doble Escala):\*\* KPIs de hoy, mañana y semana epidemiológica actual (W-SUN), semáforo de alerta, comparación contra `corte F1` y `umbral P75`, estado de calidad del aire en Chiclayo (PM2.5 vs límite OMS 15 µg/m³, SO2, Temp, DTR, Humedad específica g/kg).

&#x20; 2. \*\*Pronóstico 7 Días y Serie Histórica:\*\* gráfico interactivo de atenciones reales vs. predichas (diaria y semanal) con bandas de referencia `Corte F1` y `P75`, filtro por rango de fechas y exclusión explicada del año 2020.

&#x20; 3. \*\*Explicabilidad SHAP (TreeSHAP):\*\* gráfico de contribución (waterfall/barras divergentes) por fecha seleccionada mostrando cuánto aporta cada variable y el resumen por los 4 bloques (Inercia, Contaminantes, Meteorología, Calendario).

&#x20; 4. \*\*Simulador de Escenarios ("¿Qué pasaría si..."):\*\* controles deslizantes para ajustar `PM2.5`, `SO2`, `Temperatura`, `DTR` y `Humedad` y recalcular en vivo la predicción diaria/semanal y sus valores SHAP sin alterar la base de datos.

&#x20; 5. \*\*Gestión de Datos y ETL MINSA:\*\* botón para ejecutar sincronización manual con el ZIP oficial de MINSA y Open-Meteo, tabla de historial `etl\_sync\_logs`, y formulario de \*\*Registro Rápido / Carga CSV\*\* de atenciones recientes mientras se publica el consolidado mensual.



\## 3. App Móvil (`mobile/` — Flutter en Windows fuera de Kiri)

\- Arquitectura limpia por features (`core/`, `data/`, `presentation/`), consumo de la API FastAPI con URL configurable (por defecto apuntando a la IP local del host de Kiri, editable en Ajustes para pruebas en celular físico o emulador).

\- Pantallas enfocadas en uso operativo en campo (4 tabs):

&#x20; 1. \*\*Inicio / Alertas:\*\* tarjeta principal con semáforo diario y semanal, casos esperados, etiqueta de modo de inercia (`Real`/`Recursivo`) y resumen ambiental de Chiclayo hoy.

&#x20; 2. \*\*Pronóstico:\*\* proyección de los próximos 7 días + tendencia de las últimas semanas epidemiológicas con líneas de corte F1 y P75.

&#x20; 3. \*\*Factores (SHAP):\*\* top 8 factores que impulsan o reducen el riesgo de hoy explicados en lenguaje claro para personal de salud.

&#x20; 4. \*\*Registro y Ajustes:\*\* ingreso rápido de casos del día (para personal autorizado), última sincronización MINSA/Open-Meteo, botón de actualización, configuración de IP del servidor y alertas locales de prueba cuando se supere el corte calibrado.

