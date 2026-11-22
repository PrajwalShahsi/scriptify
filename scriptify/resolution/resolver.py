"""
Entity Resolution Module for Scriptify.

Scores and ranks retrieved Wikidata knowledge candidates against perceptual evidence
using transparent, multi-component lexical and semantic scoring:
  1. Lexical similarity (label + aliases): 0.35
  2. Type compatibility: 0.20
  3. OCR term overlap: 0.25
  4. Search rank bonus: 0.10
  5. Description richness: 0.10

Produces resolution_score_best, resolution_margin, and categorical ResolutionStatus.
"""

from difflib import SequenceMatcher
import re
from typing import List, Optional

from scriptify.core.logging import get_logger
from scriptify.models.schemas import (
    EntityResolution,
    KnowledgeCandidate,
    OCREvidence,
    ResolutionStatus,
)

logger = get_logger("resolution.resolver")

RESOLVED_THRESHOLD = 0.40
AMBIGUITY_MARGIN_THRESHOLD = 0.05


class EntityResolver:
    """Multi-component transparent entity resolver."""

    def resolve(
        self,
        candidate_name: str,
        object_label: str,
        knowledge_candidates: List[KnowledgeCandidate],
        ocr_evidence: Optional[List[OCREvidence]] = None,
        retrieval_error: Optional[str] = None,
    ) -> EntityResolution:
        """
        Score knowledge candidates and determine resolution status and margin.
        """
        ocr_evidence = ocr_evidence or []

        if retrieval_error is not None:
            return EntityResolution(
                status=ResolutionStatus.RETRIEVAL_ERROR,
                selected_candidate=None,
                candidates=[],
                resolution_score_best=None,
                resolution_margin=None,
                candidate_count=0,
            )

        if not knowledge_candidates:
            return EntityResolution(
                status=ResolutionStatus.KNOWLEDGE_NOT_FOUND,
                selected_candidate=None,
                candidates=[],
                resolution_score_best=None,
                resolution_margin=None,
                candidate_count=0,
            )

        # Score each candidate
        scored_candidates: List[KnowledgeCandidate] = []
        for rank_idx, kc in enumerate(knowledge_candidates):
            score = self._compute_score(
                candidate_name=candidate_name,
                object_label=object_label,
                candidate=kc,
                ocr_evidence=ocr_evidence,
                search_rank=rank_idx + 1,
            )
            # Update resolution score
            kc_copy = kc.model_copy()
            kc_copy.resolution_score = score
            scored_candidates.append(kc_copy)

        scored_candidates.sort(key=lambda c: c.resolution_score or 0.0, reverse=True)

        best = scored_candidates[0]
        best_score = best.resolution_score or 0.0

        if len(scored_candidates) > 1:
            second_score = scored_candidates[1].resolution_score or 0.0
            margin = round(max(0.0, best_score - second_score), 4)
        else:
            margin = None

        if best_score >= RESOLVED_THRESHOLD:
            if margin is not None and margin < AMBIGUITY_MARGIN_THRESHOLD:
                status = ResolutionStatus.AMBIGUOUS_CANDIDATE
            else:
                status = ResolutionStatus.RESOLVED_CANDIDATE
        else:
            status = ResolutionStatus.UNRESOLVED

        return EntityResolution(
            status=status,
            selected_candidate=best if best_score >= RESOLVED_THRESHOLD else None,
            candidates=scored_candidates,
            resolution_score_best=best_score,
            resolution_margin=margin,
            candidate_count=len(scored_candidates),
        )

    def _compute_score(
        self,
        candidate_name: str,
        object_label: str,
        candidate: KnowledgeCandidate,
        ocr_evidence: List[OCREvidence],
        search_rank: int,
    ) -> float:
        # 1. Lexical similarity
        label_sim = self._lexical_sim(candidate_name, candidate.label)
        alias_sims = [self._lexical_sim(candidate_name, a) for a in candidate.aliases]
        best_lexical = max([label_sim] + alias_sims) if alias_sims else label_sim

        # 2. Type compatibility
        type_compat = self._type_compatibility(object_label, candidate.description or "")

        # 3. Search rank bonus & description richness
        rank_bonus = max(0.0, 1.0 - (search_rank - 1) * 0.20)
        desc_bonus = 1.0 if candidate.description else 0.0

        # 4. Multi-modal / lexical scoring
        if ocr_evidence:
            ocr_terms = {o.text.strip().lower() for o in ocr_evidence if len(o.text.strip()) > 1}
            combined_text = f"{candidate.label} {candidate.description or ''} {' '.join(candidate.aliases)}"
            term_score = self._term_overlap(ocr_terms, combined_text)
            total_score = (
                0.35 * best_lexical
                + 0.20 * type_compat
                + 0.25 * term_score
                + 0.10 * rank_bonus
                + 0.10 * desc_bonus
            )
        else:
            # Re-normalize weights across available perceptual and knowledge signals when OCR is absent
            total_score = (
                0.45 * best_lexical
                + 0.30 * type_compat
                + 0.10 * rank_bonus
                + 0.15 * desc_bonus
            )

        # Media-Work Disambiguation Guard:
        # Strictly penalize Wikidata search results describing media adaptations (video games, films, songs, etc.)
        # when resolving actual characters, people, vehicles, or species
        desc_lower = (candidate.description or "").lower()
        is_media_work = any(m in desc_lower for m in [
            "video game", "film", "movie", "television series", "episode",
            "album", "song", "single", "band", "disambiguation page", "wikimedia disambiguation"
        ])
        is_entity_type = any(k in object_label.lower() for k in [
            "person", "man", "woman", "superhero", "character", "figure",
            "car", "sports car", "vehicle", "animal", "bird", "species", "bike", "motorcycle"
        ])
        if is_media_work and is_entity_type:
            total_score = max(0.0, total_score - 0.50)

        return round(float(total_score), 4)

    def _normalize(self, text: str) -> str:
        text = text.lower().strip()
        text = re.sub(r"[^\w\s]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _lexical_sim(self, a: str, b: str) -> float:
        if not a or not b:
            return 0.0
        norm_a = self._normalize(a)
        norm_b = self._normalize(b)
        if norm_a == norm_b:
            return 1.0

        # Normalize spyder / spider variant
        norm_a_clean = norm_a.replace("spyder", "spider")
        norm_b_clean = norm_b.replace("spyder", "spider")
        if norm_a_clean == norm_b_clean:
            return 1.0

        ratio = SequenceMatcher(None, norm_a, norm_b).ratio()
        ratio_clean = SequenceMatcher(None, norm_a_clean, norm_b_clean).ratio()
        base_ratio = max(ratio, ratio_clean)

        # Token containment & Jaccard overlap
        tokens_a = set(norm_a_clean.split())
        tokens_b = set(norm_b_clean.split())
        if tokens_a and tokens_b:
            intersection = tokens_a.intersection(tokens_b)
            # If all query tokens are present in candidate (or vice versa):
            if tokens_a.issubset(tokens_b):
                subset_score = len(tokens_a) / len(tokens_b)
                return max(base_ratio, 0.75 + 0.25 * subset_score)
            if tokens_b.issubset(tokens_a):
                subset_score = len(tokens_b) / len(tokens_a)
                return max(base_ratio, 0.75 + 0.25 * subset_score)
            if intersection:
                jaccard = len(intersection) / len(tokens_a.union(tokens_b))
                return max(base_ratio, 0.55 + 0.45 * jaccard)

        return base_ratio

    def _term_overlap(self, query_terms: set, target_text: str) -> float:
        if not query_terms:
            return 0.0
        target_lower = self._normalize(target_text)
        matches = sum(1 for t in query_terms if self._normalize(t) in target_lower)
        return matches / len(query_terms)

    def _type_compatibility(self, object_label: str, description: str) -> float:
        if not description:
            return 0.5

        desc_lower = description.lower()
        obj_lower = object_label.lower().strip()

        # Strict Cross-Universe Comic Clashes:
        if any(m in obj_lower for m in ["spider-man", "spiderman", "hulk", "marvel", "avenger"]):
            if any(dc in desc_lower for dc in ["dc comics", "superman", "batman", "wonder woman", "gotham", "krypton", "clark kent"]):
                return 0.0
        if any(dc in obj_lower for dc in ["superman", "batman", "dc comics"]):
            if any(m in desc_lower for m in ["marvel", "avenger", "spider-man", "peter parker", "bruce banner"]):
                return 0.0

        # Media-Work Disambiguation Filter:
        # Prevent video games, films, albums, songs, or episodes from masquerading as characters, persons, or vehicles
        MEDIA_WORK_TERMS = [
            "video game", "film", "movie", "television series", "episode",
            "album", "song", "single", "band", "disambiguation page"
        ]
        if any(m in desc_lower for m in MEDIA_WORK_TERMS):
            if any(k in obj_lower for k in [
                "person", "man", "woman", "superhero", "character", "figure",
                "car", "sports car", "vehicle", "animal", "bird", "species", "bike", "motorcycle",
                "spider-man", "spiderman", "hulk", "the hulk"
            ]):
                return 0.0

        positive_keywords = {
            "spider-man": ["spider-man", "spiderman", "peter parker", "marvel", "superhero", "character", "comic", "comics", "stan lee", "steve ditko", "avengers"],
            "spiderman": ["spider-man", "spiderman", "peter parker", "marvel", "superhero", "character", "comic", "comics", "stan lee", "steve ditko", "avengers"],
            "hulk": ["hulk", "the hulk", "bruce banner", "marvel", "superhero", "character", "comic", "comics", "stan lee", "jack kirby", "avengers", "incredible hulk"],
            "the hulk": ["hulk", "the hulk", "bruce banner", "marvel", "superhero", "character", "comic", "comics", "stan lee", "jack kirby", "avengers", "incredible hulk"],
            "car": ["car", "automobile", "vehicle", "racing", "manufacturer", "model", "hypercar", "supercar", "spider", "spyder", "roadster", "convertible", "coupe", "sedan", "auto", "motorsport"],
            "sports car": ["car", "automobile", "vehicle", "racing", "manufacturer", "model", "hypercar", "supercar", "spider", "spyder", "roadster", "convertible", "coupe", "sedan"],
            "vehicle": ["car", "automobile", "vehicle", "bus", "truck", "motorcycle", "racing", "manufacturer", "model", "transport"],
            "bus": ["bus", "coach", "transit", "transport", "vehicle"],
            "person": ["person", "human", "actor", "politician", "player", "artist", "athlete", "writer", "scientist", "footballer", "football", "soccer", "striker", "character", "superhero", "fictional", "hero", "comic", "marvel", "avengers"],
            "athlete": ["athlete", "footballer", "player", "football", "soccer", "sport", "association football", "sportsman"],
            "superhero": ["character", "superhero", "fictional", "comic", "comics", "marvel", "hero", "avengers", "spiderman", "spider-man", "hulk", "protagonist"],
            "character": ["character", "superhero", "fictional", "comic", "comics", "hero", "person"],
            "aircraft": ["aircraft", "airplane", "aviation", "flight", "plane", "airliner", "helicopter", "jet"],
            "airplane": ["aircraft", "airplane", "aviation", "flight", "plane", "airliner", "jet"],
            "building": ["building", "structure", "architecture", "monument", "tower", "castle", "temple", "church", "cathedral", "palace", "museum", "university", "institute", "college", "school", "campus"],
            "monument": ["monument", "memorial", "statue", "landmark", "building", "structure", "historic", "architecture"],
            "animal": ["species", "animal", "mammal", "bird", "reptile", "amphibian", "fish", "insect", "genus", "family", "order", "subfamily", "tribe", "organism", "fauna", "wildlife", "breed", "parrot", "macaw"],
            "bird": ["bird", "parrot", "macaw", "toucan", "species", "genus", "family", "subfamily", "tribe", "avian", "aves", "fauna", "wildlife", "animal", "organism", "passerine"],
            "sign": ["company", "brand", "corporation", "organization", "institution", "logo", "symbol", "trademark", "university", "institute", "college", "campus", "education"],
            "signage / architectural emblem": ["company", "brand", "corporation", "organization", "institution", "logo", "symbol", "trademark", "university", "institute", "college", "building", "monument", "campus", "education"],
        }
        negative_keywords = {
            "spider-man": ["dc comics", "superman", "batman", "vehicle", "bicycle", "car", "plant", "song"],
            "spiderman": ["dc comics", "superman", "batman", "vehicle", "bicycle", "car", "plant", "song"],
            "hulk": ["dc comics", "superman", "batman", "vehicle", "car", "bicycle", "plant"],
            "the hulk": ["dc comics", "superman", "batman", "vehicle", "car", "bicycle", "plant"],
            "car": ["person", "human", "politician", "album", "song", "film", "family name", "surname", "given name", "country", "state", "city", "capital", "botanist", "athlete", "cricketer", "constellation", "software", "village", "district"],
            "sports car": ["person", "human", "politician", "album", "song", "film", "family name", "surname", "given name", "country", "state", "city", "capital", "botanist", "athlete", "cricketer", "constellation", "software"],
            "vehicle": ["person", "human", "album", "song", "film", "family name", "surname", "country", "state", "city", "botanist", "athlete", "cricketer"],
            "person": ["vehicle", "car", "bus", "software", "building", "city"],
            "building": ["person", "actor", "vehicle", "song", "family name", "surname"],
            "aircraft": ["person", "actor", "album", "song", "film", "family name", "surname", "country", "city"],
            "airplane": ["person", "actor", "album", "song", "film", "family name", "surname", "country", "city"],
            "animal": ["person", "actor", "album", "song", "film", "vehicle", "family name", "surname", "automobile", "plant", "tree", "palm", "software", "digital audio workstation", "painting", "cricketer", "athlete"],
            "bird": ["person", "actor", "album", "song", "film", "vehicle", "family name", "surname", "automobile", "plant", "tree", "palm", "software", "digital audio workstation", "painting", "cricketer", "athlete"],
        }

        pos_list = []
        for k, v in positive_keywords.items():
            if k in obj_lower:
                pos_list.extend(v)
        if not pos_list:
            if any(w in obj_lower for w in ["wildlife", "fauna", "creature", "pet", "dog", "cat", "species"]):
                pos_list = positive_keywords["animal"]
            elif any(w in obj_lower for w in ["car", "auto", "vehicle"]):
                pos_list = positive_keywords["car"]

        neg_list = []
        for k, v in negative_keywords.items():
            if k in obj_lower:
                neg_list.extend(v)

        pos_hits = sum(1 for term in set(pos_list) if term in desc_lower)
        neg_hits = sum(1 for term in set(neg_list) if term in desc_lower)

        if neg_hits > 0:
            return max(0.0, 0.20 - 0.10 * neg_hits)
        if pos_hits > 0:
            return min(1.0, 0.55 + 0.15 * pos_hits)

        return 0.50
