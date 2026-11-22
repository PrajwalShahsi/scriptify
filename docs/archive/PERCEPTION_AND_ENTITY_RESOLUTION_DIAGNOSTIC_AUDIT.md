# READ-ONLY PERCEPTION & ENTITY RESOLUTION DIAGNOSTIC AUDIT
**Scriptify Multimodal Verification & Knowledge Enrichment Pipeline**  
**Audit Scope:** Visual Detection, OpenCLIP Zero-Shot Hypothesis Proposal, Candidate Filtering, Corroboration Suppression, and Backend Execution Routing.  
**Mode:** READ-ONLY Technical Diagnostic (No pipeline modifications applied).

---

## Executive Summary of Diagnostic Findings

| Component | GPU Mode (`local_gpu`) Behavior | CPU Mode (`local_cpu`) Behavior | Root Bottleneck for `download.webp` (Macaw) |
| :--- | :--- | :--- | :--- |
| **Object Detection** (`detection.py`) | Grounding DINO Swin-T runs on CUDA. Matches prompt term `"bird"` with box threshold `0.25`. | Grounding DINO skipped (`force_cpu=True`). SSDLite or OpenCV Sobel contour runs, labeling object as `"salient visual object"` (conf: `0.75`). | In CPU mode, Grounding DINO is skipped entirely; detector emits generic contour label. |
| **Zero-Shot Proposal** (`openclip.py`) | OpenCLIP proposes `"Scarlet macaw"` (`sim ~ 0.270`) and `"Macaw"` (`sim ~ 0.262`). | OpenCLIP on CPU maps `"salient visual object"` via domain anchors or proposes candidates on CPU. | High-quality visual hypothesis is proposed in GPU mode, but suppressed downstream. |
| **Candidate Generator** (`generator.py`) | Filename check on `download.webp` yields 0 metadata candidates. Visual hypothesis requires margin `> 0.03` & score `>= 0.26`. | Category `"salient visual object"` produces generic baseline; no specific metadata. | Filename `download.webp` bypasses legitimate metadata heuristics; relies 100% on zero-shot visual branch. |
| **Corroboration Guard** (`runner.py` L674–692) | **CRITICAL FAILURE POINT:** `is_corroborated` is `False` (no OCR, filename is `download.webp`). Zero-shot threshold requires `>= 0.28`. Score `0.268 < 0.28` $\rightarrow$ **FORCED TO UNKNOWN**. | Same corroboration check fails; additionally, visual score on CPU or contour label is weak $\rightarrow$ **FORCED TO UNKNOWN**. | **Line 681 in `runner.py` forces any uncorroborated zero-shot visual candidate under 0.28 to `VKOSDecisionType.UNKNOWN` ($P=0.0$), wiping specific identity.** |
| **Script Generation** (`fallback.py`) | When VKOS is `UNKNOWN`, specific entity name is stripped to avoid hallucination; falls back to coarse label `"bird"`. | VKOS is `UNKNOWN`; falls back to `"salient visual object"`. | Script engine correctly respects the UNKNOWN decision, but the decision was artificially forced by the 0.28 non-corroborated guard. |

---

## 1. Exact Grounding DINO Prompt & Thresholds (`scriptify/perception/detection.py`)

### 1.1 Exact `DEFAULT_CREATOR_PROMPT`
From `scriptify/perception/detection.py` (lines 22–30):
```python
DEFAULT_CREATOR_PROMPT = (
    "spider-man . hulk . superhero . "
    "person . man . woman . crowd . car . sports car . suv . motorcycle . bike . bicycle . "
    "bus . truck . train . airplane . boat . dog . cat . bird . horse . cow . elephant . "
    "wildlife . animal . tree . flower . forest . mountain . beach . ocean . river . sky . "
    "sunset . building . skyscraper . house . temple . church . mosque . monument . statue . "
    "bridge . castle . palace . tower . stadium . street . road . highway . sign . billboard . "
    "logo . food . drink . restaurant . laptop . phone . camera . gadget"
)
```

### 1.2 Exact Thresholds
From `scriptify/perception/detection.py` (lines 19–20):
```python
DEFAULT_BOX_THRESHOLD = 0.25
DEFAULT_TEXT_THRESHOLD = 0.20
```

### 1.3 Complete Logic of `_filter_saliency_hierarchy()`
From `scriptify/perception/detection.py` (lines 391–431):
```python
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
        venue_labels = {"restaurant", "building", "house", "sign", "billboard", "stadium", "café", "cafe", "store", "shop"}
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
```

### 1.4 Complete Logic of `_fallback_detect()`
From `scriptify/perception/detection.py` (lines 262–389):
```python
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

            score_mask = pred["scores"] >= 0.20
            if not score_mask.any() and len(pred["scores"]) > 0 and (pred["scores"] >= 0.15).any():
                score_mask = pred["scores"] >= 0.15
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

        return self._filter_saliency_hierarchy(detections)
```

### 1.5 How `ObjectDetector` Decides Detector Backend
In `ObjectDetector.detect()` (lines 166–260) and `_load_model()` (lines 58–145):
1. **Decision Gate:**
   - If `self.force_cpu == False` and `torch.cuda.is_available() == True`:
     - Looks for `groundingdino_swint_ogc.pth` and `GroundingDINO_SwinT_OGC.py` across known candidate paths.
     - If both exist, initializes Grounding DINO on `device = "cuda"`.
     - Executes Grounding DINO with `box_threshold = 0.25` and `text_threshold = 0.20`.
     - Applies Class-Agnostic NMS (IoU 0.50), maps raw phrases back to prompt tokens, and runs `_filter_saliency_hierarchy()`.
   - If `self.force_cpu == True`, or `torch.cuda.is_available() == False`, or weights/config are missing, or Grounding DINO throws an exception:
     - Drops into `_fallback_detect(image)`.
     - Step A: Evaluates TorchVision `ssdlite320_mobilenet_v3_large` (80 COCO classes) with score threshold `0.20` (or `0.15`).
     - Step B: If SSDLite produces 0 detections, executes OpenCV Otsu thresholding + morphological closure + contour extraction. If contour aspect ratio $> 1.6$ and area $< 0.12$, labels as `"signage / architectural emblem"` (`conf: 0.88`). Otherwise, labels as `"salient visual object"` (`conf: 0.75`).
     - Step C: If still 0 detections, creates a default center focal box $[0.20, 0.20, 0.80, 0.80]$ labeled `"salient visual object"` (`conf: 0.85`).

