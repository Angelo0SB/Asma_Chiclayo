\# AGENTS.md — Sistema Predictivo de Emergencias por Asma en Chiclayo (CIE-10: J45–J46)



\## 1. Contexto y Alcance del Sistema

Plataforma de alerta temprana epidemiológica en doble escala temporal (Diaria y Semana Epidemiológica W-SUN) para estimar emergencias por crisis de asma (CIE-10: J45 y J46) asociadas a contaminación del aire y meteorología en la provincia de Chiclayo, Lambayeque, Perú.



\## 2. Arquitectura Oficial (Obligatoria)

\- `backend/`: Python 3.13 + FastAPI + SQLAlchemy + MariaDB 10.6 + LightGBM 4.6.0 + SHAP 0.54.1 + APScheduler.

\- `frontend/`: React + Vite + TypeScript + Tailwind CSS (Panel web gerencial/epidemiológico para GERESA Lambayeque y hospitales de Chiclayo).

\- `mobile/`: Flutter (App móvil nativa de alertas en campo). \*\*Se desarrolla y compila en Windows fuera de Docker/Kiri\*\*, consumiendo la misma API REST de `backend/`.

\- `docker-compose.yml` (en la raíz): Orquesta únicamente `db` (`mariadb:10.6`), `backend` y `frontend` para ejecutarse en \*\*Kiri\*\* (VM Linux de 2 CPU / 8 GB RAM).



\## 3. Reglas Innegociables

1\. \*\*Modelos en producción (SOLO 2):\*\* Utilizar únicamente `backend/models/modelo\_lightgbm\_poisson\_diario.pkl` y `backend/models/modelo\_lightgbm\_poisson\_semanal.pkl`. \*\*PROHIBIDO\*\* cargar, entrenar, exponer o mencionar Random Forest en el aplicativo (fue solo modelo base de contraste en la tesis). No reentrenar los `.pkl` automáticamente; son artefactos congelados.

2\. \*\*Fuente de verdad del contrato ML:\*\* `backend/data/metadata\_modelos\_app.json` define el orden exacto de las `109` features diarias y `48` features semanales, así como los umbrales oficiales:

&#x20;  - Escala Diaria: `umbral\_alerta\_p75 = 11.0`, `corte\_calibrado\_f1\_lightgbm = 9.8008`.

&#x20;  - Escala Semanal (W-SUN): `umbral\_alerta\_p75 = 73.0`, `corte\_calibrado\_f1\_lightgbm = 72.2816`.

3\. \*\*Semilla histórica:\*\* `backend/data/BD 2017-2026.xlsx` (hoja `Base de datos`, 3,530 filas del 2017-01-01 al 2026-08-31, 15 columnas). El año 2020 se conserva en base de datos para auditoría visual pero se excluye estrictamente de cualquier cálculo de rezagos/ventanas mediante la regla anti-salto temporal (bloques `<= 2019` y `>= 2021` separados).

4\. \*\*Humedad específica (CRÍTICO):\*\* Los modelos esperan `Humedad\_mean`, `Humedad\_max` y `Humedad\_min` en \*\*g/kg\*\* (rango histórico 9.76–19.37 g/kg), NO humedad relativa en `%`. Todo dato proveniente de Open-Meteo debe convertirse mediante fórmula psicrométrica antes de persistirse o inferirse.

5\. \*\*Idioma y tono:\*\* Todo texto de interfaz, reportes y documentación debe estar en \*\*español de Perú\*\* (trato profesional clínico-epidemiológico; jamás usar voseo ni español peninsular como "vosotros" o "imaginad").

6\. \*\*Validación antes de avanzar:\*\* Al finalizar cada fase, ejecutar pruebas automatizadas verificables y reportar exactamente qué se probó y su resultado.

