\# Reglas del Backend, Motor ML (LightGBM + SHAP), MariaDB y ETL



\## 1. Entorno Docker y Dependencias Exactas

\- Base recomendada: `python:3.13-slim` (verificar disponibilidad de 3.13.x; instalar `libgomp1` vía `apt-get` porque LightGBM lo requiere en Linux).

\- Fijar versiones compatibles con los `.pkl` serializados en Colab:

&#x20; - `pandas==2.2.3`

&#x20; - `numpy==2.4.6`

&#x20; - `scikit-learn==1.6.1`

&#x20; - `lightgbm==4.6.0`

&#x20; - `shap==0.54.1`

&#x20; - `joblib`, `openpyxl`, `fastapi`, `uvicorn\[standard]`, `sqlalchemy`, `pymysql`, `cryptography`, `pydantic-settings`, `httpx`, `apscheduler`.

\- Excluir `Modelo\_Predictivo\_Asma\_Chiclayo.ipynb` y archivos temporales con `.dockerignore`.

\- Al arrancar FastAPI (`lifespan`), cargar ambos `.pkl` y `metadata\_modelos\_app.json` una sola vez en memoria y validar que `list(model.feature\_name\_) == metadata\[escala]\["features"]`.



\## 2. Ingeniería de Características Exacta (Paridad 100 % con `Modelo\_Predictivo\_Asma\_Chiclayo.ipynb`)

Las funciones de producción deben replicar línea por línea la lógica validada en el entrenamiento, \*\*siempre con `.shift(1)` en ventanas móviles/exponenciales y separando bloques `<= 2019` y `>= 2021`\*\*:



\### Escala Diaria (109 features exactas)

\- `env\_cols = \['PM2.5\_mean', 'PM2.5\_max', 'SO2\_mean', 'SO2\_max', 'Temp\_mean', 'Temp\_min', 'DTR', 'Humedad\_mean']`

&#x20; - Para cada `col` en `env\_cols`: lags `\[1, 2, 3, 5, 7]` y rolling means `.shift(1).rolling(w).mean()` para `w in \[3, 7, 15, 30]`.

\- Inercia epidemiológica de `Asma`:

&#x20; - `Asma\_lag1`..`Asma\_lag7`

&#x20; - `Asma\_roll3`, `Asma\_roll7`, `Asma\_roll14`, `Asma\_roll30` con `.shift(1).rolling(w).mean()`

&#x20; - `Asma\_ewm7 = Asma.shift(1).ewm(span=7, adjust=False).mean()`

&#x20; - `Asma\_ewm14 = Asma.shift(1).ewm(span=14, adjust=False).mean()`

&#x20; - `Asma\_std7 = Asma.shift(1).rolling(7).std()`

&#x20; - `Asma\_same\_dow\_4w = (Asma.shift(7) + Asma.shift(14) + Asma.shift(21) + Asma.shift(28)) / 4.0`

\- Calendario: `dia\_semana` (`dayofweek`), `mes`, `dia\_anio` (`dayofyear`), `es\_lunes` (`dia\_semana == 0`), `es\_finde` (`dia\_semana >= 5`), `dia\_sem\_sin/cos` (`/7.0`), `mes\_sin/cos` (`/12.0`).

\- Reordenar columnas exactamente según `metadata\["escala\_diaria"]\["features"]` y aplicar `np.clip(pred, 0, None)`.



\### Escala Semanal (48 features exactas, `W-SUN`)

\- Remuestreo `resample('W-SUN')` reteniendo solo semanas completas de 7 días (`dias\_en\_sem == 7`):

&#x20; - `Asma`: `sum` (y `count` para validar 7 días)

&#x20; - `PM2.5\_mean`: `mean`, `PM2.5\_max`: `max`

&#x20; - `SO2\_mean`: `mean`, `SO2\_max`: `max`

&#x20; - `Temp\_mean`: `mean`, `Temp\_min`: `min`

&#x20; - `DTR`: `mean`, `Humedad\_mean`: `mean`

\- Para `\['PM2.5\_mean', 'PM2.5\_max', 'SO2\_mean', 'Temp\_mean', 'DTR', 'Humedad\_mean']`: lags `\[1, 2, 3, 4]` y `roll4 = .shift(1).rolling(4).mean()`.

\- Para `Asma`: lags `\[1, 2, 3, 4]`, `Asma\_roll4 = .shift(1).rolling(4).mean()`, `Asma\_ewm4 = .shift(1).ewm(span=4, adjust=False).mean()`.

\- Calendario: `mes`, `sem\_anio` (`isocalendar().week.astype(int)`), `sem\_sin/cos` (`/52.0`).

\- Reordenar exactamente según `metadata\["escala\_semanal"]\["features"]` y aplicar `np.clip(pred, 0, None)`.



\## 3. Reglas de Alertas y Explicabilidad TreeSHAP

\- Nivel de riesgo (ambas escalas):

&#x20; - \*\*Bajo (Verde):\*\* `pred < corte\_calibrado\_f1 \* 0.80`

&#x20; - \*\*Moderado / Vigilancia (Ámbar):\*\* `corte\_calibrado\_f1 \* 0.80 <= pred < corte\_calibrado\_f1`

&#x20; - \*\*Alerta Calibrada (Naranja):\*\* `corte\_calibrado\_f1 <= pred < umbral\_alerta\_p75`

&#x20; - \*\*Alerta Alta / P75 (Rojo):\*\* `pred >= umbral\_alerta\_p75`