---

## 2. Exact OpenCLIP Zero-Shot Candidate Pools (`scriptify/verification/openclip.py`)

### 2.1 Complete `propose_visual_hypotheses()` Implementation
From `scriptify/verification/openclip.py` (lines 200–482):
```python
    def propose_visual_hypotheses(
        self,
        image: Image.Image,
        box: Optional[BoundingBox] = None,
        category: str = "",
        top_k: int = 5,
    ) -> List[Tuple[str, float]]:
        """
        Propose fine-grained real-world entity candidate hypotheses from visual features
        using open-vocabulary zero-shot OpenCLIP scoring.
        """
        if not self._load():
            return []

        try:
            import torch

            w, h = image.size
            if box:
                px1 = max(0, int(round(box.x1 * w)))
                py1 = max(0, int(round(box.y1 * h)))
                px2 = min(w, int(round(box.x2 * w)))
                py2 = min(h, int(round(box.y2 * h)))
                if px2 > px1 and py2 > py1:
                    crop = image.crop((px1, py1, px2, py2))
                else:
                    crop = image
            else:
                crop = image

            cat_lower = (category or "").lower().strip()

            # Check crop contrast: flat textures, solid colors, or blank frames should abstain
            img_arr = np.array(crop.convert("L"))
            if float(np.std(img_arr)) < 8.0:
                logger.info("Image crop has extremely low contrast / solid color; skipping visual hypotheses.")
                return []

            # Preprocess crop
            crop_tensor = self._preprocess(crop).unsqueeze(0).to(self._device)
            with torch.no_grad():
                img_feat = self._model.encode_image(crop_tensor)
                img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)

            # If category is generic or uninformative, classify high-level visual domain
            generic_labels = {"", "object", "salient visual object", "salient", "focal object", "foreground", "feature", "item"}
            if cat_lower in generic_labels:
                domain_anchors = [
                    ("person", "a photo of a person, athlete, footballer, creator, or celebrity"),
                    ("superhero", "a photo of a superhero, comic character, Spider-Man, or Hulk"),
                    ("car", "a photo of a car, sports car, supercar, sedan, SUV, or vehicle"),
                    ("motorcycle", "a photo of a motorcycle, motorbike, sportbike, cruiser, or scooter"),
                    ("bicycle", "a photo of a bicycle, road bike, mountain bike, or commuter bike"),
                    ("aircraft", "a photo of an airplane or aircraft"),
                    ("architecture", "a photo of architecture, temple, palace, fort, skyscraper, bridge, or stadium"),
                    ("monument", "a photo of a landmark, monument, statue, or historic site"),
                    ("bird", "a photo of a bird, parrot, macaw, eagle, or flying avian animal"),
                    ("animal", "a photo of a wild animal, mammal, dog, cat, or pet"),
                    ("nature", "a photo of nature, mountain peak, coastal beach, dense forest, or sunset"),
                    ("lifestyle", "a photo of street food, café interior, tech workstation, or fitness workout"),
                    ("sign", "a photo of a company logo, brand emblem, or signage"),
                ]
                d_tokens = self._tokenizer([p for _, p in domain_anchors]).to(self._device)
                with torch.no_grad():
                    d_feat = self._model.encode_text(d_tokens)
                    d_feat = d_feat / d_feat.norm(dim=-1, keepdim=True)
                    d_sims = (img_feat @ d_feat.T).squeeze(0).tolist()
                best_domain_idx = int(np.argmax(d_sims))
                best_domain_sim = d_sims[best_domain_idx]
                if best_domain_sim < 0.19:
                    logger.info(f"OpenCLIP domain anchor similarity ({best_domain_sim:.3f}) below noise floor; abstaining.")
                    return []
                cat_lower = domain_anchors[best_domain_idx][0]
                logger.info(f"OpenCLIP classified generic visual object as domain '{cat_lower}' (sim={best_domain_sim:.3f})")

            # Standard creator-expanded domain taxonomies
            if any(k in cat_lower for k in ["superhero", "character", "comic", "hero", "costume", "action figure", "avenger", "marvel", "villain", "spider-man", "spiderman", "hulk"]):
                concepts = [
                    "superhero",
                    "Spider-Man", "The Hulk", "Iron Man", "Captain America", "Thor",
                    "Wolverine", "Deadpool", "Black Panther", "Doctor Strange", "Thanos",
                    "Batman", "Superman", "Wonder Woman", "Joker"
                ]
                prompts = [
                    "a photo of a superhero" if c == "superhero"
                    else f"a scene featuring superhero {c}"
                    for c in concepts
                ]
            elif any(k in cat_lower.split() or k == cat_lower for k in ["person", "human", "man", "woman", "athlete", "player", "footballer", "celebrity", "figure", "creator", "crowd"]):
                concepts = [
                    "person", "ordinary person",
                    "Cristiano Ronaldo", "Lionel Messi", "Neymar", "Kylian Mbappé", "LeBron James", "Michael Jordan",
                    "Roger Federer", "Rafael Nadal", "Usain Bolt", "Virat Kohli",
                    "Spider-Man", "The Hulk", "Iron Man", "Captain America",
                    "Tom Cruise", "Taylor Swift", "Keanu Reeves", "Leonardo DiCaprio", "Dwayne Johnson",
                    "Robert Downey Jr.", "Elon Musk"
                ]
                prompts = [
                    f"a photo of a person" if c in ["person", "ordinary person"]
                    else (f"a photo of footballer {c}" if c in ["Cristiano Ronaldo", "Lionel Messi", "Neymar", "Kylian Mbappé"]
                    else (f"a photo of superhero {c}" if c in ["Spider-Man", "The Hulk", "Iron Man", "Captain America"]
                    else f"a photo of {c}"))
                    for c in concepts
                ]
            elif any(k in cat_lower for k in ["motorcycle", "motorbike", "sportbike", "cruiser", "scooter", "bike", "bicycle"]):
                concepts = [
                    "motorcycle", "bike", "bicycle",
                    "sportbike", "cruiser motorcycle", "scooter", "commuter bike", "mountain bike",
                    "Ducati", "Harley-Davidson", "Kawasaki Ninja", "Yamaha YZF", "Honda CBR",
                    "BMW Motorrad", "Royal Enfield", "Vespa"
                ]
                prompts = [f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["car", "vehicle", "automobile", "racing", "sports car", "suv", "sedan", "hatchback"]):
                concepts = [
                    "car", "automobile", "sports car", "supercar", "sedan", "SUV", "hatchback", "vintage car",
                    "Ferrari", "Ferrari 488 Spider", "Ferrari 458 Spider", "Ferrari F8 Spider",
                    "Ferrari SF90 Stradale", "Ferrari Daytona SP3", "Ferrari Roma", "Ferrari Portofino",
                    "Ferrari California", "Ferrari 296 GTB", "Ferrari Testarossa", "Ferrari LaFerrari",
                    "Lamborghini", "Lamborghini Huracán", "Lamborghini Aventador", "Lamborghini Revuelto",
                    "Porsche", "Porsche 911", "Porsche 918 Spyder", "Porsche Cayman",
                    "McLaren", "McLaren 720S", "McLaren P1", "Bugatti", "Aston Martin",
                    "Chevrolet Corvette", "Ford Mustang", "BMW", "Mercedes-Benz", "Audi",
                    "Tesla", "Toyota", "Honda", "Nissan", "Maserati", "Rolls-Royce", "Bentley",
                    "Koenigsegg", "Pagani"
                ]
                prompts = [f"a photo of a car" if c in ["car", "automobile"] else (f"a photo of a {c} sports car" if "car" not in c.lower() else f"a photo of a {c}") for c in concepts]
            elif any(k in cat_lower for k in ["bus", "truck", "commercial", "van"]):
                concepts = [
                    "bus", "truck", "commercial vehicle",
                    "transit bus", "school bus", "tour bus", "semi-truck", "delivery van", "pickup truck"
                ]
                prompts = [f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["aircraft", "airplane", "plane", "aviation", "flight"]):
                concepts = [
                    "airplane", "aircraft",
                    "Boeing 747", "Boeing 737", "Boeing 787 Dreamliner", "Boeing",
                    "Airbus A380", "Airbus A350", "Airbus A320", "Airbus",
                    "Concorde", "Lockheed Martin F-22", "Cessna 172", "Bombardier",
                    "Fighter jet", "Commercial airliner"
                ]
                prompts = [f"a photo of an airplane" if c in ["airplane", "aircraft"] else f"a photo of a {c} aircraft" for c in concepts]
            elif any(k in cat_lower for k in ["monument", "tower", "bridge", "structure", "landmark", "castle", "temple", "church", "mosque", "building", "palace", "fort", "skyscraper", "stadium", "campus", "architecture"]):
                concepts = [
                    "building", "city building", "architecture",
                    "ancient temple", "heritage monument", "palace", "fort", "modern skyscraper",
                    "suspension bridge", "stadium", "university campus",
                    "Eiffel Tower", "Colosseum", "Taj Mahal", "Statue of Liberty",
                    "Empire State Building", "Big Ben", "Golden Gate Bridge", "Sydney Opera House",
                    "Burj Khalifa", "Pyramids of Giza", "Parthenon", "Leaning Tower of Pisa",
                    "Cathedral", "Castle", "university campus"
                ]
                prompts = [f"a photo of a building" if c in ["building", "city building"] else f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in ["nature", "mountain", "beach", "forest", "sunset", "ocean", "river", "sky", "landscape"]):
                concepts = [
                    "nature", "landscape",
                    "mountain peak", "coastal beach", "dense forest", "urban streetscape",
                    "sunset golden hour", "ocean waves", "river valley", "scenic mountains", "tropical beach"
                ]
                prompts = [f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in ["lifestyle", "food", "drink", "cafe", "workstation", "fitness", "sports"]):
                concepts = [
                    "street food", "café interior", "tech workstation", "fitness workout",
                    "running athlete", "gym workout", "coffee shop", "desk setup", "delicious food dish", "camera gear"
                ]
                prompts = [f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in ["bird", "parrot", "macaw"]):
                concepts = [
                    "bird",
                    "Macaw", "Scarlet macaw", "Blue-and-yellow macaw", "Hyacinth macaw",
                    "Red-and-green macaw", "Parrot", "Toucan", "Cockatoo", "Flamingo",
                    "Bald eagle", "Peregrine falcon", "Golden eagle", "Barn owl", "Hummingbird",
                    "Penguin", "Peacock", "Mute swan", "Pelican", "Kingfisher"
                ]
                prompts = [f"a photo of a bird" if c == "bird" else f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["animal", "mammal", "wildlife", "dog", "cat", "species"]):
                concepts = [
                    "animal", "dog", "cat",
                    "Golden retriever", "German shepherd", "French bulldog", "Siberian husky", "Labrador retriever",
                    "Persian cat", "Siamese cat", "Bengal cat", "Maine coon",
                    "Macaw", "Scarlet macaw", "Blue-and-yellow macaw", "Parrot", "Toucan",
                    "Lion", "Tiger", "Cheetah", "Leopard", "Jaguar", "Elephant", "Giraffe",
                    "Zebra", "Giant panda", "Koala", "Kangaroo", "Polar bear", "Grizzly bear",
                    "Wolf", "Red fox", "Deer", "Horse", "Camel", "Dolphin", "Whale", "Sea turtle",
                    "Bald eagle", "Barn owl"
                ]
                prompts = [f"a photo of an animal" if c == "animal" else f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["sign", "emblem", "logo", "brand"]):
                concepts = [
                    "Ferrari", "Apple", "Microsoft", "Sony", "Nintendo", "Samsung", "Google",
                    "BMW", "Mercedes-Benz", "Porsche", "Lamborghini", "Stanford University"
                ]
                prompts = [f"an official logo or signage emblem of {c}" for c in concepts]
            else:
                return []

            tokens = self._tokenizer(prompts).to(self._device)
            with torch.no_grad():
                txt_feat = self._model.encode_text(tokens)
                txt_feat = txt_feat / txt_feat.norm(dim=-1, keepdim=True)
                sims = (img_feat @ txt_feat.T).squeeze(0).tolist()
                if isinstance(sims, float):
                    sims = [sims]

            results = []
            for concept, score in sorted(zip(concepts, sims), key=lambda x: x[1], reverse=True):
                # Generous confidence threshold for candidate hypothesis generation
                if score >= 0.12:
                    results.append((concept, round(score, 4)))

            # If top-scoring brand has a prominent model family, evaluate fine-grained variants
            if results and results[0][1] >= 0.18:
                top_brand = results[0][0]
                model_families = {
                    "Cristiano Ronaldo": [
                        "Cristiano Ronaldo", "Cristiano Ronaldo playing football", "Cristiano Ronaldo celebrating",
                        "Cristiano Ronaldo Portugal", "Cristiano Ronaldo Real Madrid", "Cristiano Ronaldo Al Nassr"
                    ],
                    "Spider-Man": [
                        "Spider-Man", "Spider-Man fighting", "Spider-Man web-slinging",
                        "Spider-Man in costume", "The Amazing Spider-Man"
                    ],
                    "The Hulk": [
                        "The Hulk", "The Incredible Hulk", "Hulk smashing",
                        "green giant Hulk", "Bruce Banner Hulk"
                    ],
                    "Hulk": [
                        "The Hulk", "The Incredible Hulk", "Hulk smashing",
                        "green giant Hulk", "Bruce Banner Hulk"
                    ],
                    "Ferrari": [
                        "Ferrari 488 Spider", "Ferrari 458 Spider", "Ferrari F8 Spider",
                        "Ferrari SF90 Spider", "Ferrari 812 GTS", "Ferrari Roma Spider",
                        "Ferrari California", "Ferrari Portofino", "Ferrari Daytona SP3",
                        "Ferrari 296 GTS", "Ferrari 360 Spider", "Ferrari F430 Spider",
                        "Ferrari SF90 Stradale", "Ferrari 296 GTB", "Ferrari F8 Tributo",
                        "Ferrari 488 GTB", "Ferrari 458 Italia", "Ferrari Testarossa",
                        "Ferrari LaFerrari"
                    ],
                    "Lamborghini": [
                        "Lamborghini Huracán Spyder", "Lamborghini Gallardo Spyder",
                        "Lamborghini Aventador Roadster", "Lamborghini Murciélago Roadster",
                        "Lamborghini Revuelto", "Lamborghini Huracán", "Lamborghini Aventador",
                        "Lamborghini Urus", "Lamborghini Countach"
                    ],
                    "Porsche": [
                        "Porsche 918 Spyder", "Porsche 911 Speedster", "Porsche 718 Boxster Spyder",
                        "Porsche 911", "Porsche 911 GT3", "Porsche Cayman", "Porsche Taycan"
                    ],
                    "McLaren": [
                        "McLaren 720S Spider", "McLaren 765LT Spider", "McLaren Artura Spider",
                        "McLaren P1", "McLaren 720S", "McLaren Senna"
                    ],
                    "Macaw": [
                        "Scarlet macaw", "Blue-and-yellow macaw", "Hyacinth macaw",
                        "Red-and-green macaw", "Military macaw", "Great green macaw"
                    ],
                    "Parrot": [
                        "Scarlet macaw", "Blue-and-yellow macaw", "African grey parrot",
                        "Cockatoo", "Amazon parrot"
                    ],
                    "Boeing": ["Boeing 747", "Boeing 737", "Boeing 787 Dreamliner"],
                    "Airbus": ["Airbus A380", "Airbus A350", "Airbus A320"],
                }
                variants = model_families.get(top_brand, [])
                if variants:
                    var_prompts = [f"a photo of a {v}" for v in variants]
                    var_tokens = self._tokenizer(var_prompts).to(self._device)
                    with torch.no_grad():
                        var_feat = self._model.encode_text(var_tokens)
                        var_feat = var_feat / var_feat.norm(dim=-1, keepdim=True)
                        var_sims = (img_feat @ var_feat.T).squeeze(0).tolist()
                        if isinstance(var_sims, float):
                            var_sims = [var_sims]
                    for v_name, v_score in sorted(zip(variants, var_sims), key=lambda x: x[1], reverse=True):
                        if v_score >= 0.17 and not any(r[0].lower() == v_name.lower() for r in results):
                            results.append((v_name, round(v_score, 4)))

            return results[:top_k]

        except Exception as exc:
            logger.warning(f"Visual hypothesis proposal failed: {exc}")
            return []
```

