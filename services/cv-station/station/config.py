from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Station settings from env / .env. Thresholds come from the backend (/config)."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    imarah_backend_url: str = "http://localhost:8000/api/v1/integrations/cv"
    imarah_cv_api_key: str = ""
    station_project_id: str | None = None  # default: first project of the device
    camera_id: str = "station-01"

    engine: Literal["insightface", "sface", "fake"] = "insightface"
    insightface_home: Path = ROOT / "models" / "insightface"
    det_size: int = 320
    sface_detector: Path = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
    sface_recognizer: Path = ROOT / "models" / "face_recognition_sface_2021dec.onnx"

    # Hadi's safety-gear + materials models (ml/site-monitoring); "fake" = no torch (tests)
    site_engine: Literal["real", "fake"] = "real"

    data_dir: Path = ROOT / "data"
    allowed_origins: str = "http://localhost:3000"
    sync_interval_seconds: int = 300
    heartbeat_interval_seconds: int = 60
    request_timeout_seconds: float = 10.0
    run_background: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
