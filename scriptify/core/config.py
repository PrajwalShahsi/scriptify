"""
Scriptify Configuration Management Module.

Centralized Pydantic configuration supporting environment variable overrides.
Enforces Kaggle as primary GPU execution backend with no silent local fallback.
"""

from functools import lru_cache
import os
from pathlib import Path
import sys
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


VALID_EXECUTION_MODES = ("auto", "qwen", "fallback", "gemini")


def _find_project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _load_project_dotenv() -> None:
    """Automatically load project-root .env into os.environ without overriding set env vars."""
    env_file = _find_project_root() / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=env_file, override=False)
        return
    except ImportError:
        pass
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_project_dotenv()


def _default_reference_root() -> Path:
    env_ref = os.getenv("SCRIPTIFY_REFERENCE_ROOT")
    if env_ref:
        return Path(env_ref)
    if Path("G:/My Drive/Visual2Script").exists():
        return Path("G:/My Drive/Visual2Script")
    return Path("D:/My Drive/Visual2Script")


def resolve_execution_mode(default: str = "auto") -> str:
    """Resolve VLM script generation mode from EXECUTION_MODE env var."""
    raw = os.getenv("EXECUTION_MODE", default).strip().lower()
    if raw in VALID_EXECUTION_MODES:
        return raw
    return "auto"


def resolve_public_mode() -> bool:
    """Return True when SCRIPTIFY_PUBLIC_MODE enables public internet lockdown."""
    raw = os.getenv("SCRIPTIFY_PUBLIC_MODE", "false").strip().lower()
    return raw in ("1", "true", "yes", "on")


def resolve_allowed_origins() -> List[str]:
    """
    Resolve explicit CORS allowed origins from SCRIPTIFY_ALLOWED_ORIGINS.
    Defaults to local development origins; never combines '*' with credentials.
    """
    raw = os.getenv("SCRIPTIFY_ALLOWED_ORIGINS", "").strip()
    if raw:
        origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip() and o.strip() != "*"]
        if origins:
            return origins
    return ["http://127.0.0.1:8000", "http://localhost:8000"]


def resolve_access_token() -> Optional[str]:
    """Resolve optional shared access token from SCRIPTIFY_ACCESS_TOKEN (None when unset)."""
    raw = os.getenv("SCRIPTIFY_ACCESS_TOKEN", "").strip()
    return raw if raw else None


def resolve_max_queued_jobs() -> int:
    """Resolve maximum concurrent pending/running jobs from SCRIPTIFY_MAX_QUEUED_JOBS (default 5)."""
    raw = os.getenv("SCRIPTIFY_MAX_QUEUED_JOBS", "5").strip()
    try:
        val = int(raw)
        return max(1, val)
    except ValueError:
        return 5


def resolve_qwen_4bit() -> bool:
    """
    Determine whether Qwen2.5-VL-3B-Instruct should load in 4-bit NF4.

    - Explicit SCRIPTIFY_QWEN_4BIT (or QWEN_4BIT) overrides auto-detection.
    - Defaults to True on GPUs with <= 12 GB VRAM (e.g., local RTX 3060 12 GB).
    - Defaults to False (float16) on >= 15 GB Linux GPUs (e.g., Modal/Colab Tesla T4).
    """
    raw = os.getenv("SCRIPTIFY_QWEN_4BIT")
    if raw is None:
        raw = os.getenv("QWEN_4BIT")
    if raw is not None and raw.strip() != "":
        val = raw.strip().lower()
        if val in ("1", "true", "yes", "on"):
            return True
        if val in ("0", "false", "no", "off"):
            return False

    try:
        import torch
        if torch.cuda.is_available():
            vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            if sys.platform.startswith("linux") and vram_gb >= 14.5:
                return False
            if vram_gb <= 12.5:
                return True
            return not sys.platform.startswith("linux")
    except Exception:
        pass
    return True