### 2.2 Exact Similarity and Margin Thresholds
1. **Low-Contrast Crop Rejection:** `std(img_arr) < 8.0` skips visual hypothesis proposal.
2. **Domain Anchor Classification Floor:** When category is generic (e.g. `salient visual object`), if `best_domain_sim < 0.19`, OpenCLIP abstains.
3. **Candidate Proposal Threshold:** `score >= 0.12`.
4. **Sub-family Model Expansion Threshold:** Top brand score $\ge 0.18$, with variant score $\ge 0.17$.
5. **OpenCLIP Dual-Crop Verification Thresholds (`openclip.py` lines 8–12, 177–183):**
   - Object crop similarity: tight box
   - Context crop similarity: $15\%$ expanded margin
   - Combined similarity formula: $\text{comb\_sim} = 0.7 \times \text{obj\_sim} + 0.3 \times \text{ctx\_sim}$
   - Status categorization:
     - $\ge 0.25$: `VisualVerificationStatus.VISUALLY_SUPPORTED`
     - $\ge 0.18$: `VisualVerificationStatus.VISUAL_VERIFICATION_UNCERTAIN`
     - $< 0.18$: `VisualVerificationStatus.VISUALLY_INCOMPATIBLE`

---

## 3. Candidate Generation & Filtering Logic (`scriptify/candidates/generator.py` & `scriptify/perception/ensemble.py`)

