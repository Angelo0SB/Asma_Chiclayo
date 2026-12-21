from typing import Any, Literal

import numpy as np
import pandas as pd
import shap

from app.ml.model_registry import ModelRegistry, model_registry

THESIS_BLOCKS: tuple[str, ...] = (
    "Inercia epidemiológica",
    "Contaminantes atmosféricos",
    "Meteorología",
    "Calendario",
)

CALENDAR_FEATURES: frozenset[str] = frozenset(
    {
        "dia_semana",
        "mes",
        "dia_anio",
        "es_lunes",
        "es_finde",
        "dia_sem_sin",
        "dia_sem_cos",
        "mes_sin",
        "mes_cos",
        "sem_anio",
        "sem_sin",
        "sem_cos",
    }
)

STATIC_LABELS: dict[str, str] = {
    "PM2.5_mean": "PM2.5 promedio (µg/m³)",
    "PM2.5_max": "PM2.5 máximo (µg/m³)",
    "PM2.5_min": "PM2.5 mínimo (µg/m³)",
    "SO2_mean": "SO2 promedio (µg/m³)",
    "SO2_max": "SO2 máximo (µg/m³)",
    "SO2_min": "SO2 mínimo (µg/m³)",
    "Temp_mean": "Temperatura promedio (°C)",
    "Temp_max": "Temperatura máxima (°C)",
    "Temp_min": "Temperatura mínima (°C)",
    "DTR": "Amplitud térmica diaria DTR (°C)",
    "Humedad_mean": "Humedad específica promedio (g/kg)",
    "Humedad_max": "Humedad específica máxima (g/kg)",
    "Humedad_min": "Humedad específica mínima (g/kg)",
    "Asma_ewm7": "Media exponencial de atenciones por asma (7 días)",
    "Asma_ewm14": "Media exponencial de atenciones por asma (14 días)",
    "Asma_ewm4": "Media exponencial de atenciones por asma (4 semanas)",
    "Asma_std7": "Desviación estándar de atenciones por asma (7 días)",
    "Asma_same_dow_4w": "Promedio de atenciones mismo día (últimas 4 semanas)",
    "dia_semana": "Día de la semana (0=Lunes a 6=Domingo)",
    "mes": "Mes del año",
    "dia_anio": "Día del año",
    "es_lunes": "Indicador de lunes (inicio semanal)",
    "es_finde": "Indicador de fin de semana",
    "dia_sem_sin": "Estacionalidad semanal (seno)",
    "dia_sem_cos": "Estacionalidad semanal (coseno)",
    "mes_sin": "Estacionalidad mensual (seno)",
    "mes_cos": "Estacionalidad mensual (coseno)",
    "sem_anio": "Semana epidemiológica ISO del año",
    "sem_sin": "Estacionalidad anual por semana (seno)",
    "sem_cos": "Estacionalidad anual por semana (coseno)",
}

BASE_PREFIX_LABELS: dict[str, str] = {
    "PM2.5_mean": "PM2.5 promedio",
    "PM2.5_max": "PM2.5 máximo",
    "SO2_mean": "SO2 promedio",
    "SO2_max": "SO2 máximo",
    "Temp_mean": "Temperatura promedio",
    "Temp_min": "Temperatura mínima",
    "DTR": "Amplitud térmica DTR",
    "Humedad_mean": "Humedad específica promedio",
    "Asma": "Atenciones por asma",
}


def clasificar_bloque_variable(nombre: str) -> str:
    """Asigna cada variable a uno de los 4 bloques oficiales de la tesis."""
    if nombre.startswith("Asma_"):
        return "Inercia epidemiológica"
    if nombre.startswith("PM2.5_") or nombre.startswith("SO2_"):
        return "Contaminantes atmosféricos"
    if (
        nombre.startswith("Temp_")
        or nombre.startswith("DTR")
        or nombre.startswith("Humedad_")
    ):
        return "Meteorología"
    if nombre in CALENDAR_FEATURES:
        return "Calendario"
    raise ValueError(
        f"No se pudo asignar la variable '{nombre}' a ninguno de los 4 bloques oficiales."
    )


def generar_etiqueta_variable(
    nombre: str,
    escala: Literal["DIARIA", "SEMANAL"] = "DIARIA",
) -> str:
    """Traduce el nombre técnico de la variable a una etiqueta clínica en español de Perú."""
    if nombre in STATIC_LABELS:
        if escala == "SEMANAL" and nombre in {
            "PM2.5_mean",
            "PM2.5_max",
            "SO2_mean",
            "SO2_max",
            "Temp_mean",
            "Temp_min",
            "DTR",
            "Humedad_mean",
        }:
            return f"{STATIC_LABELS[nombre]} (semana actual)"
        return STATIC_LABELS[nombre]

    unidad = "semanas" if escala == "SEMANAL" else "días"
    unidad_sing = "semana" if escala == "SEMANAL" else "día"

    for prefix, desc in BASE_PREFIX_LABELS.items():
        lag_token = f"{prefix}_lag"
        roll_token = f"{prefix}_roll"
        if nombre.startswith(lag_token):
            k = int(nombre[len(lag_token) :])
            u = unidad_sing if k == 1 else unidad
            return f"{desc} (rezago {k} {u})"
        if nombre.startswith(roll_token):
            w = int(nombre[len(roll_token) :])
            return f"{desc} (promedio móvil {w} {unidad})"

    return nombre


