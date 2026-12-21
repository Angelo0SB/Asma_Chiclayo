import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

from app.core.config import Settings, get_settings
from app.db.models import NivelRiesgo

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScaleContract:
    """Contrato inmutable de producción para una escala temporal LightGBM Poisson."""

    escala: Literal["DIARIA", "SEMANAL"]
    archivo_modelo: str
    n_features: int
    features: tuple[str, ...]
    umbral_alerta_p75: float
    corte_calibrado_f1: float
    hiperparametros_lightgbm: dict[str, Any]


class ModelRegistry:
    """
    Registro único en memoria de los dos artefactos congelados de producción:
    - modelo_lightgbm_poisson_diario.pkl (109 variables)
    - modelo_lightgbm_poisson_semanal.pkl (48 variables)
    """

    def __init__(self) -> None:
        self.proyecto: str = ""
        self.arquitectura: str = ""
        self.contrato_diario: ScaleContract | None = None
        self.contrato_semanal: ScaleContract | None = None
        self.modelo_diario: LGBMRegressor | None = None
        self.modelo_semanal: LGBMRegressor | None = None
        self._is_loaded: bool = False

    @property
    def is_loaded(self) -> bool:
        return (
            self._is_loaded
            and self.modelo_diario is not None
            and self.modelo_semanal is not None
            and self.contrato_diario is not None
            and self.contrato_semanal is not None
        )

    def load(
        self,
        settings: Settings | None = None,
        metadata_path: Path | None = None,
        diario_path: Path | None = None,
        semanal_path: Path | None = None,
    ) -> None:
        """Carga los dos modelos LightGBM Poisson y valida el contrato exacto de columnas."""
        cfg = settings or get_settings()
        meta_file = metadata_path or cfg.metadata_path
        diario_file = diario_path or cfg.model_diario_path
        semanal_file = semanal_path or cfg.model_semanal_path

        for path_item, label in (
            (meta_file, "metadata_modelos_app.json"),
            (diario_file, "modelo_lightgbm_poisson_diario.pkl"),
            (semanal_file, "modelo_lightgbm_poisson_semanal.pkl"),
        ):
            if not path_item.exists():
                raise FileNotFoundError(
                    f"Artefacto obligatorio no encontrado ({label}): {path_item}"
                )

        with open(meta_file, encoding="utf-8") as fh:
            raw_meta = json.load(fh)

        self.proyecto = str(raw_meta["proyecto"])
        self.arquitectura = str(raw_meta["modelo_propuesto"])

        meta_d = raw_meta["escala_diaria"]
        meta_w = raw_meta["escala_semanal"]

        contrato_d = ScaleContract(
            escala="DIARIA",
            archivo_modelo=diario_file.name,
            n_features=int(meta_d["n_features"]),
            features=tuple(meta_d["features"]),
            umbral_alerta_p75=float(meta_d["umbral_alerta_p75"]),
            corte_calibrado_f1=float(meta_d["corte_calibrado_f1_lightgbm"]),
            hiperparametros_lightgbm=dict(meta_d["hiperparametros_lightgbm"]),
        )
        contrato_w = ScaleContract(
            escala="SEMANAL",
            archivo_modelo=semanal_file.name,
            n_features=int(meta_w["n_features"]),
            features=tuple(meta_w["features"]),
            umbral_alerta_p75=float(meta_w["umbral_alerta_p75"]),
            corte_calibrado_f1=float(meta_w["corte_calibrado_f1_lightgbm"]),
            hiperparametros_lightgbm=dict(meta_w["hiperparametros_lightgbm"]),
        )

        modelo_d = joblib.load(diario_file)
        modelo_w = joblib.load(semanal_file)

        self._validar_modelo(modelo_d, contrato_d, expected_count=109)
        self._validar_modelo(modelo_w, contrato_w, expected_count=48)

        self.contrato_diario = contrato_d
        self.contrato_semanal = contrato_w
        self.modelo_diario = modelo_d
        self.modelo_semanal = modelo_w
        self._is_loaded = True

        logger.info(
            "Modelos LightGBM Poisson activos y validados: Diario (%d features) | Semanal (%d features).",
            contrato_d.n_features,
            contrato_w.n_features,
        )

    @staticmethod
    def _validar_modelo(
        model: Any,
        contract: ScaleContract,
        expected_count: int,
    ) -> None:
        if not isinstance(model, LGBMRegressor):
            raise TypeError(
                f"El modelo de escala {contract.escala} debe ser LGBMRegressor, se recibió: {type(model).__name__}"
            )

        objective = getattr(model, "objective", None) or model.get_params().get(
            "objective"
        )
        if objective != "poisson":
            raise ValueError(
                f"El modelo de escala {contract.escala} debe tener objective='poisson', se encontró: {objective}"
            )

        if (
            contract.n_features != expected_count
            or len(contract.features) != expected_count
        ):
            raise ValueError(
                f"Cantidad inválida de variables en contrato {contract.escala}: "
                f"esperadas={expected_count}, metadata={len(contract.features)}"
            )

        model_features = list(model.feature_name_)
        expected_features = list(contract.features)
        if model_features != expected_features:
            raise ValueError(
                f"Desajuste de contrato de columnas en escala {contract.escala}: "
                f"model.feature_name_ ({len(model_features)}) != metadata ({len(expected_features)})"
            )

    def predict_diario(self, X: pd.DataFrame) -> np.ndarray:
        """Ejecuta inferencia diaria reordenando según el contrato de 109 features y truncando en 0."""
        if not self.is_loaded or self.modelo_diario is None or self.contrato_diario is None:
            raise RuntimeError("El modelo LightGBM diario aún no ha sido cargado.")
        X_ordered = X.loc[:, list(self.contrato_diario.features)]
        preds = self.modelo_diario.predict(X_ordered)
        return np.clip(np.asarray(preds, dtype=float), 0.0, None)

    def predict_semanal(self, X: pd.DataFrame) -> np.ndarray:
        """Ejecuta inferencia semanal (W-SUN) reordenando según el contrato de 48 features y truncando en 0."""
        if not self.is_loaded or self.modelo_semanal is None or self.contrato_semanal is None:
            raise RuntimeError("El modelo LightGBM semanal aún no ha sido cargado.")
        X_ordered = X.loc[:, list(self.contrato_semanal.features)]
        preds = self.modelo_semanal.predict(X_ordered)
        return np.clip(np.asarray(preds, dtype=float), 0.0, None)

    def evaluar_alerta(
        self,
        prediccion: float,
        escala: Literal["DIARIA", "SEMANAL"],
    ) -> dict[str, Any]:
        """Clasifica el nivel de riesgo epidemiológico y la bandera operativa de alerta."""
        if not self.is_loaded:
            raise RuntimeError("Los contratos de modelos no están cargados.")
        contrato = (
            self.contrato_diario if escala == "DIARIA" else self.contrato_semanal
        )
        assert contrato is not None

        pred = float(max(0.0, prediccion))
        corte_f1 = contrato.corte_calibrado_f1
        umbral_p75 = contrato.umbral_alerta_p75

        if pred >= umbral_p75:
            nivel = NivelRiesgo.ALERTA_ALTA_P75
        elif pred >= corte_f1:
            nivel = NivelRiesgo.ALERTA_CALIBRADA
        elif pred >= corte_f1 * 0.80:
            nivel = NivelRiesgo.MODERADO
        else:
            nivel = NivelRiesgo.BAJO

        return {
            "alerta_activa": bool(pred >= corte_f1),
            "nivel_riesgo": nivel.value,
            "corte_calibrado_f1": corte_f1,
            "umbral_alerta_p75": umbral_p75,
        }


model_registry = ModelRegistry()
