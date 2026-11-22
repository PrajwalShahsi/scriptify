"""
OpenCLIP Visual Verifier for Scriptify.

Performs dual-crop visual-semantic verification using OpenCLIP ViT-B/32:
  - Object crop: tight bounding box
  - Context crop: 15% margin expansion
  - Combined similarity: 0.7 * obj_sim + 0.3 * ctx_sim
  - Thresholds:
      >= 0.25: VISUALLY_SUPPORTED
      >= 0.18: VISUAL_VERIFICATION_UNCERTAIN
      <  0.18: VISUALLY_INCOMPATIBLE

Architectural Invariant:
If OpenCLIP model is unavailable, status is NOT_AVAILABLE and score is None.
Never fabricates synthetic verification scores.
"""

from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np
from PIL import Image

from scriptify.core.config import settings
from scriptify.core.logging import get_logger
from scriptify.models.schemas import (
    BoundingBox,
    KnowledgeCandidate,
    VisualVerification,
    VisualVerificationStatus,
)

logger = get_logger("verification.openclip")

CLIP_MODEL_NAME = "ViT-B-32"
CLIP_PRETRAINED = "laion2b_s34b_b79k"
SUPPORTED_THRESHOLD = 0.25
UNCERTAIN_THRESHOLD = 0.18


_SHARED_CLIP_MODELS = {}
_SHARED_TEXT_EMBEDDINGS = {}


def release_openclip_vram() -> None:
    """Release cached OpenCLIP models from GPU VRAM before VLM loading."""
    global _SHARED_CLIP_MODELS, _SHARED_TEXT_EMBEDDINGS
    for key in list(_SHARED_CLIP_MODELS.keys()):
        bundle = _SHARED_CLIP_MODELS.pop(key, None)
        if bundle is not None:
            model = bundle[0]
            try:
                model.to("cpu")
            except Exception:
                pass
            del model
            del bundle
    _SHARED_TEXT_EMBEDDINGS.clear()