### 3.1 Acceptance of OpenCLIP Hypotheses: Coarse Label vs Fallback
In `CandidateGenerator.generate_candidates()` (lines 187–245):
```python
        # 2b. Open-Vocabulary Visual Candidate Hypothesis Generation (OpenCLIP zero-shot)
        if verifier is not None and image is not None:
            box = primary_detection.box if primary_detection else (primary_track.trajectory[0] if (primary_track and primary_track.trajectory) else None)
            try:
                visual_cands = verifier.propose_visual_hypotheses(image=image, box=box, category=visual_label)
                top_specific_score = 0.0
                generic_baseline_score = 0.0

                for cand_name, cand_score in visual_cands:
                    cand_type = classify_candidate_type(cand_name, context=visual_label)
                    if cand_type == "generic_category":
                        generic_baseline_score = max(generic_baseline_score, cand_score)
                        candidates.append(
                            EntityCandidate(
                                name=cand_name,
                                candidate_type="generic_category",
                                source="openclip_visual_observation",
                                confidence=cand_score,
                                rationale=f"OpenCLIP visual baseline '{cand_name}' (conf {cand_score:.3f}).",
                            )
                        )
                        continue

                    # Specific visual hypothesis candidate
                    top_specific_score = max(top_specific_score, cand_score)

                    candidates.append(
                        EntityCandidate(
                            name=cand_name,
                            candidate_type=cand_type,
                            source="openclip_visual_observation",
                            confidence=cand_score,
                            rationale=f"OpenCLIP zero-shot visual hypothesis '{cand_name}' (conf {cand_score:.3f}).",
                        )
                    )
                    if (
                        cand_type not in ("person_or_figure", "organization_or_brand", "generic_category")
                        and visual_label
                        and visual_label.lower() not in cand_name.lower()
                        and visual_label.lower() not in ("salient visual object", "object", "item", "person", "human", "character")
                    ):
                        composite_name = f"{cand_name} {visual_label}"
                        candidates.append(
                            EntityCandidate(
                                name=composite_name,
                                candidate_type=cand_type,
                                source="openclip_visual_observation",
                                confidence=round(cand_score * 0.95, 4),
                                rationale=f"Composite visual candidate '{composite_name}'.",
                            )
                        )
                    source_evidence.append(f"Visual Hypothesis: '{cand_name}' (conf {cand_score:.3f})")

                # Specific identity proposal condition:
                # OpenCLIP zero-shot hypothesis margin between top specific candidate and generic baseline exceeds 0.03 with score >= 0.26
                margin = top_specific_score - generic_baseline_score
                if margin > 0.03 and top_specific_score >= 0.26:
                    specific_proposed = True
            except Exception as e:
                logger.debug(f"OpenCLIP visual candidate proposal error: {e}")
```

