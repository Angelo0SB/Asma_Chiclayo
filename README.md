# Sistema Predictivo de Emergencias por Asma en Chiclayo (CIE-10: J45–J46)

Plataforma de alerta temprana epidemiológica en doble escala temporal (**Diaria** y **Semana Epidemiológica W-SUN**) para estimar atenciones de emergencia por crisis de asma (CIE-10: **J45** y **J46**) asociadas a contaminación atmosférica y meteorología en la provincia de **Chiclayo, Lambayeque, Perú**.

---

## Arquitectura del Sistema

| Componente | Tecnología | Rol |
| --- | --- | --- |
| `backend/` | Python 3.13 · FastAPI · SQLAlchemy · MariaDB 10.6 · LightGBM 4.6.0 · SHAP 0.54.1 · APScheduler | API REST `/api/v1/`, inferencia **LightGBM Poisson — Doble Escala**, explicabilidad local TreeSHAP, simulador *what-if* y ETL automatizado (Open-Meteo + MINSA VertiPaq). |
| `frontend/` | React · Vite · TypeScript · Tailwind CSS · Recharts · TanStack Query | Panel web gerencial/epidemiológico para GERESA Lambayeque y hospitales de Chiclayo (5 vistas operativas, servido vía Nginx con proxy `/api/`). |
| `mobile/` | Flutter · Dart · Dio · `fl_chart` · `flutter_local_notifications` | Aplicación móvil Android nativa de alertas en campo conectada por HTTPS al servidor de producción en Kiri. |
| `docker-compose.yml` | Docker Compose (`db`, `backend`, `frontend`) | Orquestación liviana para ejecución en la VM **Kiri**. |

### Modelos y Contratos de Producción
- **Escala Diaria:** `backend/models/modelo_lightgbm_poisson_diario.pkl` (`109` variables, `corte_calibrado_f1_lightgbm = 9.8008`, `umbral_alerta_p75 = 11.0`).
- **Escala Semanal (W-SUN):** `backend/models/modelo_lightgbm_poisson_semanal.pkl` (`48` variables, `corte_calibrado_f1_lightgbm = 72.2816`, `umbral_alerta_p75 = 73.0`).
- **Fuente de verdad:** `backend/data/metadata_modelos_app.json`.
- **Humedad específica:** todas las variables `Humedad_mean`, `Humedad_max` y `Humedad_min` se convierten psicrométricamente a **`g/kg`** antes de persistirse o inferirse.
- **Regla anti-salto temporal (2020):** el año pandémico 2020 se conserva en base de datos para auditoría visual, pero se excluye estrictamente de rezagos y ventanas móviles (bloques `<= 2019` y `>= 2021` separados).

---

## Despliegue Backend + Web (Docker / Kiri)

1. Copiar variables de entorno y ajustar credenciales:
   ```bash
   cp .env.example .env
   ```
2. Levantar los servicios (`db`, `backend` y `frontend`):
   ```bash
   docker compose up -d --build
   ```
3. Verificar estado operativo:
   - API REST: `https://asma-chiclayo-backend-5knzpm.runkiri.cloud/api/v1/health` (o `http://localhost:8000/api/v1/health` en entorno local).
   - Panel Web: `http://localhost:5173/`.

### Pruebas automatizadas del backend
```bash
docker compose exec backend pytest -v
```

---

## Aplicación Móvil Android (`mobile/`)

La aplicación móvil apunta por defecto mediante **HTTPS** al backend de producción (`https://asma-chiclayo-backend-5knzpm.runkiri.cloud`) sin requerir configuración manual de IP ni puertos en la interfaz.

Para entornos distintos, la URL puede sobreescribirse únicamente en tiempo de compilación:
```bash
flutter build apk --release --dart-define=API_BASE_URL=https://tu-dominio.example
```

### Análisis, pruebas y compilación en Windows
```powershell
cd mobile
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```
El instalador generado se ubica en `mobile/build/app/outputs/flutter-apk/app-release.apk`.

### Funcionalidades operativas
1. **Inicio / Alertas:** semáforo oficial de 4 niveles (Hoy, Mañana y Semana W-SUN), barras frente a `Corte F1` y `Umbral P75`, insignia de `modo_inercia` (`REAL`, `MIXTO`, `RECURSIVO`) y condiciones ambientales de Chiclayo (`PM2.5` vs. límite OMS `15 µg/m³`, `SO₂`, temperatura, `DTR` y humedad específica en `g/kg`).
2. **Pronóstico:** gráfico interactivo `fl_chart` para los próximos 7 días y últimas 12 semanas epidemiológicas (`W-SUN`).
3. **Factores (TreeSHAP):** descomposición local divergente (top 8 impulsores en espacio `log-margin`) y resumen por los 4 bloques de la tesis.
4. **Registro y Estado del Servicio:** ingreso rápido de casos `MANUAL_GERESA` (con protección ante conflictos `HTTP 409`), estado de sincronización MINSA/Open-Meteo, verificación operativa del servicio y notificaciones locales de alerta.

---

## Licencia y Uso Académico
Proyecto desarrollado en el marco de tesis de investigación aplicada en vigilancia epidemiológica de emergencias por crisis de asma (CIE-10: J45–J46) en Chiclayo, Lambayeque, Perú.