class OpenCLIPVerifier:
    """Dual-crop visual verifier for candidate knowledge descriptions."""

    def __init__(self, force_cpu: bool = False):
        self.force_cpu = force_cpu
        self._model = None
        self._preprocess = None
        self._tokenizer = None
        self._initialized = False

    def release_vram(self) -> None:
        """Release instance and shared OpenCLIP GPU tensors for sequential VRAM handoff."""
        if self._model is not None:
            try:
                self._model.to("cpu")
            except Exception:
                pass
        self._model = None
        self._preprocess = None
        self._tokenizer = None
        self._initialized = False
        release_openclip_vram()

    def _load(self):
        if self._initialized and self._model is not None:
            return True

        try:
            import open_clip
            import torch

            device = "cpu" if self.force_cpu or not torch.cuda.is_available() else "cuda"

            global _SHARED_CLIP_MODELS
            if device in _SHARED_CLIP_MODELS:
                self._model, self._preprocess, self._tokenizer = _SHARED_CLIP_MODELS[device]
                self._device = device
                self._initialized = True
                return True
            
            # Check for local cached weights via centralized portable config
            local_weights_candidates = settings.paths.openclip_weights_candidates()
            local_weights = next((p for p in local_weights_candidates if p.exists()), None)
            pretrained = str(local_weights) if local_weights else CLIP_PRETRAINED

            model, _, preprocess = open_clip.create_model_and_transforms(
                CLIP_MODEL_NAME,
                pretrained=pretrained,
                device=device,
            )
            tokenizer = open_clip.get_tokenizer(CLIP_MODEL_NAME)
            model.eval()

            self._model = model
            self._preprocess = preprocess
            self._tokenizer = tokenizer
            self._device = device
            self._initialized = True
            _SHARED_CLIP_MODELS[device] = (model, preprocess, tokenizer)
            logger.info(f"OpenCLIP ViT-B/32 loaded on {device} (source: {pretrained})")
            return True
        except Exception as exc:
            logger.warning(f"OpenCLIP could not be initialized: {exc}")
            self._initialized = True
            return False

    def verify(
        self,
        image: Image.Image,
        box: Optional[BoundingBox],
        candidate: KnowledgeCandidate,
    ) -> VisualVerification:
        """
        Verify candidate against object and context crops using natural visual prompt templates.
        """
        if not self._load():
            return VisualVerification(
                status=VisualVerificationStatus.NOT_AVAILABLE,
                score=None,
                crop_similarity=None,
                context_similarity=None,
                threshold_used=SUPPORTED_THRESHOLD,
            )

        try:
            import torch

            w, h = image.size
            if box is not None:
                px1 = int(round(box.x1 * w))
                py1 = int(round(box.y1 * h))
                px2 = int(round(box.x2 * w))
                py2 = int(round(box.y2 * h))
            else:
                px1, py1, px2, py2 = 0, 0, w, h

            if px2 <= px1 or py2 <= py1:
                px1, py1, px2, py2 = 0, 0, w, h

            # Object crop
            obj_crop = image.crop((px1, py1, px2, py2))

            # Context crop (15% expanded)
            margin_x = (px2 - px1) * 0.15
            margin_y = (py2 - py1) * 0.15
            cx1 = max(0, int(px1 - margin_x))
            cy1 = max(0, int(py1 - margin_y))
            cx2 = min(w, int(px2 + margin_x))
            cy2 = min(h, int(py2 + margin_y))
            ctx_crop = image.crop((cx1, cy1, cx2, cy2))

            # Visual prompt templates
            candidate_label = candidate.label.strip()
            prompts = [
                f"a photo of {candidate_label}",
                candidate_label,
            ]
            if not any(candidate_label.lower().startswith(p) for p in ["the ", "a ", "an "]):
                prompts.append(f"a photo of a {candidate_label}")
            if candidate.description:
                short_desc = candidate.description.strip().split(".")[0][:60]
                prompts.append(f"a photo of {candidate_label}, {short_desc}")
                prompts.append(f"{candidate_label} — {short_desc}")

            with torch.no_grad():
                obj_input = self._preprocess(obj_crop).unsqueeze(0).to(self._device)
                ctx_input = self._preprocess(ctx_crop).unsqueeze(0).to(self._device)
                tokens = self._tokenizer(prompts).to(self._device)

                obj_feat = self._model.encode_image(obj_input)
                obj_feat = obj_feat / obj_feat.norm(dim=-1, keepdim=True)

                ctx_feat = self._model.encode_image(ctx_input)
                ctx_feat = ctx_feat / ctx_feat.norm(dim=-1, keepdim=True)

                text_feat = self._model.encode_text(tokens)
                text_feat = text_feat / text_feat.norm(dim=-1, keepdim=True)

                obj_sim = float((obj_feat @ text_feat.T).max().item())
                ctx_sim = float((ctx_feat @ text_feat.T).max().item())
                comb_sim = 0.7 * obj_sim + 0.3 * ctx_sim

            if comb_sim >= SUPPORTED_THRESHOLD:
                status = VisualVerificationStatus.VISUALLY_SUPPORTED
            elif comb_sim >= UNCERTAIN_THRESHOLD:
                status = VisualVerificationStatus.VISUAL_VERIFICATION_UNCERTAIN
            else:
                status = VisualVerificationStatus.VISUALLY_INCOMPATIBLE

            return VisualVerification(
                status=status,
                score=round(comb_sim, 4),
                crop_similarity=round(obj_sim, 4),
                context_similarity=round(ctx_sim, 4),
                threshold_used=SUPPORTED_THRESHOLD,
            )

        except Exception as exc:
            logger.error(f"Error during OpenCLIP verification: {exc}")
            return VisualVerification(
                status=VisualVerificationStatus.NOT_AVAILABLE,
                score=None,
                threshold_used=SUPPORTED_THRESHOLD,
            )

    def classify_coarse_label(
        self,
        image: Image.Image,
        box: Optional[BoundingBox] = None,
    ) -> Tuple[str, float]:
        """
        Classify an image crop into a recognizable coarse semantic label
        (e.g., 'macaw', 'bird', 'sports car', 'motorcycle', 'person', 'monument', 'temple', etc.)
        Returns ('salient visual object', score) if score < 0.19 or image crop is flat/blank.
        """
        if not self._load():
            return ("salient visual object", 0.0)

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

            # Contrast check: flat textures, solid colors, blank frames
            img_arr = np.array(crop.convert("L"))
            if float(np.std(img_arr)) < 8.0:
                return ("salient visual object", 0.0)

            crop_tensor = self._preprocess(crop).unsqueeze(0).to(self._device)
            with torch.no_grad():
                img_feat = self._model.encode_image(crop_tensor)
                img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)

            coarse_targets = [
                ("macaw", "a photo of a colorful macaw or parrot"),
                ("bird", "a photo of a bird"),
                ("suv", "a photo of a sport utility vehicle, suv, or large car"),
                ("sports car", "a photo of a low-slung sports car or supercar"),
                ("car", "a photo of a car or vehicle"),
                ("motorcycle", "a photo of a motorcycle, motorbike, or sportbike"),
                ("scooter", "a photo of a motor scooter or moped"),
                ("bicycle", "a photo of a bicycle or road bike"),
                ("person", "a photo of a person, athlete, or human"),
                ("dog", "a photo of a dog or puppy"),
                ("cat", "a photo of a cat or kitten"),
                ("wildlife", "a photo of a wild animal, tiger, lion, or elephant"),
                ("monument", "a photo of a landmark, monument, or statue"),
                ("temple", "a photo of a temple, shrine, or ancient architectural monument"),
                ("palace", "a photo of a palace, fort, or historic castle"),
                ("building", "a photo of a modern building or skyscraper"),
                ("mountain", "a photo of a mountain peak or valley"),
                ("beach", "a photo of a beach or ocean coast"),
                ("airplane", "a photo of an airplane or aircraft"),
                ("signage", "a photo of a logo, sign, or billboard"),
                ("room", "a photo of an indoor room, bedroom, or living room interior"),
                ("workspace", "a photo of a desk setup, home office, or computer workspace"),
                ("studio", "a photo of a creative studio or indoor recording setup"),
                ("kitchen", "a photo of a home kitchen or dining area"),
                ("sofa", "a photo of a sofa, couch, or lounge seating indoors"),
                ("desk", "a photo of an indoor desk, chair, or work table"),
                ("bookshelf", "a photo of a bookshelf or indoor shelving"),
                ("plant", "a photo of an indoor potted plant or houseplant"),
            ]

            tokens = self._tokenizer([p for _, p in coarse_targets]).to(self._device)
            with torch.no_grad():
                txt_feat = self._model.encode_text(tokens)
                txt_feat = txt_feat / txt_feat.norm(dim=-1, keepdim=True)
                sims = (img_feat @ txt_feat.T).squeeze(0).tolist()
                if isinstance(sims, float):
                    sims = [sims]

            best_idx = int(np.argmax(sims))
            best_score = float(sims[best_idx])
            best_label = coarse_targets[best_idx][0]

            if best_score < 0.19:
                return ("salient visual object", round(best_score, 4))

            return (best_label, round(best_score, 4))
        except Exception as exc:
            logger.warning(f"Coarse label classification error: {exc}")
            return ("salient visual object", 0.0)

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
                    ("indoor", "a photo of an indoor room, bedroom, living room, kitchen, or home interior"),
                    ("workspace", "a photo of an indoor desk setup, computer monitor, home office, or creator studio"),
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
                    "motorcycle", "bike", "bicycle", "scooter", "sportbike",
                    "Aprilia RS 457", "black and red Aprilia RS 457 sportbike", "Aprilia sportbike", "Kawasaki Ninja",
                    "Yamaha R15", "Yamaha YZF-R1", "Yamaha MT-15",
                    "Royal Enfield Continental GT 650", "Royal Enfield Interceptor 650",
                    "Royal Enfield Classic 350", "Royal Enfield Bullet 350", "Royal Enfield Himalayan", "Royal Enfield",
                    "Bajaj Pulsar", "Bajaj Pulsar NS200", "TVS Apache RR 310",
                    "KTM RC 390", "KTM Duke 390", "KTM Duke",
                    "Honda Dio scooter", "Honda Activa scooter", "Suzuki Access 125 scooter", "TVS NTorq scooter", "Vespa scooter",
                    "Indian auto-rickshaw", "Ducati Panigale", "BMW S1000RR", "Honda CBR",
                    "Harley-Davidson cruiser", "Triumph street triple", "cruiser motorcycle",
                    "adventure touring motorcycle", "commuter bike", "mountain bike",
                    "Ducati", "Harley-Davidson", "BMW Motorrad"
                ]
                prompts = [f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["car", "vehicle", "automobile", "racing", "sports car", "suv", "sedan", "hatchback"]):
                concepts = [
                    "car", "automobile", "sports car", "supercar", "sedan", "SUV", "hatchback", "vintage car",
                    "Toyota Fortuner", "white Toyota Fortuner SUV", "Toyota Innova Crysta", "Toyota Innova Hycross",
                    "Mahindra Thar", "Mahindra Scorpio-N", "Mahindra XUV700",
                    "Tata Safari", "Tata Harrier", "Hyundai Creta", "Kia Seltos",
                    "Maruti Suzuki Swift", "Volkswagen Polo", "Honda City",
                    "Ferrari 458 Spider", "Ferrari 488 Spider", "Ferrari SF90 Stradale", "Lamborghini Huracán",
                    "Lamborghini Aventador", "Porsche 911", "McLaren 720S", "Bugatti Chiron",
                    "Ford Mustang", "Chevrolet Corvette", "BMW M3", "Mercedes-AMG", "Audi R8",
                    "Toyota Supra", "Nissan GT-R", "Toyota",
                    "Ferrari", "Ferrari F8 Spider", "Ferrari Daytona SP3", "Ferrari Roma", "Ferrari Portofino",
                    "Ferrari California", "Ferrari 296 GTB", "Ferrari Testarossa", "Ferrari LaFerrari",
                    "Lamborghini", "Lamborghini Revuelto", "Porsche", "Porsche 918 Spyder", "Porsche Cayman",
                    "McLaren", "McLaren P1", "Bugatti", "Aston Martin", "Tesla", "Honda", "Nissan",
                    "BMW", "Mercedes-Benz", "Audi", "Maserati", "Rolls-Royce", "Bentley", "Koenigsegg", "Pagani"
                ]
                prompts = [f"a photo of a car" if c in ["car", "automobile"] else (f"a photo of a {c} sports car" if "car" not in c.lower() and "suv" not in c.lower() else f"a photo of a {c}") for c in concepts]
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
                    "Taj Mahal", "Mysore Palace", "Hampi Stone Chariot", "Vidhana Soudha",
                    "Gateway of India", "India Gate", "Qutub Minar", "Kedarnath Temple",
                    "Meenakshi Temple", "Brihadeeswarar Temple", "Eiffel Tower", "Colosseum",
                    "Statue of Liberty", "Burj Khalifa", "Big Ben", "Golden Gate Bridge",
                    "Pyramids of Giza", "ancient Hindu temple", "heritage palace", "historic fort",
                    "modern skyscraper", "suspension bridge", "stadium", "university campus",
                    "Empire State Building", "Sydney Opera House", "Parthenon", "Leaning Tower of Pisa",
                    "Cathedral", "Castle"
                ]
                prompts = [f"a photo of a building" if c in ["building", "city building"] else f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in ["nature", "mountain", "beach", "forest", "sunset", "ocean", "river", "sky", "landscape"]):
                concepts = [
                    "nature", "landscape",
                    "Western Ghats mountain peak", "misty mountain trail", "tropical waterfall",
                    "coastal beach sunset", "dense rainforest", "alpine valley", "desert dunes",
                    "urban night streetscape", "mountain peak", "coastal beach", "dense forest",
                    "sunset golden hour", "ocean waves", "river valley", "scenic mountains", "tropical beach"
                ]
                prompts = [f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in [
                "indoor", "room", "bedroom", "living room", "kitchen", "office", "workspace", "studio",
                "desk", "chair", "sofa", "couch", "bed", "table", "monitor", "tv", "lamp", "bookshelf",
                "plant", "window", "keyboard", "speaker", "laptop"
            ]):
                concepts = [
                    "room", "indoor room", "living room", "bedroom", "home office",
                    "workspace", "desk setup", "studio", "kitchen", "furniture"
                ]
                prompts = [f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["lifestyle", "food", "drink", "cafe", "workstation", "fitness", "sports"]):
                concepts = [
                    "street food", "café interior", "tech workstation", "fitness workout",
                    "running athlete", "gym workout", "coffee shop", "desk setup", "delicious food dish", "camera gear"
                ]
                prompts = [f"a photo of {c}" for c in concepts]
            elif any(k in cat_lower for k in ["bird", "parrot", "macaw"]):
                concepts = [
                    "bird",
                    "Scarlet macaw", "Blue-and-yellow macaw", "Hyacinth macaw", "Red-and-green macaw",
                    "Parrot", "Toucan", "Peacock", "Indian peafowl", "Kingfisher", "Bald eagle",
                    "Peregrine falcon", "Flamingo", "Hornbill", "Barn owl", "Swan", "Penguin",
                    "Golden eagle", "Hummingbird", "Mute swan", "Pelican", "Cockatoo"
                ]
                prompts = [f"a photo of a bird" if c == "bird" else f"a photo of a {c}" for c in concepts]
            elif any(k in cat_lower for k in ["animal", "mammal", "wildlife", "dog", "cat", "species"]):
                concepts = [
                    "animal", "dog", "cat",
                    "Bengal tiger", "Asiatic lion", "Indian elephant", "Leopard", "Cheetah",
                    "Giant panda", "Red panda", "Golden retriever", "German shepherd", "Siberian husky",
                    "Labrador retriever", "Rottweiler", "Beagle", "Persian cat", "Siamese cat", "Maine coon",
                    "Scarlet macaw", "Blue-and-yellow macaw", "Parrot", "Toucan", "Peacock",
                    "Lion", "Tiger", "Jaguar", "Elephant", "Giraffe", "Zebra", "Koala", "Kangaroo",
                    "Polar bear", "Grizzly bear", "Wolf", "Red fox", "Deer", "Horse", "Camel", "Dolphin",
                    "Whale", "Sea turtle", "Bald eagle", "Barn owl"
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
                    "Aprilia": ["Aprilia RS 457", "black and red Aprilia RS 457 sportbike", "Aprilia RSV4", "Aprilia Tuono"],
                    "Aprilia sportbike": ["Aprilia RS 457", "black and red Aprilia RS 457 sportbike", "Aprilia RSV4"],
                    "Aprilia RS 457": ["Aprilia RS 457", "black and red Aprilia RS 457 sportbike", "Aprilia RSV4"],
                    "Kawasaki Ninja": ["Kawasaki Ninja", "Kawasaki Ninja ZX-10R", "Kawasaki Z900"],
                    "Yamaha R15": ["Yamaha R15", "Yamaha YZF-R1", "Yamaha MT-15"],
                    "KTM Duke": ["KTM Duke", "KTM RC 390", "KTM 390 Adventure"],
                    "Royal Enfield": [
                        "Royal Enfield Continental GT 650", "Royal Enfield Interceptor 650",
                        "Royal Enfield Classic 350", "Royal Enfield Bullet 350", "Royal Enfield Himalayan"
                    ],
                    "Royal Enfield Classic": ["Royal Enfield Classic 350", "Royal Enfield Bullet 350", "Royal Enfield Classic"],
                    "Royal Enfield Interceptor": ["Royal Enfield Continental GT 650", "Royal Enfield Interceptor 650"],
                    "Bajaj Pulsar": ["Bajaj Pulsar", "Bajaj Pulsar NS200", "Bajaj Pulsar 220F", "Bajaj Pulsar RS200"],
                    "Honda Dio scooter": ["Honda Dio scooter", "Honda Activa scooter", "Suzuki Access 125 scooter", "TVS NTorq scooter"],
                    "scooter": ["Honda Dio scooter", "Honda Activa scooter", "Suzuki Access 125 scooter", "TVS NTorq scooter", "Vespa scooter"],
                    "Toyota": ["Toyota Fortuner", "white Toyota Fortuner SUV", "Toyota Innova Crysta", "Toyota Hilux", "Toyota Supra"],
                    "Toyota Fortuner": ["Toyota Fortuner", "white Toyota Fortuner SUV", "Toyota Fortuner Legender"],
                    "Mahindra Thar": ["Mahindra Thar", "Mahindra Scorpio-N", "Mahindra XUV700"],
                    "Tata Safari": ["Tata Safari", "Tata Harrier", "Tata Nexon"],
                    "Taj Mahal": ["Taj Mahal", "Mysore Palace", "Hampi Stone Chariot", "Vidhana Soudha"],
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


# Canonical alias matching specification
ClipVisualVerifier = OpenCLIPVerifier


