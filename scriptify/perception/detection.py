"""
Detection Module for Scriptify.

Encapsulates Grounding DINO Swin-T object detection with normalized bounding boxes,
confidence scores, and object prominence calculation.
"""

from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np
from PIL import Image

from scriptify.core.config import settings
from scriptify.core.logging import get_logger
from scriptify.models.schemas import BoundingBox, Detection

logger = get_logger("perception.detection")

DEFAULT_BOX_THRESHOLD = 0.25
DEFAULT_TEXT_THRESHOLD = 0.20

DEFAULT_CREATOR_PROMPT = (
    "spider-man . hulk . superhero . "
    "person . man . woman . crowd . car . sports car . supercar . suv . motorcycle . sportbike . bike . bicycle . "
    "bus . truck . train . airplane . boat . dog . cat . bird . parrot . macaw . horse . cow . elephant . "
    "wildlife . animal . tree . flower . forest . mountain . beach . ocean . river . sky . "
    "sunset . building . skyscraper . house . temple . church . mosque . monument . statue . "
    "bridge . fort . tower . stadium . street . road . highway . sign . billboard . "
    "logo . food . drink . restaurant . laptop . phone . camera . gadget . "
    "room . desk . chair . sofa . bed . table . monitor . tv . lamp . kitchen . "
    "bookshelf . plant . window . keyboard . speaker"
)


def _suppress_spurious_architecture_label(label: str, confidence: float) -> str:
    """Suppress low-confidence (< 0.55) palace/castle/monument hallucinations to everyday structures."""
    lbl = (label or "").strip().lower()
    if lbl in ("palace", "castle") and confidence < 0.55:
        return "house"
    if lbl == "monument" and confidence < 0.55:
        return "building"
    return label


def build_detection_prompt(extra_terms: Optional[List[str]] = None) -> str:
    """Build dynamic detection prompt expanding DEFAULT_CREATOR_PROMPT with extra terms."""
    if not extra_terms:
        return DEFAULT_CREATOR_PROMPT
    cleaned = [t.strip() for t in extra_terms if t and t.strip()]
    if not cleaned:
        return DEFAULT_CREATOR_PROMPT
    return f"{DEFAULT_CREATOR_PROMPT} . {' . '.join(cleaned)}"


_SHARED_DINO_MODELS = {}
_SHARED_STANDARD_DETECTORS = {}


def release_dino_vram() -> None:
    """Release cached Grounding DINO models from GPU VRAM before VLM loading."""
    global _SHARED_DINO_MODELS
    for key in list(_SHARED_DINO_MODELS.keys()):
        model = _SHARED_DINO_MODELS.pop(key, None)
        if model is not None:
            try:
                model.to("cpu")
            except Exception:
                pass
            del model