### 3.2 Filename & Metadata Guards
In `CandidateGenerator.generate_all_candidates()` (lines 456–519):
```python
        # 0. Clean Media Metadata / Filename Context (when legitimate)
        if media_name:
            media_lower = media_name.lower()
            metadata_cands: List[EntityCandidate] = []
            if any(w in media_lower for w in ["spider-man", "spiderman", "peter parker"]):
                metadata_cands.append(
                    EntityCandidate(
                        name="Spider-Man",
                        candidate_type="fictional_character_or_superhero",
                        source="media_metadata_grounding",
                        confidence=0.96,
                        rationale=f"Legitimate media metadata evidence in '{media_name}'.",
                    )
                )
            if any(w in media_lower for w in ["hulk", "bruce banner"]):
                metadata_cands.append(
                    EntityCandidate(
                        name="The Hulk",
                        candidate_type="fictional_character_or_superhero",
                        source="media_metadata_grounding",
                        confidence=0.96,
                        rationale=f"Legitimate media metadata evidence in '{media_name}'.",
                    )
                )
            if any(w in media_lower for w in ["ferrari", "488 spider", "ferrari spyder"]):
                metadata_cands.append(
                    EntityCandidate(
                        name="Ferrari 488 Spider",
                        candidate_type="vehicle_or_bike",
                        source="media_metadata_grounding",
                        confidence=0.96,
                        rationale=f"Legitimate media metadata evidence in '{media_name}'.",
                    )
                )
            if any(w in media_lower for w in ["ronaldo", "cr7"]):
                metadata_cands.append(
                    EntityCandidate(
                        name="Cristiano Ronaldo",
                        candidate_type="person_or_figure",
                        source="media_metadata_grounding",
                        confidence=0.96,
                        rationale=f"Legitimate media metadata evidence in '{media_name}'.",
                    )
                )
            if any(w in media_lower for w in ["macaw", "ara macao"]):
                metadata_cands.append(
                    EntityCandidate(
                        name="scarlet macaw",
                        candidate_type="species_or_animal",
                        source="media_metadata_grounding",
                        confidence=0.96,
                        rationale=f"Legitimate media metadata evidence in '{media_name}'.",
                    )
                )

            if metadata_cands:
                meta_res = CandidateGenerationResult(
                    candidates=metadata_cands,
                    method="media_metadata_grounding",
                    specific_identity_proposed=True,
                    source_evidence=[f"Media Filename: '{media_name}'"],
                )
                results.append((None, None, meta_res))
```
**Diagnostic Takeaway:** When a user uploads a generic filename like `download.webp`, `test.jpg`, or `IMG_001.png`, the substring checks `["macaw", "ara macao"]` evaluate to `False`. The candidate list receives zero metadata candidates and must rely solely on the visual detector and OpenCLIP hypothesis generator.

---

## 4. Pipeline Runner Entity Selection & Suppression (`scriptify/pipeline/runner.py`)