class TreeShapExplainer:
    """
    Motor de explicabilidad local basado en TreeSHAP sobre los modelos
    LightGBM Poisson en espacio log-margin ln(ŷ).
    """

    def __init__(self) -> None:
        self._explainer_diario: shap.TreeExplainer | None = None
        self._explainer_semanal: shap.TreeExplainer | None = None
        self._model_diario_id: int | None = None
        self._model_semanal_id: int | None = None

    def _get_explainer(
        self,
        escala: Literal["DIARIA", "SEMANAL"],
        registry: ModelRegistry,
    ) -> shap.TreeExplainer:
        if not registry.is_loaded:
            raise RuntimeError("El registro de modelos LightGBM Poisson no está cargado.")

        if escala == "DIARIA":
            assert registry.modelo_diario is not None
            model_id = id(registry.modelo_diario)
            if self._explainer_diario is None or self._model_diario_id != model_id:
                self._explainer_diario = shap.TreeExplainer(registry.modelo_diario)
                self._model_diario_id = model_id
            return self._explainer_diario

        assert registry.modelo_semanal is not None
        model_id = id(registry.modelo_semanal)
        if self._explainer_semanal is None or self._model_semanal_id != model_id:
            self._explainer_semanal = shap.TreeExplainer(registry.modelo_semanal)
            self._model_semanal_id = model_id
        return self._explainer_semanal

    def explicar(
        self,
        X_row: pd.DataFrame,
        escala: Literal["DIARIA", "SEMANAL"],
        prediccion: float,
        top_n: int = 15,
        registry: ModelRegistry | None = None,
    ) -> dict[str, Any]:
        """
        Calcula la atribución TreeSHAP local en espacio log-margin ln(ŷ), el efecto
        multiplicativo exp(φ_j) y la agregación por los 4 bloques de la tesis.
        """
        reg = registry or model_registry
        contrato = reg.contrato_diario if escala == "DIARIA" else reg.contrato_semanal
        if contrato is None:
            raise RuntimeError(f"Contrato no disponible para la escala {escala}.")

        if len(X_row) != 1:
            raise ValueError(
                f"La explicación TreeSHAP requiere exactamente 1 fila; se recibieron {len(X_row)}."
            )

        X_ordered = X_row.loc[:, list(contrato.features)]
        explainer = self._get_explainer(escala=escala, registry=reg)
        sv = explainer(X_ordered)

        base_value = float(np.ravel(sv.base_values)[0])
        shap_values = np.asarray(sv.values[0], dtype=float)
        row_values = X_ordered.iloc[0].to_numpy(dtype=float)

        factores: list[dict[str, Any]] = []
        block_agg: dict[str, dict[str, float | int]] = {
            b: {"neto": 0.0, "abs": 0.0, "n": 0} for b in THESIS_BLOCKS
        }

        for nombre, val_var, phi in zip(
            contrato.features, row_values, shap_values, strict=True
        ):
            phi_f = float(phi)
            bloque = clasificar_bloque_variable(nombre)
            block_agg[bloque]["neto"] = float(block_agg[bloque]["neto"]) + phi_f
            block_agg[bloque]["abs"] = float(block_agg[bloque]["abs"]) + abs(phi_f)
            block_agg[bloque]["n"] = int(block_agg[bloque]["n"]) + 1

            mult = float(np.exp(phi_f))
            impacto_pct = float((mult - 1.0) * 100.0)
            if phi_f > 1e-12:
                direccion = "incrementa_riesgo"
            elif phi_f < -1e-12:
                direccion = "reduce_riesgo"
            else:
                direccion = "neutro"

            factores.append(
                {
                    "variable": nombre,
                    "etiqueta": generar_etiqueta_variable(nombre, escala=escala),
                    "bloque": bloque,
                    "valor_variable": round(float(val_var), 4),
                    "valor_shap": round(phi_f, 6),
                    "impacto_multiplicativo": round(mult, 6),
                    "impacto_porcentual": round(impacto_pct, 2),
                    "direccion": direccion,
                }
            )

        factores.sort(key=lambda item: abs(item["valor_shap"]), reverse=True)
        top_factores = factores[: max(1, min(top_n, len(factores)))]

        total_abs = sum(float(v["abs"]) for v in block_agg.values())
        resumen_bloques: list[dict[str, Any]] = []
        for bloque in THESIS_BLOCKS:
            neto = float(block_agg[bloque]["neto"])
            abs_sum = float(block_agg[bloque]["abs"])
            participacion = (100.0 * abs_sum / total_abs) if total_abs > 0.0 else 0.0
            resumen_bloques.append(
                {
                    "bloque": bloque,
                    "shap_log_neto": round(neto, 6),
                    "shap_log_abs": round(abs_sum, 6),
                    "participacion_importancia_pct": round(participacion, 2),
                    "impacto_multiplicativo_neto": round(float(np.exp(neto)), 6),
                    "impacto_porcentual_neto": round(
                        float((np.exp(neto) - 1.0) * 100.0), 2
                    ),
                    "n_variables": int(block_agg[bloque]["n"]),
                }
            )

        aditividad_casos = float(np.exp(base_value + float(np.sum(shap_values))))
        return {
            "espacio_shap": "log_margin_ln_y",
            "base_value": round(base_value, 6),
            "base_value_casos": round(float(np.exp(base_value)), 4),
            "prediccion": round(float(prediccion), 4),
            "verificacion_aditividad_casos": round(aditividad_casos, 4),
            "top_factores": top_factores,
            "resumen_bloques": resumen_bloques,
        }


shap_explainer = TreeShapExplainer()