class ObjectDetector:
    """Grounding DINO detector wrapper with lightweight fallback."""

    def __init__(self, force_cpu: bool = False):
        self.force_cpu = force_cpu
        self._model = None
        self._model_loaded = False
        self._standard_detector = None
        self._coco_categories = None
        self._clip_verifier = None

    def release_vram(self) -> None:
        """Release instance and shared GPU references for sequential VRAM handoff."""
        if self._model is not None:
            try:
                self._model.to("cpu")
            except Exception:
                pass
        self._model = None
        self._model_loaded = False
        release_dino_vram()
        if self._clip_verifier is not None and hasattr(self._clip_verifier, "release_vram"):
            self._clip_verifier.release_vram()

    def _load_model(self):
        if self._model_loaded:
            return self._model

        # Attempt to load Grounding DINO if weights exist
        weights_candidates = settings.paths.grounding_dino_weights_candidates()
        weights_path = next((p for p in weights_candidates if p.exists()), None)

        if weights_path is not None:
            try:
                import sys
                import numpy as np
                if not hasattr(np, "long"):
                    np.long = int
                if not hasattr(np, "ulong"):
                    np.ulong = int

                dino_dirs = settings.paths.grounding_dino_repo_candidates()
                for d in dino_dirs:
                    if d.exists() and str(d) not in sys.path:
                        sys.path.insert(0, str(d))

                import torch
                from transformers import BertModel
                from transformers.modeling_utils import ModuleUtilsMixin

                if not hasattr(BertModel, "get_head_mask"):
                    def _get_head_mask(self, head_mask, num_hidden_layers, is_attention_chunked=False):
                        if head_mask is not None:
                            return head_mask
                        return [None] * num_hidden_layers
                    BertModel.get_head_mask = _get_head_mask

                if not hasattr(BertModel, "invert_attention_mask"):
                    def _invert_attention_mask(self, encoder_attention_mask):
                        if encoder_attention_mask.dim() == 3:
                            extended = encoder_attention_mask[:, None, :, :]
                        elif encoder_attention_mask.dim() == 2:
                            extended = encoder_attention_mask[:, None, None, :]
                        else:
                            extended = encoder_attention_mask
                        target_dtype = getattr(self, "dtype", torch.float32)
                        extended = extended.to(dtype=target_dtype)
                        return (1.0 - extended) * torch.finfo(target_dtype).min
                    BertModel.invert_attention_mask = _invert_attention_mask

                orig_get_extended = getattr(ModuleUtilsMixin, "get_extended_attention_mask", None)
                if orig_get_extended is not None:
                    def _fixed_get_extended_attention_mask(self, attention_mask, input_shape=None, device=None, dtype=None):
                        if isinstance(device, torch.dtype):
                            actual_dtype = device
                        elif dtype is not None:
                            actual_dtype = dtype
                        else:
                            actual_dtype = getattr(self, "dtype", torch.float32)
                        return orig_get_extended(self, attention_mask, input_shape=input_shape, dtype=actual_dtype)
                    ModuleUtilsMixin.get_extended_attention_mask = _fixed_get_extended_attention_mask
                elif not hasattr(BertModel, "get_extended_attention_mask"):
                    def _compat_get_extended_attention_mask(self, attention_mask, input_shape=None, device=None, dtype=None):
                        if isinstance(device, torch.dtype):
                            actual_dtype = device
                        elif dtype is not None:
                            actual_dtype = dtype
                        else:
                            actual_dtype = getattr(self, "dtype", torch.float32)
                        if attention_mask.dim() == 3:
                            extended = attention_mask[:, None, :, :]
                        elif attention_mask.dim() == 2:
                            extended = attention_mask[:, None, None, :]
                        else:
                            extended = attention_mask
                        extended = extended.to(dtype=actual_dtype)
                        return (1.0 - extended) * torch.finfo(actual_dtype).min
                    BertModel.get_extended_attention_mask = _compat_get_extended_attention_mask

                # Transformers 5.x compatibility shims for GroundingDINO's BertModelWarper
                import inspect
                from transformers.models.bert.modeling_bert import BertEmbeddings, BertEncoder

                emb_params = inspect.signature(BertEmbeddings.forward).parameters
                if "past_key_values_length" not in emb_params and not getattr(BertEmbeddings.forward, "_v2s_shimmed", False):
                    _orig_emb_fwd = BertEmbeddings.forward
                    def _compat_emb_forward(self, *args, past_key_values_length=0, **kwargs):
                        if "cache_length" in emb_params and "cache_length" not in kwargs:
                            kwargs["cache_length"] = past_key_values_length
                        return _orig_emb_fwd(self, *args, **kwargs)
                    _compat_emb_forward._v2s_shimmed = True
                    BertEmbeddings.forward = _compat_emb_forward

                enc_params = inspect.signature(BertEncoder.forward).parameters
                if "past_key_values" not in enc_params and not getattr(BertEncoder.forward, "_v2s_shimmed", False):
                    _orig_enc_fwd = BertEncoder.forward
                    def _compat_enc_forward(self, *args, past_key_values=None, head_mask=None, **kwargs):
                        if "cache" in enc_params and "cache" not in kwargs:
                            kwargs["cache"] = past_key_values
                        return _orig_enc_fwd(self, *args, **kwargs)
                    _compat_enc_forward._v2s_shimmed = True
                    BertEncoder.forward = _compat_enc_forward

                from groundingdino.util.inference import load_model

                config_candidates = settings.paths.grounding_dino_config_candidates()
                config_path = next((p for p in config_candidates if p.exists()), None)

                if config_path is not None:
                    device = "cpu" if self.force_cpu or not torch.cuda.is_available() else "cuda"
                    global _SHARED_DINO_MODELS
                    cache_key = (device, str(weights_path))
                    if cache_key in _SHARED_DINO_MODELS:
                        self._model = _SHARED_DINO_MODELS[cache_key]
                        self._model_loaded = True
                        return self._model

                    self._model = load_model(str(config_path), str(weights_path), device=device)
                    _SHARED_DINO_MODELS[cache_key] = self._model
                    self._model_loaded = True
                    logger.info(f"Loaded Grounding DINO on {device}")
                    return self._model
            except Exception as exc:
                logger.warning(f"Could not load Grounding DINO: {exc}. Using lightweight multi-object detector.")

        self._model_loaded = True
        return None

    def detect(
        self,
        image: Image.Image,
        text_prompt: Optional[str] = None,
        extra_terms: Optional[List[str]] = None,
        box_threshold: float = DEFAULT_BOX_THRESHOLD,
        text_threshold: float = DEFAULT_TEXT_THRESHOLD,
    ) -> List[Detection]:
        """
        Detect objects in image and calculate normalized coordinates and prominence.
        Utilizes comprehensive creator taxonomy and non-destructive fine-grained labels.
        """
        if text_prompt is None:
            text_prompt = build_detection_prompt(extra_terms)
        elif extra_terms:
            cleaned = [t.strip() for t in extra_terms if t and t.strip()]
            if cleaned:
                text_prompt = f"{text_prompt} . {' . '.join(cleaned)}"

        model = self._load_model()
        width, height = image.size

        if model is not None:
            try:
                import torch
                from groundingdino.util.inference import predict
                import groundingdino.datasets.transforms as T
                import torchvision.ops as tv_ops

                transform = T.Compose([
                    T.RandomResize([800], max_size=1333),
                    T.ToTensor(),
                    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
                ])
                image_transformed, _ = transform(image.convert("RGB"), None)

                device = next(model.parameters()).device
                boxes, logits, phrases = predict(
                    model=model,
                    image=image_transformed,
                    caption=text_prompt,
                    box_threshold=box_threshold,
                    text_threshold=text_threshold,
                    device=device,
                    remove_combined=True,
                )

                # Drop whole-frame low-confidence background venue overlays BEFORE Class-Agnostic NMS
                # so a 98%-frame 'kitchen'/'church'/'mosque'/'temple' box never suppresses foreground subjects
                pre_nms_venue_labels = {
                    "restaurant", "building", "house", "sign", "billboard",
                    "stadium", "café", "cafe", "store", "shop", "kitchen",
                    "church", "mosque", "temple",
                }
                valid_pre_indices = []
                for idx in range(len(boxes)):
                    bw_i = float(boxes[idx][2].item())
                    bh_i = float(boxes[idx][3].item())
                    area_i = bw_i * bh_i
                    conf_i = float(logits[idx].item())
                    phr_i = (phrases[idx] or "").strip().lower()
                    if area_i > 0.70 and conf_i < 0.55 and any(vl in phr_i for vl in pre_nms_venue_labels):
                        logger.info(
                            f"Pre-NMS filtered whole-frame background false positive: '{phr_i}' (area={area_i:.3f}, conf={conf_i:.3f})"
                        )
                        continue
                    valid_pre_indices.append(idx)

                # Deduplicate overlapping boxes with Class-Agnostic NMS (IoU threshold 0.50)
                if valid_pre_indices:
                    sub_boxes = boxes[valid_pre_indices]
                    sub_logits = logits[valid_pre_indices]
                    cx, cy, bw, bh = sub_boxes.unbind(-1)
                    bx1 = (cx - bw / 2.0).clamp(0.0, 1.0)
                    by1 = (cy - bh / 2.0).clamp(0.0, 1.0)
                    bx2 = (cx + bw / 2.0).clamp(0.0, 1.0)
                    by2 = (cy + bh / 2.0).clamp(0.0, 1.0)
                    boxes_xyxy = torch.stack([bx1, by1, bx2, by2], dim=-1)
                    nms_rel = tv_ops.nms(boxes_xyxy, sub_logits, iou_threshold=0.50).cpu().tolist()
                    keep_indices = [valid_pre_indices[r] for r in nms_rel]
                else:
                    keep_indices = []

                # Build lookup of discrete prompt terms sorted by length descending
                prompt_terms = sorted(
                    [t.strip().lower() for t in text_prompt.split(".") if t.strip()],
                    key=len,
                    reverse=True,
                )

                detections: List[Detection] = []
                for det_rank, idx in enumerate(keep_indices):
                    box = boxes[idx]
                    logit = logits[idx]
                    phrase = phrases[idx]

                    # Box is [cx, cy, w, h] normalized
                    cx, cy, w, h = box.tolist()
                    x1 = max(0.0, min(1.0, cx - w / 2.0))
                    y1 = max(0.0, min(1.0, cy - h / 2.0))
                    x2 = max(0.0, min(1.0, cx + w / 2.0))
                    y2 = max(0.0, min(1.0, cy + h / 2.0))

                    if x2 <= x1 or y2 <= y1:
                        continue

                    conf = float(logit)
                    prominence = (x2 - x1) * (y2 - y1)
                    bbox = BoundingBox(x1=round(x1, 4), y1=round(y1, 4), x2=round(x2, 4), y2=round(y2, 4))

                    # Non-destructive fine-grained label: keep exact phrase detected (cleaned of extra whitespace)
                    raw_label = phrase.strip().lower()
                    if not raw_label:
                        raw_label = "salient visual object"
                    elif raw_label not in prompt_terms:
                        # Prevent merging adjacent prompt words (e.g. 'ocean river' -> 'ocean', 'spider - man airplane macaw' -> 'macaw')
                        raw_words = set(raw_label.replace("-", " ").split())
                        matching_terms = [t for t in prompt_terms if t in raw_words or t == raw_label or any(w in raw_words for w in t.split())]
                        if len(matching_terms) > 1:
                            # Disambiguate multi-word token overlap using OpenCLIP
                            try:
                                if self._clip_verifier is None:
                                    from scriptify.verification.openclip import ClipVisualVerifier
                                    self._clip_verifier = ClipVisualVerifier(force_cpu=self.force_cpu)
                                coarse_lbl, coarse_score = self._clip_verifier.classify_coarse_label(image, bbox)
                                if coarse_lbl != "salient visual object" and (coarse_lbl in matching_terms or any(coarse_lbl in mt or mt in coarse_lbl for mt in matching_terms)):
                                    raw_label = coarse_lbl
                                elif matching_terms:
                                    raw_label = matching_terms[0]
                            except Exception:
                                raw_label = matching_terms[0]
                        elif matching_terms:
                            raw_label = matching_terms[0]

                    relabel_conf: Optional[float] = None
                    # Disambiguate tall SUV vs low-slung supercar
                    if raw_label in ("supercar", "sports car"):
                        try:
                            if self._clip_verifier is None:
                                from scriptify.verification.openclip import ClipVisualVerifier
                                self._clip_verifier = ClipVisualVerifier(force_cpu=self.force_cpu)
                            coarse_lbl, coarse_score = self._clip_verifier.classify_coarse_label(image, bbox)
                            if coarse_lbl in ("suv", "car", "motorcycle", "scooter"):
                                logger.info(f"Relabeled '{raw_label}' to '{coarse_lbl}' (OpenCLIP sim={coarse_score:.3f})")
                                raw_label = coarse_lbl
                                relabel_conf = coarse_score
                        except Exception:
                            pass

                    # Visual consistency check: If raw_label is a person but crop strongly resembles wildlife/species/vehicle/indoor
                    if raw_label in ("man", "person", "woman", "spider-man") and conf < 0.50:
                        try:
                            if self._clip_verifier is None:
                                from scriptify.verification.openclip import ClipVisualVerifier
                                self._clip_verifier = ClipVisualVerifier(force_cpu=self.force_cpu)
                            coarse_lbl, coarse_score = self._clip_verifier.classify_coarse_label(image, bbox)
                            if coarse_lbl not in ("person", "salient visual object") and coarse_score >= 0.22:
                                logger.info(f"Corrected spurious person detection '{raw_label}' to '{coarse_lbl}' (OpenCLIP sim={coarse_score:.3f})")
                                raw_label = coarse_lbl
                                relabel_conf = coarse_score
                        except Exception:
                            pass

                    # Enforce palace/castle/monument suppression (< 0.55) AFTER all OpenCLIP relabeling passes
                    arch_check_conf = min(conf, relabel_conf) if relabel_conf is not None else conf
                    raw_label = _suppress_spurious_architecture_label(raw_label, arch_check_conf)

                    detections.append(
                        Detection(
                            detection_id=f"det_{det_rank}",
                            box=bbox,
                            label=raw_label,
                            confidence=round(conf, 4),
                            prominence=round(prominence, 4),
                        )
                    )
                # Apply unified Saliency Hierarchy filtering
                return self._filter_saliency_hierarchy(detections)
            except Exception as exc:
                logger.error(f"Inference error in Grounding DINO: {exc}. Falling back to multi-object perceptual detector.")


        # Multi-object perceptual detector (CPU / offline when heavy model unmounted)
        return self._fallback_detect(image)

    def _fallback_detect(self, image: Image.Image) -> List[Detection]:
        """
        Lightweight multi-object perceptual detector using OpenCV:
        Detects people (via HOG), prominent signage / architectural features,
        and salient foreground elements across the scene.
        """
        import cv2

        w, h = image.size
        img_np = np.array(image.convert("RGB"))
        img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

        detections: List[Detection] = []
        det_idx = 0

        # 1. Multi-category object detection via torchvision SSDLite MobileNetV3 (80 COCO classes)
        try:
            global _SHARED_STANDARD_DETECTORS
            if "ssdlite" in _SHARED_STANDARD_DETECTORS:
                self._standard_detector, self._coco_categories = _SHARED_STANDARD_DETECTORS["ssdlite"]
            elif self._standard_detector is None:
                import torchvision.models.detection as tv_d
                self._standard_detector = tv_d.ssdlite320_mobilenet_v3_large(
                    weights=tv_d.SSDLite320_MobileNet_V3_Large_Weights.DEFAULT
                ).eval()
                self._coco_categories = tv_d.SSDLite320_MobileNet_V3_Large_Weights.DEFAULT.meta.get("categories", [])
                _SHARED_STANDARD_DETECTORS["ssdlite"] = (self._standard_detector, self._coco_categories)

            import torch
            import torchvision.transforms.functional as tv_F

            t = tv_F.to_tensor(image.convert("RGB")).unsqueeze(0)
            with torch.no_grad():
                pred = self._standard_detector(t)[0]

            score_mask = pred["scores"] >= 0.15
            if not score_mask.any() and len(pred["scores"]) > 0 and (pred["scores"] >= 0.10).any():
                score_mask = pred["scores"] >= 0.10
            sel_boxes = pred["boxes"][score_mask]
            sel_scores = pred["scores"][score_mask]
            sel_labels = pred["labels"][score_mask]

            for box, score, label_idx in zip(sel_boxes, sel_scores, sel_labels):
                bx1, by1, bx2, by2 = box.tolist()
                x1 = max(0.0, min(1.0, float(bx1) / w))
                y1 = max(0.0, min(1.0, float(by1) / h))
                x2 = max(0.0, min(1.0, float(bx2) / w))
                y2 = max(0.0, min(1.0, float(by2) / h))

                if x2 > x1 and y2 > y1:
                    prom = (x2 - x1) * (y2 - y1)
                    idx = int(label_idx)
                    lbl = self._coco_categories[idx] if self._coco_categories and idx < len(self._coco_categories) else "object"
                    detections.append(
                        Detection(
                            detection_id=f"det_{lbl}_{det_idx}",
                            box=BoundingBox(x1=round(x1, 4), y1=round(y1, 4), x2=round(x2, 4), y2=round(y2, 4)),
                            label=lbl,
                            confidence=round(float(score), 4),
                            prominence=round(prom, 4),
                        )
                    )
                    det_idx += 1
        except Exception as e:
            logger.debug(f"SSDLite detector exception: {e}")

        # 2. Prominent contours only when no objects detected
        if not detections:
            try:
                scale = 512.0 / max(w, h) if max(w, h) > 512 else 1.0
                sw, sh = int(round(w * scale)), int(round(h * scale))
                small_bgr = cv2.resize(img_bgr, (sw, sh)) if scale < 1.0 else img_bgr
                gray = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2GRAY)
                grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
                grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
                grad = cv2.addWeighted(np.absolute(grad_x), 0.5, np.absolute(grad_y), 0.5, 0)
                grad = cv2.convertScaleAbs(grad)
                _, thresh = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 7))
                closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
                contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

                for cnt in contours:
                    cx, cy, cw, ch = cv2.boundingRect(cnt)
                    area_ratio = (cw * ch) / float(sw * sh)
                    if 0.04 <= area_ratio <= 0.80:
                        x1 = max(0.0, min(1.0, float(cx) / sw))
                        y1 = max(0.0, min(1.0, float(cy) / sh))
                        x2 = max(0.0, min(1.0, float(cx + cw) / sw))
                        y2 = max(0.0, min(1.0, float(cy + ch) / sh))
                        aspect = float(cw) / float(ch)

                        if aspect > 1.6 and area_ratio < 0.12:
                            label = "signage / architectural emblem"
                            conf = 0.88
                        else:
                            label = "salient visual object"
                            conf = 0.75

                        detections.append(
                            Detection(
                                detection_id=f"det_{label.replace(' ', '_').replace('/', '_')}_{det_idx}",
                                box=BoundingBox(x1=round(x1, 4), y1=round(y1, 4), x2=round(x2, 4), y2=round(y2, 4)),
                                label=label,
                                confidence=conf,
                                prominence=round(area_ratio, 4),
                            )
                        )
                        det_idx += 1
                        if det_idx >= 10:
                            break
            except Exception as e:
                logger.debug(f"Contour detector exception: {e}")

        # 3. Always include prominent environmental structure if nothing else
        if not detections:
            center_box = BoundingBox(x1=0.20, y1=0.20, x2=0.80, y2=0.80)
            detections.append(
                Detection(
                    detection_id="det_focal_0",
                    box=center_box,
                    label="salient visual object",
                    confidence=0.85,
                    prominence=0.36,
                )
            )

        # 4. OpenCLIP semantic relabeling pass:
        # Never emit "salient visual object" on recognizable subjects.
        # Use OpenCLIP to classify crop into actual noun (e.g., macaw, bird, car, motorcycle, person, monument, etc.)
        for det in detections:
            is_generic = det.label == "salient visual object"
            is_suspicious_coco = det.label in ("person", "skis", "kite", "umbrella") and det.confidence < 0.90
            if is_generic or is_suspicious_coco:
                try:
                    if self._clip_verifier is None:
                        from scriptify.verification.openclip import ClipVisualVerifier
                        self._clip_verifier = ClipVisualVerifier(force_cpu=self.force_cpu)
                    coarse_lbl, coarse_score = self._clip_verifier.classify_coarse_label(image, det.box)
                    if coarse_lbl != "salient visual object" and coarse_score >= 0.19:
                        if is_suspicious_coco and coarse_lbl == "person":
                            continue
                        guarded_lbl = _suppress_spurious_architecture_label(coarse_lbl, coarse_score)
                        logger.info(
                            f"Relabeled '{det.label}' to '{guarded_lbl}' via OpenCLIP coarse classification (score={coarse_score:.3f})"
                        )
                        det.label = guarded_lbl
                        det.confidence = round(max(det.confidence, coarse_score), 4)
                except Exception as ex:
                    logger.debug(f"OpenCLIP coarse relabeling error: {ex}")
            det.label = _suppress_spurious_architecture_label(det.label, det.confidence)

        return self._filter_saliency_hierarchy(detections)

    def _filter_saliency_hierarchy(self, detections: List[Detection]) -> List[Detection]:
        """
        Apply Saliency Hierarchy filtering:
        1. Filters out whole-frame background false positives (prominence > 0.70 with confidence < 0.55).
        2. Sorts detections by visual prominence * confidence descending.
        3. If a dominant primary subject (saliency >= 0.12) commands the frame,
           suppresses tiny noise boxes (< 0.035) that hallucinate conflicting background categories.
        """
        if not detections:
            return []

        # Filter out whole-frame background false positives (Bug 3)
        # e.g., bounding box covering prominence > 0.70 with confidence < 0.55
        # for venue/indoor/background labels like "restaurant", "building", "house", "sign", "billboard", "stadium"
        venue_labels = {
            "restaurant", "building", "house", "sign", "billboard",
            "stadium", "café", "cafe", "store", "shop", "kitchen",
            "church", "mosque", "temple",
        }
        filtered: List[Detection] = []
        for d in detections:
            prom = d.prominence or (d.box.area if d.box else 0.0)
            if prom > 0.70 and d.confidence < 0.55 and any(vl in d.label.lower() for vl in venue_labels):
                logger.info(f"Filtered whole-frame background false positive: {d.label} (prominence={prom:.3f}, conf={d.confidence:.3f})")
                continue
            filtered.append(d)
        detections = filtered
        if not detections:
            return []

        # Sort detections by prominence * confidence descending (Saliency Hierarchy)
        detections.sort(key=lambda d: (d.prominence or (d.box.area if d.box else 0.0)) * d.confidence, reverse=True)

        dominant_saliency = (detections[0].prominence or (detections[0].box.area if detections[0].box else 0.0)) * detections[0].confidence
        if dominant_saliency >= 0.12:
            detections = [
                d for d in detections
                if (
                    d == detections[0]
                    or "sign" in d.label.lower()
                    or ((d.prominence or (d.box.area if d.box else 0.0)) * d.confidence >= 0.035)
                )
            ]

        return detections