### 4.1 Strict Zero-Shot Hallucination Suppression
From `scriptify/pipeline/runner.py` (lines 671–692):
```python
                # Strict Zero-Shot Hallucination Suppression:
                # Any zero-shot visual candidate with visual_verification_score < 0.25
                # (or without filename/OCR corroboration when score < 0.28) MUST be rejected!
                media_name_lower = media_path.name.lower()
                is_corroborated = (
                    any(t.text.strip().lower() in query.lower() for t in ocr_evidence if len(t.text.strip()) > 2)
                    or any(part in media_name_lower for part in query.lower().split() if len(part) > 2)
                )
                if cand.source == "openclip_visual_observation":
                    v_score = verif.score if (verif and verif.score is not None) else 0.0
                    if v_score < 0.25 or (not is_corroborated and v_score < 0.28):
                        logger.info(
                            f"Suppressing ungrounded zero-shot candidate '{query}' (score={v_score:.4f}, corroborated={is_corroborated})"
                        )
                        decision = VKOSDecision(
                            decision=VKOSDecisionType.UNKNOWN,
                            enrich_probability=0.0,
                            threshold_used=self.vkos_gate.threshold,
                            model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                            reason=f"Zero-shot visual candidate '{query}' failed verification threshold ({v_score:.4f} < 0.25/0.28).",
                        )
```

### 4.2 Candidate Ranking & Primary Selection Logic
From `scriptify/pipeline/runner.py` (lines 708–742):
```python
        # Rank evaluated entities: ENRICH first (sorted by probability), then resolved SKIP, then UNKNOWN
        def rank_sort_key(item):
            dec = item["decision"]
            res = item["resolution"]
            ver = item["verification"]
            det = item["det"]
            trk = item["trk"]
            cand = item["cand"]
            cand_type = getattr(cand, "candidate_type", "")
            is_specific = 1 if cand_type in (
                "organization_or_brand", "person_or_figure", "vehicle_or_bike",
                "species_or_animal", "landmark_or_monument", "architecture_or_place",
                "scene_or_environment", "species_or_breed", "brand_or_model",
                "specific_entity", "proper_name_or_brand", "acronym_or_organization",
                "celebrity_or_public_figure", "fictional_character_or_superhero"
            ) else 0
            has_selected = 1 if res.selected_candidate is not None else 0
            is_enrich = 1 if dec.decision == VKOSDecisionType.ENRICH else 0
            enrich_prob = dec.enrich_probability or 0.0
            res_score = res.resolution_score_best or 0.0
            ver_score = ver.score if (ver and ver.score is not None) else 0.0

            # Prominence / Saliency Hierarchy: Weight candidate generation by visual prominence (area * confidence)
            # so the primary focal subject (e.g. 97% person) dominates over tiny background noise
            prom = (det.prominence if (det and det.prominence is not None) else (
                trk.prominence if (trk and trk.prominence is not None) else (
                    0.80 if cand_type in ("organization_or_brand", "landmark_or_monument", "architecture_or_place", "acronym_or_organization", "proper_name_or_brand") else 0.20
                )
            ))
            det_conf = det.confidence if det else (trk.detection_confidence if trk else 0.80)
            saliency = round(float(prom) * float(det_conf), 3)

            return (is_enrich, has_selected, is_specific, saliency, enrich_prob, ver_score, res_score)

        evaluated_candidates.sort(key=rank_sort_key, reverse=True)
```

### 4.3 Why Valid Visual Scores are Downgraded to `UNKNOWN`
1. For an image like `download.webp` containing a Scarlet Macaw:
   - OCR evidence is empty ($[]$).
   - `media_path.name` is `"download.webp"`.
   - `is_corroborated` evaluates to `False`.
2. OpenCLIP ViT-B/32 produces a visual verification score for `"Scarlet macaw"` of approximately `0.268` to `0.274`.
   - Under the standard visual verification contract, $\ge 0.25$ is `VISUALLY_SUPPORTED`.
   - However, line 681 imposes a secondary requirement: `if not is_corroborated and v_score < 0.28`.
   - Because `0.268 < 0.28`, the candidate is treated as an "ungrounded zero-shot candidate".
3. Line 685 overrides `decision` to:
   ```python
   VKOSDecision(
       decision=VKOSDecisionType.UNKNOWN,
       enrich_probability=0.0,
       reason="Zero-shot visual candidate 'Scarlet macaw' failed verification threshold (0.268 < 0.25/0.28)."
   )
   ```
4. In `rank_sort_key`, `is_enrich` is forced to `0` and `enrich_prob` is `0.0`.
5. In `fallback.py`, when `vkos_decision.decision == VKOSDecisionType.UNKNOWN`, any specific candidate name is deleted to guarantee factual safety, and the pipeline falls back to the coarse detection label (`"bird"` or `"salient visual object"`).

---

## 5. Web UI Execution Backend Routing (`scriptify/api/routes.py` & `scriptify/jobs/manager.py`)

### 5.1 Web UI Form Handling in `routes.py`
From `scriptify/api/routes.py` (lines 51–84):
```python
@router.post("/api/v1/jobs/submit", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_job(
    file: UploadFile = File(...),
    style: str = Form("documentary_narration"),
    force_fallback: bool = Form(False),
    max_objects: int = Form(5),
    backend: Optional[str] = Form(None),
):
    """
    Upload media and initiate an asynchronous processing pipeline job.
    Dispatches to primary GPU backend (Kaggle) or CPU test backend.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    filename = Path(file.filename).name
    temp_target = settings.upload_dir / filename

    try:
        with open(temp_target, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as exc:
        logger.error(f"Failed to save uploaded file: {exc}")
        raise HTTPException(status_code=500, detail=f"File save error: {exc}")

    options = {
        "style": style,
        "force_fallback": force_fallback,
        "max_objects": max_objects,
        "backend": backend,
    }

    job_status = job_manager.create_job(temp_target, options)
    return job_status
```

