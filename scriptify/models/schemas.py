"""
Scriptify Schemas and Data Models.

Strict Pydantic models for all pipeline contracts across:
- Perception (Grounding DINO, ByteTrack, EasyOCR)
- Entity Candidate Generation & Knowledge Retrieval (Wikidata)
- Entity Resolution & OpenCLIP Visual Verification
- VKOS Feature Extraction (13 CORE features) & Tripartite Gate
- Script Generation & Provenance Tracking
- Asynchronous Job Contracts
"""

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ============================================================================
# 1. Enums
# ============================================================================

class Modality(str, Enum):
    IMAGE = "image"
    VIDEO = "video"


class VKOSDecisionType(str, Enum):
    ENRICH = "ENRICH"
    SKIP = "SKIP"
    UNKNOWN = "UNKNOWN"


class ResolutionStatus(str, Enum):
    RESOLVED_CANDIDATE = "RESOLVED_CANDIDATE"
    UNRESOLVED = "UNRESOLVED"
    AMBIGUOUS_CANDIDATE = "AMBIGUOUS_CANDIDATE"
    KNOWLEDGE_NOT_FOUND = "KNOWLEDGE_NOT_FOUND"
    RETRIEVAL_ERROR = "RETRIEVAL_ERROR"
    NOT_AVAILABLE = "NOT_AVAILABLE"


class VisualVerificationStatus(str, Enum):
    VISUALLY_SUPPORTED = "VISUALLY_SUPPORTED"
    VISUAL_VERIFICATION_UNCERTAIN = "VISUAL_VERIFICATION_UNCERTAIN"
    VISUALLY_INCOMPATIBLE = "VISUALLY_INCOMPATIBLE"
    NOT_AVAILABLE = "NOT_AVAILABLE"


