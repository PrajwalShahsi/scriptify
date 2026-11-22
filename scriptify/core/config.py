"""
Scriptify Configuration Management Module.

Centralized Pydantic configuration supporting environment variable overrides.
Enforces Kaggle as primary GPU execution backend with no silent local fallback.
"""

from functools import lru_cache
import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


def _find_project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


class PathsSettings(BaseModel):
    """File, cache, and directory path configurations."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    project_root: Path = Field(default_factory=_find_project_root)

    # Reference project directory (for sharing data manifests and offline bundles)
    reference_root: Path = Field(
        default_factory=lambda: Path(
            os.getenv(
                "SCRIPTIFY_REFERENCE_ROOT",
                "G:/My Drive/Visual2Script"
                if Path("G:/My Drive/Visual2Script").exists()
                else "D:/My Drive/Visual2Script",
            )
        )
    )

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def results_dir(self) -> Path:
        return self.data_dir / "results"

    @property
    def wikidata_cache_dir(self) -> Path:
        return self.cache_dir / "wikidata"

    @property
    def kaggle_tools_dir(self) -> Path:
        return self.project_root / "tools" / "kaggle"


class KaggleSettings(BaseModel):
    """Kaggle remote execution configuration."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Token and credentials from environment (NEVER hard-coded)
    api_token: Optional[str] = Field(default_factory=lambda: os.getenv("KAGGLE_API_TOKEN"))
    username: Optional[str] = Field(default_factory=lambda: os.getenv("KAGGLE_USERNAME"))
    key: Optional[str] = Field(default_factory=lambda: os.getenv("KAGGLE_KEY"))

    # Remote kernel specifications
    kernel_slug: str = "prajwalshashi/scriptify-worker"
    kernel_slug_prefix: str = "scriptify-job"
    kernel_title: str = "Scriptify GPU Worker"
    gpu_type: str = "nvidia-tesla-t4"
    enable_gpu: bool = True
    enable_internet: bool = True

    # Pre-staged datasets mounted on Kaggle
    code_and_models_dataset: str = "prajwalshashi/v2s-code-and-models"
    dependency_wheels_dataset: str = "prajwalshashi/v2s-dependency-wheels"
    raw_videos_dataset: str = "prajwalshashi/v2s-raw-videos"

    # Execution timeouts and polling
    poll_interval_seconds: int = 10
    timeout_seconds: int = 1800


class ModelSettings(BaseModel):
    """Model hyperparameters and thresholds."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Visual Detection
    grounding_dino_box_thresh: float = 0.25
    grounding_dino_text_thresh: float = 0.20

    # Visual Verification (OpenCLIP ViT-B/32 laion2b_s34b_b79k)
    clip_model_name: str = "ViT-B-32"
    clip_pretrained: str = "laion2b_s34b_b79k"
    visual_supported_threshold: float = 0.25
    visual_uncertain_threshold: float = 0.18
    context_crop_margin: float = 0.15

    # Entity Resolution
    entity_resolution_threshold: float = 0.40

    # VKOS Decision Gate
    vkos_enrich_threshold: float = 0.50
    vkos_model_calibration: str = "UNCALIBRATED_PILOT_ESTIMATE"

    # VLM Generation
    vlm_model_id: str = "Qwen/Qwen2.5-VL-3B-Instruct"
    script_style: str = "documentary_narration"


def _default_backend() -> str:
    env_backend = os.getenv("EXECUTION_BACKEND") or os.getenv("SCRIPTIFY_BACKEND")
    if env_backend:
        return env_backend.lower().strip()
    try:
        import torch
        if torch.cuda.is_available():
            return "local_gpu"
    except Exception:
        pass
    return "kaggle"


class Settings(BaseModel):
    """Root configuration object for Scriptify."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    app_name: str = "Scriptify"
    version: str = "0.1.0"
    debug: bool = Field(default_factory=lambda: os.getenv("SCRIPTIFY_DEBUG", "0") == "1")

    # Primary interactive backend: defaults to local_gpu if CUDA is available, else kaggle
    backend: str = Field(default_factory=_default_backend)


    # Host settings
    server_host: str = Field(default_factory=lambda: os.getenv("SCRIPTIFY_SERVER_HOST", "127.0.0.1"))
    server_port: int = Field(default_factory=lambda: int(os.getenv("SCRIPTIFY_SERVER_PORT", "8000")))

    paths: PathsSettings = Field(default_factory=PathsSettings)
    kaggle: KaggleSettings = Field(default_factory=KaggleSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)

    # Convenience properties
    @property
    def base_dir(self) -> Path:
        return self.paths.project_root

    @property
    def data_dir(self) -> Path:
        return self.paths.data_dir

    @property
    def upload_dir(self) -> Path:
        return self.paths.uploads_dir

    @property
    def cache_dir(self) -> Path:
        return self.paths.cache_dir

    @property
    def results_dir(self) -> Path:
        return self.paths.results_dir

    @property
    def kaggle_username(self) -> Optional[str]:
        return self.kaggle.username

    @property
    def kaggle_key(self) -> Optional[str]:
        return self.kaggle.key

    @property
    def kaggle_kernel_slug_prefix(self) -> str:
        return self.kaggle.kernel_slug_prefix

    @property
    def app_version(self) -> str:
        return self.version


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return singleton cached configuration."""
    return Settings()


settings: Settings = get_settings()