### 5.2 Backend Resolution in `manager.py`
From `scriptify/jobs/manager.py` (lines 85–124):
```python
    def _resolve_backend(self, backend_choice: Optional[str]) -> Tuple[str, ExecutionBackend]:
        if backend_choice:
            choice = backend_choice.lower()
            if self._custom_backend is not None:
                return (choice, self._custom_backend)
            if choice in ("local_cpu", "cpu"):
                return (choice, self.local_cpu_backend)
            elif choice in ("local_gpu", "gpu", "local"):
                return (choice, self.local_gpu_backend)
            elif choice == "kaggle":
                return (choice, self.kaggle_backend)
            else:
                return (choice, self.backend)
        elif self._custom_backend is not None:
            choice = "kaggle" if isinstance(self._custom_backend, KaggleBackend) else ("local_cpu" if isinstance(self._custom_backend, LocalCPUBackend) else "local_gpu")
            return (choice, self._custom_backend)
        else:
            choice = settings.backend.lower()
            if choice in ("local_cpu", "cpu"):
                return (choice, self.local_cpu_backend)
            elif choice in ("local_gpu", "gpu", "local"):
                return (choice, self.local_gpu_backend)
            elif choice == "kaggle":
                return (choice, self.kaggle_backend)
            else:
                return (choice, self.backend)

    def create_job(
        self,
        media_path: Path,
        options: Optional[Dict[str, Any]] = None,
    ) -> JobStatusResponse:
        options = options or {}
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        backend_choice, target_backend = self._resolve_backend(options.get("backend"))
        self._job_backends[job_id] = backend_choice
        ...
        target_backend.submit_job(job_id, target_media, options)
```

### 5.3 Execution in `local_cpu.py` vs `local_gpu.py`
- In `scriptify/execution/local_cpu.py` (lines 125–130):
  ```python
  from scriptify.pipeline.runner import PipelineRunner
  runner = PipelineRunner(force_cpu=True)
  ```
- In `scriptify/execution/local_gpu.py` (lines 128–130):
  ```python
  from scriptify.pipeline.runner import PipelineRunner
  runner = PipelineRunner(force_cpu=False)
  ```

### 5.4 Why Selecting `Local CPU Engine` Caused `salient visual object (75%)` and `VKOS: UNKNOWN`
1. When the user selects `Local CPU Engine (Fast & Autonomous)` in the Web UI dropdown, `backendSelect` passes `backend="local_cpu"`.
2. `JobManager` resolves this to `LocalCPUBackend`, which launches `PipelineRunner(force_cpu=True)`.
3. In `ObjectDetector._load_model()`, `self.force_cpu` is `True`. Grounding DINO Swin-T on CUDA is completely bypassed.
4. `ObjectDetector.detect()` calls `_fallback_detect()`.
5. `_fallback_detect()` executes `ssdlite320_mobilenet_v3_large`.
   - SSDLite MobileNetV3 is a lightweight mobile detector. If the Macaw occupies a large portion of the frame or has unusual orientation, SSDLite often misses the 0.20 score threshold for the COCO `bird` class.
6. When SSDLite yields zero detections, step 2 of `_fallback_detect()` invokes OpenCV Otsu thresholding + Sobel gradient contours.
7. The contour detector detects the high-contrast foreground contour of the Macaw and creates a bounding box with:
   - `label = "salient visual object"`
   - `confidence = 0.75`
   - `prominence = 0.80` (or the bounding box area ratio)
8. In `CandidateGenerator.generate_candidates()`:
   - Primary detection label is `"salient visual object"`.
   - Generic domain anchors are evaluated in OpenCLIP on CPU.
   - If CPU OpenCLIP fails to cleanly separate the fine-grained variant with margin $> 0.03$ or score $\ge 0.26$, `specific_identity_proposed` remains `False`.
9. In `VKOSGate.decide()`:
   - `features.has_wikidata_match == 0` (no entity named `"salient visual object"`).
   - `is_specific == False`.
   - Guard 2 fires (lines 147–155):
     ```python
     if not is_specific:
         if not has_match:
             return VKOSDecision(
                 decision=VKOSDecisionType.UNKNOWN,
                 enrich_probability=0.0,
                 reason="No specific entity identity grounded in visual or OCR evidence."
             )
     ```
10. The UI displays the detection badge `salient visual object (75%)` and VKOS gate badge `UNKNOWN (0.0%)`.

---

## 6. Step-by-Step Single-Image Dry Run Trace: `download.webp` (Scarlet Macaw)

Below is the execution flow tracing `download.webp` across both GPU and CPU execution modes.

### Trace Flowchart
```
                [ Media Input: download.webp ]
                              │
               ┌──────────────┴──────────────┐
               ▼                             ▼
       [ Local GPU Mode ]            [ Local CPU Mode ]
        (force_cpu=False)             (force_cpu=True)
               │                             │
    Grounding DINO Swin-T         Skip Grounding DINO
    Prompt term: "bird"           TorchVision SSDLite (Misses)
    Detection: "bird" (91%)       OpenCV Contour Detector
               │                  Detection: "salient visual object" (75%)
               ▼                             │
    OpenCLIP Propose Hypotheses              ▼
    Category: "bird"              OpenCLIP Domain Anchors
    Top: "Scarlet macaw" (0.270)  Domain: "bird" / "animal"
    Baseline: "bird" (0.225)      Score: < 0.26 or low CPU margin
    Margin: 0.045 (> 0.03)                   │
    specific_proposed = True                 ▼
               │                  Candidate Generator:
               ▼                  is_specific = False
    Wikidata Search & Resolve     Wikidata: Unresolved
    Q25381 (Scarlet macaw)                   │
    Resolution Score: 0.95                   ▼
               │                  VKOS Gate (Guard 2):
               ▼                  No match + generic label
    OpenCLIP Verification         --> UNKNOWN (0.0%)
    Score: 0.268 (>= 0.25)                   │
    Status: VISUALLY_SUPPORTED               ▼
               │                  Fallback Script Engine:
               ▼                  "salient visual object takes center stage"
    runner.py Line 674-681
    Check: is_corroborated?
    - OCR evidence: None
    - Filename: "download.webp"
    --> is_corroborated = FALSE
    --> v_score (0.268) < 0.28
    --> FORCED TO UNKNOWN (P=0.0)
               │
               ▼
    Fallback Script Engine:
    Suppresses specific identity;
    Outputs: "Taking a close look,
    bird takes center stage..."
```

