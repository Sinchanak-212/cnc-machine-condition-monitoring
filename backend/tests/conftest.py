from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        machine_id="CNC-MILL-TEST",
        db_path=tmp_path / "test_cnc.db",
        datasets_dir=tmp_path / "datasets",
        artifacts_dir=tmp_path / "artifacts",
        bosch_data_dir=tmp_path / "bosch_data",
        bosch_checkpoint_path=tmp_path / "artifacts" / "vibration_cnn1d.pt",
        enable_simulator=False,
        stale_after_seconds=15,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture()
def client(test_settings: Settings):
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client