class JobStatusType(str, Enum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXECUTION_UNAVAILABLE = "EXECUTION_UNAVAILABLE"


class BackendType(str, Enum):
    KAGGLE = "kaggle"
    LOCAL_CPU = "local_cpu"
    LOCAL_GPU = "local_gpu"



# ============================================================================
# 2. Media & Perception Schemas
# ============================================================================

class MediaMetadata(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)
    channels: int = Field(default=3)
    fps: Optional[float] = Field(default=None)
    frame_count: Optional[int] = Field(default=1)
    duration_seconds: Optional[float] = Field(default=None)


class InputMedia(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    sample_id: str
    media_path: Path
    modality: Modality
    dataset: Optional[str] = None
    metadata: Optional[MediaMetadata] = None


class BoundingBox(BaseModel):
    """Normalized [0, 1] bounding box."""
    x1: float = Field(..., ge=0.0, le=1.0)
    y1: float = Field(..., ge=0.0, le=1.0)
    x2: float = Field(..., ge=0.0, le=1.0)
    y2: float = Field(..., ge=0.0, le=1.0)

    @property
    def area(self) -> float:
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)

    @field_validator("x2")
    @classmethod
    def check_x2_gte_x1(cls, v: float, info) -> float:
        if "x1" in info.data and v < info.data["x1"]:
            raise ValueError(f"x2 ({v}) cannot be less than x1 ({info.data['x1']})")
        return v

    @field_validator("y2")
    @classmethod
    def check_y2_gte_y1(cls, v: float, info) -> float:
        if "y1" in info.data and v < info.data["y1"]:
            raise ValueError(f"y2 ({v}) cannot be less than y1 ({info.data['y1']})")
        return v


class Detection(BaseModel):
    detection_id: Optional[str] = None
    box: BoundingBox
    label: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    prominence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class Track(BaseModel):
    track_id: int
    class_name: Optional[str] = None
    start_frame: int
    end_frame: int
    trajectory: List[BoundingBox] = Field(default_factory=list)
    representative_frame_idx: Optional[int] = None
    prominence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    detection_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class OCREvidence(BaseModel):
    text: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    box: Optional[BoundingBox] = None
    associated_object_id: Optional[str] = None


# ============================================================================
# 3. Candidate Generation & Knowledge Schemas
# ============================================================================

class EntityCandidate(BaseModel):
    name: str
    candidate_type: str = Field(default="generic_category")
    source: str = Field(default="grounded_perceptual_fallback")
    confidence: Optional[float] = None
    rationale: Optional[str] = None


class CandidateGenerationResult(BaseModel):
    candidates: List[EntityCandidate] = Field(default_factory=list)
    method: str = Field(default="fallback")
    specific_identity_proposed: bool = False
    source_evidence: List[str] = Field(default_factory=list)
    fallback_reason: Optional[str] = None


class KnowledgeCandidate(BaseModel):
    qid: str
    label: str
    description: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    wikipedia_title: Optional[str] = None
    resolution_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class EntityResolution(BaseModel):
    status: ResolutionStatus
    selected_candidate: Optional[KnowledgeCandidate] = None
    candidates: List[KnowledgeCandidate] = Field(default_factory=list)
    resolution_score_best: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    resolution_margin: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    candidate_count: int = 0


class VisualVerification(BaseModel):
    status: VisualVerificationStatus
    score: Optional[float] = None
    crop_similarity: Optional[float] = None
    context_similarity: Optional[float] = None
    threshold_used: float = 0.25


# ============================================================================
# 4. VKOS Feature Extraction & Tripartite Gate
# ============================================================================

class VKOSFeatures(BaseModel):
    """
    13 CORE features mapped strictly to the 6 approved dimensions:
      - Dim 1: Detection Confidence & Prominence (detection_confidence, object_prominence, modality)
      - Dim 2: Entity & Resolution Confidence (resolution_score_best, entity_type)
      - Dim 3: Ambiguity & Retrieval Breadth (resolution_margin, knowledge_candidate_count)
      - Dim 4: Knowledge Availability (has_wikidata_match, description_length)
      - Dim 5: Rarity Proxy & Context Grounding (num_objects_in_scene, ocr_evidence_present, ocr_evidence_count)
      - Dim 6: Visual Uniqueness & Verification (visual_verification_score)
    """
    visual_verification_score: Optional[float] = None
    object_prominence: Optional[float] = None
    detection_confidence: Optional[float] = None
    modality: int = 0
    resolution_score_best: Optional[float] = None
    resolution_margin: Optional[float] = None
    knowledge_candidate_count: int = 0
    entity_type: Optional[str] = "none"
    has_wikidata_match: int = 0
    description_length: int = 0
    ocr_evidence_present: int = 0
    ocr_evidence_count: int = 0
    num_objects_in_scene: int = 0

    def to_feature_vector(self) -> Dict[str, Any]:
        return {
            "visual_verification_score": self.visual_verification_score,
            "object_prominence": self.object_prominence,
            "detection_confidence": self.detection_confidence,
            "modality": self.modality,
            "resolution_score_best": self.resolution_score_best,
            "resolution_margin": self.resolution_margin,
            "knowledge_candidate_count": self.knowledge_candidate_count,
            "entity_type": self.entity_type,
            "has_wikidata_match": self.has_wikidata_match,
            "description_length": self.description_length,
            "ocr_evidence_present": self.ocr_evidence_present,
            "ocr_evidence_count": self.ocr_evidence_count,
            "num_objects_in_scene": self.num_objects_in_scene,
        }


class VKOSDecision(BaseModel):
    decision: VKOSDecisionType
    enrich_probability: Optional[float] = None
    threshold_used: float = 0.50
    model_name: str = "step13c_logistic_regression_pilot"
    model_calibration_status: str = "UNCALIBRATED_PILOT_ESTIMATE"
    reason: Optional[str] = None


# ============================================================================
# 5. Enrichment, Script Generation & Provenance
# ============================================================================

class EnrichmentFact(BaseModel):
    property_id: Optional[str] = None
    property_label: str
    value_label: str
    source_url: Optional[str] = None


class EnrichmentResult(BaseModel):
    status: str
    qid: Optional[str] = None
    entity_label: Optional[str] = None
    summary: Optional[str] = None
    facts: List[EnrichmentFact] = Field(default_factory=list)


class ScriptContext(BaseModel):
    sample_id: str
    modality: Modality
    scene_description: Optional[str] = None
    objects: List[Detection] = Field(default_factory=list)
    tracks: List[Track] = Field(default_factory=list)
    ocr_texts: List[str] = Field(default_factory=list)
    vkos_decision: Optional[VKOSDecision] = None
    enrichment: Optional[EnrichmentResult] = None
    entity_candidates: List[EntityCandidate] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GeneratedScript(BaseModel):
    sample_id: str
    narration_script: str
    script_style: str = "documentary_narration"
    word_count: int
    generation_method: str
    facts_referenced: List[str] = Field(default_factory=list)
    provenance_trace: Dict[str, Any] = Field(default_factory=dict)


class ProvenanceRecord(BaseModel):
    sample_id: str
    modality: Modality
    timestamp: str
    pipeline_version: str = "0.1.0"
    execution_backend: str = "kaggle"
    detection_model: str = "GroundingDINO-SwinT-OGC"
    tracking_model: Optional[str] = "ByteTrack"
    ocr_method: str = "EasyOCR"
    knowledge_source: str = "Wikidata"
    candidate_generation_method: str = "fallback"
    vlm_model: str = "Qwen2.5-VL-3B-Instruct"
    verification_model: str = "OpenCLIP-ViT-B-32"
    vkos_model: str = "step13c_logistic_regression_pilot"
    vkos_features: Optional[VKOSFeatures] = None
    vkos_decision: Optional[VKOSDecision] = None
    enrichment_status: Optional[str] = None
    generation_method: Optional[str] = None
    missingness_flags: Dict[str, str] = Field(default_factory=dict)
    execution_latency_seconds: Optional[float] = None


class PipelineResult(BaseModel):
    sample_id: str
    modality: Modality
    media_path: str
    script: GeneratedScript
    vkos_decision: VKOSDecision
    enrichment: Optional[EnrichmentResult] = None
    objects: List[Detection] = Field(default_factory=list)
    tracks: List[Track] = Field(default_factory=list)
    ocr_texts: List[str] = Field(default_factory=list)
    candidate_generation: Optional[CandidateGenerationResult] = None
    ranked_entities: List[EntityResolution] = Field(default_factory=list)
    verification_results: List[VisualVerification] = Field(default_factory=list)
    provenance: ProvenanceRecord
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ============================================================================
# 6. Job & API Contracts
# ============================================================================

class JobSubmissionRequest(BaseModel):
    style: str = "documentary_narration"
    max_objects: int = 5
    force_fallback: bool = False


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatusType
    stage: str
    progress_pct: int = 0
    message: Optional[str] = None
    error: Optional[str] = None
    result: Optional[PipelineResult] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