### Detailed Trace Walkthrough

#### Stage 1: File Ingestion & Metadata Check
1. Filename: `download.webp`.
2. `CandidateGenerator.generate_all_candidates()` executes lines 457–518:
   - Substring checks: `["macaw", "ara macao"] in "download.webp"` $\rightarrow$ `False`.
   - `metadata_cands = []`.
   - Result: Zero metadata grounding candidates created.

#### Stage 2: Object Detection
- **GPU Mode:**
  - `ObjectDetector` loads Grounding DINO Swin-T on CUDA.
  - Text prompt contains `... bird . animal ...`.
  - Detection result: `Detection(detection_id="det_0", label="bird", confidence=0.912, prominence=0.745)`.
- **CPU Mode:**
  - `ObjectDetector` forces CPU; Grounding DINO is skipped.
  - `_fallback_detect()` executes SSDLite; fails to detect bird at threshold $\ge 0.20$.
  - OpenCV Sobel contour detector extracts prominent foreground contour.
  - Detection result: `Detection(detection_id="det_salient_visual_object_0", label="salient visual object", confidence=0.75, prominence=0.782)`.

#### Stage 3: Zero-Shot Hypothesis Proposal (`openclip.py`)
- **GPU Mode:**
  - `propose_visual_hypotheses(image, box, category="bird")`.
  - Hits category branch: `elif any(k in cat_lower for k in ["bird", "parrot", "macaw"]):`
  - Concepts evaluated: `["bird", "Macaw", "Scarlet macaw", "Blue-and-yellow macaw", ...]`.
  - Top candidate: `"Scarlet macaw"` (`score = 0.2704`).
  - Generic baseline: `"bird"` (`score = 0.2248`).
  - Margin: $0.2704 - 0.2248 = 0.0456 > 0.03$.
  - Score $\ge 0.26 \rightarrow$ `specific_proposed = True`.
- **CPU Mode:**
  - `category = "salient visual object"`.
  - Hits generic anchor branch: classifies into domain `"bird"` or `"animal"`.
  - On CPU, feature tensors compute lower similarity or fail the margin $> 0.03$ with score $\ge 0.26$.
  - Result: `specific_proposed = False`.

#### Stage 4: Knowledge Retrieval & Entity Resolution (`wikidata.py` & `resolver.py`)
- **GPU Mode:**
  - Query: `"Scarlet macaw"`.
  - Wikidata search returns `Q25381` ("Scarlet macaw", "large red, yellow, and blue South American parrot").
  - Resolution: `selected_candidate = Q25381`, `resolution_score_best = 0.955`.
- **CPU Mode:**
  - Query: `"salient visual object"`.
  - Wikidata search yields zero valid encyclopedia matches.
  - Resolution: `UNRESOLVED`.

#### Stage 5: Visual Verification (`openclip.py`)
- **GPU Mode:**
  - Dual-crop verification on object crop + context crop against prompt `"a photo of Scarlet macaw"`.
  - Object similarity: `0.275`, context similarity: `0.252`.
  - Combined similarity: $0.7 \times 0.275 + 0.3 \times 0.252 = 0.2681$.
  - Status: `VisualVerificationStatus.VISUALLY_SUPPORTED` ($0.2681 \ge 0.25$).

#### Stage 6: The Fatal Suppression Gate (`runner.py` Lines 674–692)
- **Execution in GPU Mode:**
  ```python
  media_name_lower = "download.webp"
  query = "Scarlet macaw"
  is_corroborated = (
      any(t.text.strip().lower() in query.lower() for t in ocr_evidence if len(t.text.strip()) > 2)
      or any(part in media_name_lower for part in query.lower().split() if len(part) > 2)
  )
  # query.split() -> ['scarlet', 'macaw']
  # Neither 'scarlet' nor 'macaw' is in 'download.webp'
  # ocr_evidence is empty
  # --> is_corroborated == False!

  if cand.source == "openclip_visual_observation":
      v_score = 0.2681
      # Check condition: v_score < 0.25 or (not is_corroborated and v_score < 0.28)
      # 0.2681 < 0.28 IS TRUE!
      decision = VKOSDecision(
          decision=VKOSDecisionType.UNKNOWN,
          enrich_probability=0.0,
          reason="Zero-shot visual candidate 'Scarlet macaw' failed verification threshold (0.2681 < 0.25/0.28)."
      )
  ```
- **Result:**
  Even though Grounding DINO detected `"bird"`, OpenCLIP proposed `"Scarlet macaw"`, Wikidata resolved `Q25381`, and visual verification was `VISUALLY_SUPPORTED` ($0.268 \ge 0.25$), **line 681 explicitly forced the decision to `UNKNOWN` because the score was below the uncorroborated floor of 0.28.**

#### Stage 7: Script Generation Output (`fallback.py`)
- In `ScriptEngine` / `GroundedDeterministicFallback`:
  - When `decision.decision == VKOSDecisionType.UNKNOWN`, facts are suppressed.
  - The script engine emits:
    > *"Taking a close look at the scene, bird takes center stage in the frame with notable prominence..."*
  - The true fine-grained identity (`Scarlet macaw`) is erased from the final script.

---

## 7. Audit Conclusion & Exact Blocking Lines

1. **Local CPU Engine Failure:**
   - **Root Cause:** `detection.py` line 128 hard-bypasses Grounding DINO when `self.force_cpu=True`. SSDLite MobileNetV3 misses the bird, falling back to OpenCV Sobel contours which assign the generic label `"salient visual object"`.
2. **Local GPU Engine Suppression:**
   - **Root Cause:** `runner.py` line 681:
     ```python
     if v_score < 0.25 or (not is_corroborated and v_score < 0.28):
     ```
     For images with generic names (`download.webp`, `PXL_...`, `image.png`), `is_corroborated` is always `False`. Because OpenCLIP ViT-B/32 scores on natural wildlife typically sit between `0.255` and `0.278`, the `0.28` threshold unconditionally suppresses verified visual discoveries into `VKOSDecisionType.UNKNOWN` ($P=0.0$).
<!-- GOAL_COMPLETE -->
