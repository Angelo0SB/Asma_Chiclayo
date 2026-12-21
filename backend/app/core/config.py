from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Configuración centralizada del backend para Kiri y desarrollo local."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = (
        "Sistema Predictivo de Emergencias por Asma en Chiclayo (CIE-10: J45-J46)"
    )
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "production"
    API_V1_PREFIX: str = "/api/v1"
    TZ: str = "America/Lima"

    # Conexión a MariaDB 10.6
    DATABASE_URL: str | None = None
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_NAME: str = "asma_chiclayo"
    DB_USER: str = "asma_app"
    DB_PASSWORD: str = "asma_chiclayo_2026_pwd"

    # Semilla automática idempotente al iniciar el contenedor
    AUTO_SEED_ON_STARTUP: bool = True

    # ETL MINSA y Programador Automático (APScheduler)
    MINSA_ZIP_URL: str = (
        "https://files.minsa.gob.pe/public.php/dav/files/eybndFEixWSqszX/?accept=zip"
    )
    MINSA_HTTP_TIMEOUT_SECONDS: float = 600.0
    ENABLE_SCHEDULER: bool = True
    SCHEDULER_WEATHER_CRON_HOUR: int = 6
    SCHEDULER_WEATHER_CRON_MINUTE: int = 0
    SCHEDULER_MINSA_CRON_HOUR: int = 3
    SCHEDULER_MINSA_CRON_MINUTE: int = 15

    # CORS para panel web GERESA y clientes autorizados (incluye LAN / emulador para Fase móvil)
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    )
    CORS_ORIGIN_REGEX: str = (
        r"^https?://(localhost|127\.0\.0\.1|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}|"
        r"192\.168\.\d{1,3}\.\d{1,3})(:\d+)?$|"
        r"^https://[a-zA-Z0-9-]+\.runkiri\.cloud$"
    )

    # Directorios y nombres de artefactos congelados de producción
    MODELS_DIR: str = "models"
    DATA_DIR: str = "data"
    EXCEL_SEED_FILENAME: str = "BD 2017-2026.xlsx"
    EXCEL_SEED_SHEET: str = "Base de datos"
    METADATA_FILENAME: str = "metadata_modelos_app.json"
    MODEL_DIARIO_FILENAME: str = "modelo_lightgbm_poisson_diario.pkl"
    MODEL_SEMANAL_FILENAME: str = "modelo_lightgbm_poisson_semanal.pkl"

    @property
    def sqlalchemy_database_uri(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        user = quote_plus(self.DB_USER)
        password = quote_plus(self.DB_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )

    @property
    def data_dir_path(self) -> Path:
        path = Path(self.DATA_DIR)
        return path if path.is_absolute() else BACKEND_DIR / path

    @property
    def models_dir_path(self) -> Path:
        path = Path(self.MODELS_DIR)
        return path if path.is_absolute() else BACKEND_DIR / path

    @property
    def excel_seed_path(self) -> Path:
        return self.data_dir_path / self.EXCEL_SEED_FILENAME

    @property
    def metadata_path(self) -> Path:
        return self.data_dir_path / self.METADATA_FILENAME

    @property
    def model_diario_path(self) -> Path:
        return self.models_dir_path / self.MODEL_DIARIO_FILENAME

    @property
    def model_semanal_path(self) -> Path:
        return self.models_dir_path / self.MODEL_SEMANAL_FILENAME


@lru_cache
def get_settings() -> Settings:
    return Settings()