\- Bandera binaria oficial de alerta de la tesis: `alerta\_activa = pred >= corte\_calibrado\_f1\_lightgbm`.

\- Explicabilidad: usar `shap.TreeExplainer(model)` en espacio log-margin (`ln(ŷ)`), devolviendo el valor base (`base\_value`), los top factores con su valor SHAP, efecto multiplicativo `exp(shap\_value)` (en %) y agrupación en 4 bloques de la tesis: `Inercia epidemiológica`, `Contaminantes atmosféricos`, `Meteorología` y `Calendario`.



\## 4. Clima y Calidad del Aire en Vivo (Open-Meteo)

\- Coordenadas de Chiclayo (centroide del cuadrante de tesis lat −6.85 a −6.70, lon −79.95 a −79.75): `lat = -6.7714`, `lon = -79.8409`, zona horaria `America/Lima` (UTC-5).

\- Endpoints Open-Meteo (sin API key):

&#x20; - Meteorología (histórico/archivo y pronóstico): `temperature\_2m`, `relative\_humidity\_2m`, `surface\_pressure`.

&#x20; - Calidad del aire: `pm2\_5`, `sulphur\_dioxide` (ambos en `µg/m³`).

\- \*\*Conversión obligatoria a humedad específica (g/kg) por hora antes de agregar a diario (mean/max/min):\*\*

&#x20; - `es = 6.112 \* exp((17.67 \* T\_c) / (T\_c + 243.5))`

&#x20; - `e = (RH\_pct / 100.0) \* es`

&#x20; - `q\_gkg = 1000.0 \* (0.622 \* e) / (P\_hpa - 0.378 \* e)` (si faltara presión horaria, usar fallback `1013.25 hPa`).

\- Calcular `DTR = Temp\_max - Temp\_min`.



\## 5. ETL Automático del Cubo MINSA y Brecha Mensual

\- URL oficial: `https://files.minsa.gob.pe/public.php/dav/files/eybndFEixWSqszX/?accept=zip`

\- \*\*Paso obligatorio antes de programar el parser:\*\* inspeccionar el contenido real del ZIP descargado (estructura de carpetas, nombres de archivo, hojas/columnas exactas) sin asumir encabezados.

\- \*\*Filtros exactos verificados contra `BD 2017-2026.xlsx`:\*\*

&#x20; - Diagnóstico: `CIEX\[cod\_cat] IN {"J45", "J46"}` (agrupa `J450`, `J451`, `J458`, `J459`, `J4591`, `J46X`).

&#x20; - Ubicación geográfica: residencia del paciente `RESIDENCIA\[prov] == "CHICLAYO"` (NO filtrar por RENAES/establecimiento).

&#x20; - UPS: `UPS\[desups] == "EMERGENCIA"`.

&#x20; - Etapa de vida y sexo: sin filtrar (`All`).

\- \*\*Eficiencia en memoria (VM Kiri 8 GB RAM):\*\* descargar por streaming a disco temporal, calcular `SHA-256` para omitir reprocesos si no cambió, y leer archivos grandes por bloques (`read\_only=True` en openpyxl o `chunksize` en CSV).

\- \*\*Prueba de cuadre obligatoria:\*\* verificar que las fechas solapadas entre el cubo MINSA parseado y `BD 2017-2026.xlsx` coincidan en sus conteos diarios de `Asma`.

\- \*\*Manejo transparente de la brecha mensual (entre último corte MINSA y hoy):\*\*

&#x20; 1. Permitir registro rápido manual / carga CSV de conteos diarios recientes (`fuente\_asma = 'MANUAL\_GERESA'`) que se sobrescriben automáticamente cuando llega el cierre oficial (`fuente\_asma = 'MINSA\_OFICIAL'`).

&#x20; 2. Para los días sin conteo real registrado hasta el horizonte de pronóstico (+7 días), ejecutar \*\*inferencia recursiva (autoregresiva)\*\* alimentando `ŷ` como insumo de `Asma\_lag` y devolviendo obligatoriamente `modo\_inercia = "REAL" | "MIXTO" | "RECURSIVO"` y `dias\_sin\_dato\_oficial` en la respuesta JSON.



\## 6. Base de Datos (MariaDB 10.6)

Tablas mínimas limpias (SQLAlchemy):

\- `daily\_records`: `fecha` (PK, DATE), `asma` (INT, nullable para días futuros), `fuente\_asma` (ENUM: `SEED\_TESIS`, `MINSA\_OFICIAL`, `MANUAL\_GERESA`, `PENDIENTE`), las 13 columnas ambientales (`pm25\_mean/max/min`, `so2\_mean/max/min`, `temp\_mean/max/min`, `dtr`, `humedad\_mean/max/min`), `fuente\_clima` (`MERRA2\_SEED`, `OPEN\_METEO\_ARCHIVE`, `OPEN\_METEO\_FORECAST`), `updated\_at`.

\- `predictions\_log`: `id`, `escala` (`DIARIA`/`SEMANAL`), `fecha\_objetivo`, `prediccion`, `alerta\_activa`, `nivel\_riesgo`, `modo\_inercia`, `shap\_json` (JSON), `created\_at`.

\- `etl\_sync\_logs`: `id`, `tipo` (`MINSA\_ZIP`/`OPEN\_METEO`), `estado`, `sha256`, `filas\_procesadas`, `detalle`, `ejecutado\_en`.

