from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> list[str]:
    if not value:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    machine_id: str = field(
        default_factory=lambda: os.getenv("CNC_MACHINE_ID", "CNC-MILL-01")
    )
    db_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("CNC_DB_PATH", str(BACKEND_DIR / "data" / "cnc_monitor.db"))
        )
    )
    datasets_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("CNC_DATASETS_DIR", str(BACKEND_DIR / "data" / "datasets"))
        )
    )
    artifacts_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("CNC_ARTIFACTS_DIR", str(BACKEND_DIR / "artifacts"))
        )
    )
    hydraulic_data_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "UCI_HYDRAULIC_DATA_DIR",
                str(BACKEND_DIR / "data" / "hydraulic"),
            )
        )
    )
    hydraulic_processed_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "UCI_HYDRAULIC_PROCESSED_DIR",
                str(BACKEND_DIR / "data" / "hydraulic" / "processed"),
            )
        )
    )
    hydraulic_artifacts_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "UCI_HYDRAULIC_ARTIFACTS_DIR",
                str(BACKEND_DIR / "artifacts" / "hydraulic"),
            )
        )
    )
    bosch_data_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("BOSCH_DATA_DIR", str(BACKEND_DIR / "data" / "bosch"))
        )
    )
    bosch_checkpoint_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("BOSCH_CHECKPOINT_PATH", str(BACKEND_DIR / "artifacts" / "bosch" / "vibration_cnn1d.pt"))
        )
    )
    enable_simulator: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("CNC_ENABLE_SIMULATOR"), False)
    )
    stale_after_seconds: int = field(
        default_factory=lambda: int(os.getenv("CNC_STALE_AFTER_SECONDS", "15"))
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_origins(os.getenv("CNC_CORS_ORIGINS"))
    )
    api_prefix: str = "/api/v1"


def get_settings() -> Settings:
    return Settings()