def _find_hf_snapshot(hub_root: Path, repo_folder: str, required_file: str) -> Optional[Path]:
    """Locate a cached HuggingFace snapshot directory containing required_file."""
    repo_dir = hub_root / repo_folder
    if not repo_dir.exists():
        return None
    ref_main = repo_dir / "refs" / "main"
    if ref_main.exists():
        try:
            rev = ref_main.read_text(encoding="utf-8").strip()
            candidate = repo_dir / "snapshots" / rev
            if (candidate / required_file).exists():
                return candidate
        except Exception:
            pass
    snapshots_dir = repo_dir / "snapshots"
    if snapshots_dir.exists():
        for snap in sorted(snapshots_dir.iterdir(), reverse=True):
            if snap.is_dir() and (snap / required_file).exists():
                return snap
    return None


class PathsSettings(BaseModel):
    """File, cache, and directory path configurations."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    project_root: Path = Field(default_factory=_find_project_root)

    # Reference project directory (READ-ONLY; for sharing data manifests and offline weights)
    reference_root: Path = Field(default_factory=_default_reference_root)

    # Optional unified Linux/Modal weights root (e.g. /weights)
    weights_root: Optional[Path] = Field(
        default_factory=lambda: Path(os.getenv("SCRIPTIFY_WEIGHTS_ROOT"))
        if os.getenv("SCRIPTIFY_WEIGHTS_ROOT")
        else None
    )

    def _effective_reference_root(self) -> Path:
        env_ref = os.getenv("SCRIPTIFY_REFERENCE_ROOT")
        return Path(env_ref) if env_ref else self.reference_root

    def _effective_weights_root(self) -> Optional[Path]:
        env_w = os.getenv("SCRIPTIFY_WEIGHTS_ROOT")
        return Path(env_w) if env_w else self.weights_root

    @property
    def data_dir(self) -> Path:
        env_data = os.getenv("SCRIPTIFY_DATA_DIR")
        return Path(env_data) if env_data else (self.project_root / "data")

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

    @property
    def qwen_cache_dir(self) -> Path:
        env_qwen = os.getenv("SCRIPTIFY_QWEN_CACHE_DIR") or os.getenv("SCRIPTIFY_QWEN_CACHE")
        if env_qwen:
            return Path(env_qwen)
        w_root = self._effective_weights_root()
        if w_root is not None and (w_root / "qwen_cache").exists():
            return w_root / "qwen_cache"
        return self._effective_reference_root() / "models" / "qwen_cache"

    @property
    def master_manifest_path(self) -> Path:
        env_manifest = os.getenv("SCRIPTIFY_MASTER_MANIFEST")
        if env_manifest:
            return Path(env_manifest)
        return self._effective_reference_root() / "data" / "splits" / "master_manifest.json"

    def grounding_dino_weights_candidates(self) -> List[Path]:
        candidates: List[Path] = []
        env_w = os.getenv("SCRIPTIFY_GROUNDING_DINO_WEIGHTS")
        if env_w:
            candidates.append(Path(env_w))
        w_root = self._effective_weights_root()
        if w_root is not None:
            candidates.extend([
                w_root / "groundingdino_swint_ogc.pth",
                w_root / "GroundingDINO" / "weights" / "groundingdino_swint_ogc.pth",
            ])
        ref_root = self._effective_reference_root()
        candidates.extend([
            self.project_root / "GroundingDINO" / "weights" / "groundingdino_swint_ogc.pth",
            Path("GroundingDINO/weights/groundingdino_swint_ogc.pth"),
            ref_root / "GroundingDINO" / "weights" / "groundingdino_swint_ogc.pth",
            Path("/kaggle/input/v2s-code-and-models/GroundingDINO/weights/groundingdino_swint_ogc.pth"),
            Path("/kaggle/input/prajwalshashi/v2s-code-and-models/GroundingDINO/weights/groundingdino_swint_ogc.pth"),
        ])
        return candidates

    def grounding_dino_repo_candidates(self) -> List[Path]:
        candidates: List[Path] = []
        env_repo = os.getenv("SCRIPTIFY_GROUNDING_DINO_REPO")
        if env_repo:
            candidates.append(Path(env_repo))
        w_root = self._effective_weights_root()
        if w_root is not None:
            candidates.append(w_root / "GroundingDINO")
        ref_root = self._effective_reference_root()
        candidates.extend([
            self.project_root / "GroundingDINO",
            Path("GroundingDINO"),
            ref_root / "GroundingDINO",
            Path("/kaggle/input/v2s-code-and-models/GroundingDINO"),
            Path("/kaggle/input/prajwalshashi/v2s-code-and-models/GroundingDINO"),
        ])
        return candidates

    def grounding_dino_config_candidates(self) -> List[Path]:
        candidates: List[Path] = []
        env_cfg = os.getenv("SCRIPTIFY_GROUNDING_DINO_CONFIG")
        if env_cfg:
            candidates.append(Path(env_cfg))
        w_root = self._effective_weights_root()
        if w_root is not None:
            candidates.extend([
                w_root / "GroundingDINO_SwinT_OGC.py",
                w_root / "GroundingDINO" / "groundingdino" / "config" / "GroundingDINO_SwinT_OGC.py",
            ])
        ref_root = self._effective_reference_root()
        candidates.extend([
            self.project_root / "GroundingDINO" / "groundingdino" / "config" / "GroundingDINO_SwinT_OGC.py",
            Path("GroundingDINO/groundingdino/config/GroundingDINO_SwinT_OGC.py"),
            ref_root / "GroundingDINO" / "groundingdino" / "config" / "GroundingDINO_SwinT_OGC.py",
            Path("/kaggle/input/v2s-code-and-models/GroundingDINO/groundingdino/config/GroundingDINO_SwinT_OGC.py"),
            Path("/kaggle/input/prajwalshashi/v2s-code-and-models/GroundingDINO/groundingdino/config/GroundingDINO_SwinT_OGC.py"),
        ])
        return candidates

    def openclip_weights_candidates(self) -> List[Path]:
        candidates: List[Path] = []
        env_clip = os.getenv("SCRIPTIFY_OPENCLIP_WEIGHTS")
        if env_clip:
            candidates.append(Path(env_clip))

        repo_folder = "models--laion--CLIP-ViT-B-32-laion2B-s34B-b79K"
        w_root = self._effective_weights_root()
        if w_root is not None:
            candidates.append(w_root / "open_clip_model.safetensors")
            for sub in (w_root, w_root / "huggingface_hub", w_root / "hub"):
                snap = _find_hf_snapshot(sub, repo_folder, "open_clip_model.safetensors")
                if snap is not None:
                    candidates.append(snap / "open_clip_model.safetensors")

        hf_hub_roots: List[Path] = []
        if os.getenv("HF_HUB_CACHE"):
            hf_hub_roots.append(Path(os.getenv("HF_HUB_CACHE")))
        if os.getenv("HF_HOME"):
            hf_hub_roots.append(Path(os.getenv("HF_HOME")) / "hub")
        hf_hub_roots.append(Path.home() / ".cache" / "huggingface" / "hub")
        for hub_root in hf_hub_roots:
            snap = _find_hf_snapshot(hub_root, repo_folder, "open_clip_model.safetensors")
            if snap is not None:
                candidates.append(snap / "open_clip_model.safetensors")

        ref_root = self._effective_reference_root()
        ref_hub = ref_root / "migration" / "kaggle_package" / "huggingface_hub"
        snap = _find_hf_snapshot(ref_hub, repo_folder, "open_clip_model.safetensors")
        if snap is not None:
            candidates.append(snap / "open_clip_model.safetensors")
        candidates.extend([
            ref_hub / repo_folder / "snapshots" / "1a25a446712ba5ee05982a381eed697ef9b435cf" / "open_clip_model.safetensors",
            Path("/kaggle/input/v2s-code-and-models/huggingface_hub") / repo_folder / "snapshots" / "1a25a446712ba5ee05982a381eed697ef9b435cf" / "open_clip_model.safetensors",
        ])
        return candidates

    def vkos_model_candidates(self) -> List[Path]:
        candidates: List[Path] = []
        env_vkos = os.getenv("SCRIPTIFY_VKOS_MODEL_PATH")
        if env_vkos:
            candidates.append(Path(env_vkos))
        w_root = self._effective_weights_root()
        if w_root is not None:
            candidates.append(w_root / "vkos_baseline_pipeline.joblib")
        ref_root = self._effective_reference_root()
        candidates.extend([
            self.data_dir / "models" / "vkos_baseline_pipeline.joblib",
            Path("data/models/vkos_baseline_pipeline.joblib"),
            ref_root / "data" / "processed" / "vkos" / "training_pilot" / "step13c" / "vkos_baseline_pipeline.joblib",
            Path("/kaggle/input/v2s-code-and-models/vkos_baseline_pipeline.joblib"),
            Path("/kaggle/input/prajwalshashi/v2s-code-and-models/vkos_baseline_pipeline.joblib"),
        ])
        return candidates

    def resolve_qwen_snapshot_path(self) -> Optional[Path]:
        """Resolve local offline snapshot path for Qwen/Qwen2.5-VL-3B-Instruct."""
        repo_folder = "models--Qwen--Qwen2.5-VL-3B-Instruct"
        cache_dir = self.qwen_cache_dir
        if (cache_dir / "config.json").exists():
            return cache_dir
        snap = _find_hf_snapshot(cache_dir, repo_folder, "config.json")
        if snap is not None:
            return snap
        snap = _find_hf_snapshot(cache_dir / "hub", repo_folder, "config.json")
        if snap is not None:
            return snap

        # Check weights_root or standard HF hub caches as fallback
        extra_roots: List[Path] = []
        w_root = self._effective_weights_root()
        if w_root is not None:
            if (w_root / "Qwen2.5-VL-3B-Instruct" / "config.json").exists():
                return w_root / "Qwen2.5-VL-3B-Instruct"
            extra_roots.extend([w_root, w_root / "qwen_cache", w_root / "huggingface_hub", w_root / "hub"])
        if os.getenv("HF_HUB_CACHE"):
            extra_roots.append(Path(os.getenv("HF_HUB_CACHE")))
        if os.getenv("HF_HOME"):
            extra_roots.append(Path(os.getenv("HF_HOME")) / "hub")
        extra_roots.append(Path.home() / ".cache" / "huggingface" / "hub")
        for root in extra_roots:
            snap = _find_hf_snapshot(root, repo_folder, "config.json")
            if snap is not None:
                return snap
        return None

    @property
    def grounding_dino_weights(self) -> Path:
        candidates = self.grounding_dino_weights_candidates()
        return next((p for p in candidates if p.exists()), candidates[0])

    @property
    def vkos_model_path(self) -> Path:
        candidates = self.vkos_model_candidates()
        return next((p for p in candidates if p.exists()), candidates[0])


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
    execution_mode: str = Field(default_factory=lambda: resolve_execution_mode("auto"))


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
    def qwen_cache_dir(self) -> Path:
        return self.paths.qwen_cache_dir

    def resolve_qwen_snapshot_path(self) -> Optional[Path]:
        """Resolve local offline snapshot path for Qwen/Qwen2.5-VL-3B-Instruct."""
        return self.paths.resolve_qwen_snapshot_path()

    @property
    def grounding_dino_weights(self) -> Path:
        return self.paths.grounding_dino_weights

    @property
    def vkos_model_path(self) -> Path:
        return self.paths.vkos_model_path

    @property
    def execution_mode(self) -> str:
        return resolve_execution_mode(self.models.execution_mode)

    @property
    def qwen_4bit(self) -> bool:
        return resolve_qwen_4bit()

    @property
    def public_mode(self) -> bool:
        return resolve_public_mode()

    @property
    def allowed_origins(self) -> List[str]:
        return resolve_allowed_origins()

    @property
    def access_token(self) -> Optional[str]:
        return resolve_access_token()

    @property
    def max_queued_jobs(self) -> int:
        return resolve_max_queued_jobs()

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
