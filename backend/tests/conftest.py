import json
import os
from pathlib import Path

os.environ.setdefault("ENABLE_SCHEDULER", "false")

import pandas as pd
import pytest

from app.core.config import get_settings
from app.db.seed import load_seed_dataframe
from app.ml.model_registry import ModelRegistry


@pytest.fixture(scope="session")
def settings():
    return get_settings()


@pytest.fixture(scope="session")
def raw_metadata(settings) -> dict:
    with open(settings.metadata_path, encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="session")
def seed_df(settings) -> pd.DataFrame:
    return load_seed_dataframe(excel_path=settings.excel_seed_path)


@pytest.fixture(scope="session")
def loaded_registry(settings) -> ModelRegistry:
    registry = ModelRegistry()
    registry.load(settings=settings)
    return registry


@pytest.fixture(scope="session")
def app_source_root(settings) -> Path:
    return Path(__file__).resolve().parents[1] / "app"
