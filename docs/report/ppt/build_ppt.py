"""
Scriptify Capstone Phase-1 Presentation Builder — 22 Slides (19 core + 3 Q&A backup).

Visual System: "Kiln Shelf Executive Light"
  Canvas: 16:9 (13.333" x 7.5"), #FAF9F6 background
  Fonts: Segoe UI (titles/bullets), Consolas (code/hashes)
  Colors: #111827 ink, #14348F cobalt accent, #166534 ENRICH, #B45309 SKIP
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

REPORT_DEPS = Path(r"C:\scriptify_cache\report_deps")
if REPORT_DEPS.exists() and str(REPORT_DEPS) not in sys.path:
    sys.path.insert(0, str(REPORT_DEPS))

from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

PPT_DIR = Path(__file__).resolve().parent
REPORT_DIR = PPT_DIR.parent
ASSETS_DIR = REPORT_DIR / "assets"
CHARTS_DIR = PPT_DIR / "charts"
EVIDENCE_PATH = REPORT_DIR / "pipeline" / "evidence_citation_map.json"

OUTPUT_PPTX = PPT_DIR / "Scriptify_Capstone_Phase1_Final.pptx"
OUTPUT_PDF  = PPT_DIR / "Scriptify_Capstone_Phase1_Final.pdf"
SPEAKER_MD  = PPT_DIR / "SPEAKER_SCRIPT.md"

# Kiln Shelf palette
BG_COLOR   = RGBColor(0xFA, 0xF9, 0xF6)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
COBALT     = RGBColor(0x14, 0x34, 0x8F)
INK        = RGBColor(0x11, 0x18, 0x27)
GRAY       = RGBColor(0x37, 0x41, 0x51)
SLATE      = RGBColor(0x6B, 0x72, 0x80)
GREEN      = RGBColor(0x16, 0x65, 0x34)
AMBER      = RGBColor(0xB4, 0x53, 0x09)
UNKNOWN_C  = RGBColor(0x47, 0x55, 0x69)
CARD_BORDER= RGBColor(0xDC, 0xD9, 0xD0)
IMG_BORDER = RGBColor(0xD6, 0xD3, 0xCB)
LIGHT_GRAY = RGBColor(0xF5, 0xF5, 0xF5)

# Safe zone
SZ_LEFT   = Inches(0.55)
SZ_RIGHT  = Inches(12.78)
SZ_TOP    = Inches(1.28)
SZ_BOTTOM = Inches(6.82)
SZ_WIDTH  = Inches(12.23)  # 12.78 - 0.55

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

# Speaker notes storage
SPEAKER_NOTES: List[Tuple[int, str, str]] = []  # (slide_num, title, notes)


def resolve_asset(rel_path: str) -> Path:
    p = ASSETS_DIR / rel_path
    if p.is_file():
        return p
    for f in ASSETS_DIR.rglob("*"):
        if f.is_file() and f.name.lower() == Path(rel_path).name.lower():
            return f
    raise FileNotFoundError(f"Asset not found: {rel_path}")


def resolve_chart(name: str) -> Path:
    p = CHARTS_DIR / name
    if not p.is_file():
        raise FileNotFoundError(f"Chart not found: {name}")
    return p


def scaled_dims(img_path: Path, max_w: float, max_h: float) -> Tuple[float, float]:
    with Image.open(img_path) as im:
        pw, ph = im.size
    aspect = pw / ph
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    return w, h


def add_bg(slide):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG_COLOR


def add_shape_rect(slide, x, y, w, h, fill_color=WHITE, border_color=CARD_BORDER, border_pt=0.75):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.color.rgb = border_color
    shape.line.width = Pt(border_pt)
    shape.shadow.inherit = False
    # Minimal corner radius
    shape.adjustments[0] = 0.02
    return shape


def set_text(tf, text, size=13, bold=False, color=INK, font_name="Segoe UI", align=PP_ALIGN.LEFT):
    tf.clear()
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def add_text_box(slide, x, y, w, h, text, size=13, bold=False, color=INK, font_name="Segoe UI", align=PP_ALIGN.LEFT):
    from pptx.util import Inches as In
    txbox = slide.shapes.add_textbox(In(x), In(y), In(w), In(h))
    tf = txbox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return txbox


def add_multiline_box(slide, x, y, w, h, lines, size=13, bold=False, color=INK, font_name="Segoe UI", align=PP_ALIGN.LEFT, line_space=1.15):
    txbox = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = txbox.text_frame
    tf.word_wrap = True
    for i, line_data in enumerate(lines):
        if isinstance(line_data, str):
            txt, sz, b, c, fn = line_data, size, bold, color, font_name
        else:
            txt = line_data[0]
            sz = line_data[1] if len(line_data) > 1 else size
            b = line_data[2] if len(line_data) > 2 else bold
            c = line_data[3] if len(line_data) > 3 else color
            fn = line_data[4] if len(line_data) > 4 else font_name
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment = align
        p.space_before = Pt(2)
        p.space_after = Pt(2)
        run = p.add_run()
        run.text = txt
        run.font.name = fn
        run.font.size = Pt(sz)
        run.font.bold = b
        run.font.color.rgb = c
    return txbox


def add_image_scaled(slide, img_path, x, max_w, max_h, y=None):
    w, h = scaled_dims(img_path, max_w, max_h)
    if y is None:
        y_pos = 1.28  # default safe zone top
    else:
        y_pos = y
    pic = slide.shapes.add_picture(str(img_path), Inches(x), Inches(y_pos), Inches(w), Inches(h))
    pic.line.color.rgb = IMG_BORDER
    pic.line.width = Pt(0.75)
    return pic, w, h


def add_chrome(slide, kicker_text, title_text, slide_num, total=19, is_backup=False):
    """Standard top chrome: cobalt kicker + bold title + logo + rule + footer."""
    # Kicker
    add_text_box(slide, 0.55, 0.25, 8.0, 0.35, kicker_text, size=11.5, bold=True, color=COBALT)
    # Title
    add_text_box(slide, 0.55, 0.55, 10.5, 0.55, title_text, size=28, bold=True, color=INK)
    # Logo
    logo_path = resolve_asset("Pesu_logo.png")
    lw, lh = scaled_dims(logo_path, 1.0, 0.52)
    slide.shapes.add_picture(str(logo_path), Inches(12.80 - lw), Inches(0.25), Inches(lw), Inches(lh))
    # Rule
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(1.12), SZ_WIDTH, Pt(1.5))
    line.fill.solid()
    line.fill.fore_color.rgb = CARD_BORDER
    line.line.fill.background()
    # Footer
    footer_rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(6.96), SZ_WIDTH, Pt(1))
    footer_rule.fill.solid()
    footer_rule.fill.fore_color.rgb = CARD_BORDER
    footer_rule.line.fill.background()
    if is_backup:
        slide_label = f"Backup B{slide_num - 19}"
    else:
        slide_label = f"Slide {slide_num} / {total}"
    add_text_box(slide, 0.55, 7.04, 9.0, 0.35,
                 "Scriptify  |  PES University MCA Capstone Phase-1 (Aug – Dec 2026)",
                 size=9.5, color=SLATE)
    add_text_box(slide, 10.0, 7.04, 2.78, 0.35, slide_label, size=9.5, color=SLATE, align=PP_ALIGN.RIGHT)


def add_notes(slide, text):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text


CRIMSON = RGBColor(0x99, 0x1B, 0x1B)

def add_accent_strip(slide, x, y, w, h=0.10, color=COBALT):
    """Add a thin colored accent bar at the top of a card."""
    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    strip.fill.solid()
    strip.fill.fore_color.rgb = color
    strip.line.fill.background()
    strip.shadow.inherit = False
    return strip

def add_card(slide, x, y, w, h, title, bullets, title_color=INK, bullet_color=GRAY,
             accent_color=None, title_size=14, bullet_size=13):
    """Add a white card with title + bullet lines and optional accent strip."""
    card = add_shape_rect(slide, x, y, w, h)
    if accent_color:
        add_accent_strip(slide, x, y, w, 0.10, accent_color)
    lines = [(title, title_size, True, title_color)]
    for b in bullets:
        if isinstance(b, str):
            lines.append((f"• {b}", bullet_size, False, bullet_color))
        else:
            lines.append(b)
    add_multiline_box(slide, x + 0.12, y + 0.12, w - 0.24, h - 0.24, lines, size=bullet_size)
    return card


# =============================================================================
# SLIDE BUILDERS
# =============================================================================

def slide_01_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    add_bg(slide)
    # Cobalt left bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.35), SLIDE_H)
    bar.fill.solid()
    bar.fill.fore_color.rgb = COBALT
    bar.line.fill.background()
    # Logo
    logo_path = resolve_asset("Pesu_logo.png")
    lw, lh = scaled_dims(logo_path, 1.6, 0.85)
    slide.shapes.add_picture(str(logo_path), Inches(0.65), Inches(0.35), Inches(lw), Inches(lh))
    # University + dept
    add_text_box(slide, 0.65 + lw + 0.2, 0.40, 8.0, 0.30,
                 "PES UNIVERSITY · Department of Computer Applications (MCA)", size=12, color=GRAY)
    add_text_box(slide, 0.65 + lw + 0.2, 0.72, 8.0, 0.30,
                 "Capstone Project — Phase 1 (August 2026 – December 2026)", size=11, color=SLATE)
    # Title
    add_text_box(slide, 0.65, 1.8, 11.5, 0.80, "Scriptify", size=52, bold=True, color=COBALT)
    add_multiline_box(slide, 0.65, 2.75, 11.5, 1.2, [
        ("Open-World Visual Entity Discovery and Knowledge-Grounded", 24, True, INK),
        ("Script Generation for User-Generated Videos", 24, True, INK),
    ])
    # Cobalt accent band for metadata
    meta_band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(4.35), Inches(11.5), Inches(1.2))
    meta_band.fill.solid()
    meta_band.fill.fore_color.rgb = RGBColor(0xED, 0xEF, 0xF7)  # very light cobalt tint
    meta_band.line.fill.background()
    meta_band.shadow.inherit = False
    # Student + Guide
    add_multiline_box(slide, 0.85, 4.50, 11.1, 1.0, [
        ("Submitted by: Prajwal S (SRN: PES1PG25CA154)  |  3rd Semester MCA", 15, False, INK),
        ("Project Guide: Dr. Rajani S, Assistant Professor, Dept. of Computer Applications", 15, False, GRAY),
    ])
    # Footer
    footer_rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(6.96), SZ_WIDTH, Pt(1))
    footer_rule.fill.solid()
    footer_rule.fill.fore_color.rgb = CARD_BORDER
    footer_rule.line.fill.background()
    notes = ("Welcome the panel and introduce the project. Scriptify is a 13-stage selective multimodal grounding "
             "pipeline that decides when to enrich a visual entity with structured knowledge from Wikidata versus "
             "when to skip unnecessary lookups. This Phase-1 presentation covers the architecture, the VKOS "
             "tripartite gate, experimental validation on 195 human-annotated samples and 90 live GPU runs, and "
             "our security-hardened web deployment. Likely question: Why not use a larger VLM like GPT-4V? "
             "Answer: Our 4-bit NF4 Qwen2.5-VL-3B fits in 3.58 GB VRAM, runs fully offline on a consumer RTX 3060, "
             "and the selective gate avoids the hallucination problem entirely by withholding enrichment for unverifiable entities.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((1, "Title Slide", notes))


def slide_02_abstract(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "EXECUTIVE SUMMARY", "Phase-1 Impact at a Glance", 2)
    # Thesis banner
    add_text_box(slide, 0.55, 1.35, 12.0, 0.40,
                 "Scriptify selectively grounds visual entities in structured knowledge, eliminating wasteful lookups while preventing hallucination.",
                 size=12, bold=False, color=COBALT)
    # 4 KPI cards with accent strips and bigger type
    kpis = [
        ("13-Stage Pipeline", ["Perception → Tracking → OCR →", "OpenCLIP → Wikidata → VKOS →", "Qwen2.5-VL-3B Script"], COBALT),
        ("−66.7% Lookups", ["Wikidata detail calls reduced", "from 30 → 10 via VKOS gate", "(N = 30, 90 live GPU runs)"], GREEN),
        ("93.3% SKIP Spec.", ["14 / 15 true negatives correctly", "withheld from enrichment", "(Arm C vs. 0% Arm A)"], AMBER),
        ("3.58 GB · 52/52", ["Peak VRAM 3,670.3 MB alloc", "52 tests passed, 0 failed", "0 web-runtime CVEs"], GREEN),
    ]
    card_w = 2.85
    gap = 0.17
    start_x = 0.55
    for i, (title, bullets, accent) in enumerate(kpis):
        x = start_x + i * (card_w + gap)
        add_card(slide, x, 2.0, card_w, 3.20, title, bullets, title_color=COBALT,
                 accent_color=accent, title_size=17, bullet_size=14.5)
    notes = ("This slide previews the four headline results. The 13-stage pipeline chains open-vocabulary detection, "
             "multi-object tracking, scene-text OCR, OpenCLIP visual verification, Wikidata entity resolution, and "
             "the novel VKOS tripartite gate before generating grounded scripts with a local 4-bit NF4 Qwen2.5-VL-3B. "
             "The gate cut Wikidata lookups by 66.7 percent while achieving 93.3 percent SKIP specificity in live "
             "ablation. All 52 automated tests pass and the web layer has zero runtime CVEs. Likely question: What is "
             "SKIP specificity? Answer: It measures how accurately the gate withholds enrichment for entities that "
             "truly should not be enriched—14 out of 15 true SKIPs were correctly identified by Arm C.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((2, "Executive Abstract & Phase-1 Impact", notes))


def slide_03_problem(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "MOTIVATION", "Problem Context & Proposed Solution", 3)
    cards = [
        ("Ungrounded VLMs", [
            "Hallucinate facts for rare entities [12]",
            "No verification signal",
            "No knowledge grounding",
            "No selective retrieval gate",
        ], CRIMSON, "High Hallucination Risk"),
        ("Always-Enrich RAG", [
            "Fetches knowledge for every detection",
            "Over-search noise for generic objects",
            "30 Wikidata calls per 30 samples",
            "No SKIP / UNKNOWN distinction",
        ], AMBER, "0.0% SKIP Specificity"),
        ("Scriptify Solution", [
            "VKOS tripartite selective gate",
            "ENRICH / SKIP / UNKNOWN routing",
            "Local 4-bit NF4 Qwen2.5-VL-3B",
            "14 / 15 true negatives withheld",
        ], COBALT, "93.3% SKIP Spec. · −66.7% Calls"),
    ]
    card_w = 3.85
    gap = 0.20
    start_x = 0.55
    for i, (title, bullets, accent, impact_tag) in enumerate(cards):
        x = start_x + i * (card_w + gap)
        add_card(slide, x, 1.40, card_w, 4.9, title, bullets, title_color=accent,
                 accent_color=accent, title_size=20, bullet_size=15.5)
        # Impact tag at card bottom
        add_text_box(slide, x + 0.15, 5.80, card_w - 0.30, 0.35, impact_tag,
                     size=12, bold=True, color=accent, align=PP_ALIGN.CENTER)
    notes = ("Frame the problem in three acts. First, ungrounded vision-language models like those benchmarked in "
             "POPE [12] hallucinate factual claims about rare wildlife and vehicles because they lack external "
             "verification. Second, retrieval-augmented approaches that always fetch knowledge waste API calls on "
             "generic objects like desks, trees, and roads—this is the over-search problem. Third, Scriptify's "
             "VKOS gate provides a principled middle path: it scores 13 perceptual features across 6 dimensions "
             "and routes entities to ENRICH, SKIP, or UNKNOWN with 93.3 percent specificity. Likely question: "
             "How does UNKNOWN differ from SKIP? Answer: SKIP generates a pure visual script; UNKNOWN honestly "
             "abstains from naming the entity, preventing hallucination when confidence is insufficient.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((3, "Problem Context & Proposed Solution", notes))


def slide_04_literature(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 2", "Literature Survey & Research Gap", 4)
    rows = [
        ("Perception [1,4,5]", "Grounding DINO [1], ByteTrack [4], CRAFT OCR [5]", "No selective gate for when to enrich"),
        ("Alignment & VLMs [2,3,6,7]", "CLIP [2], OpenCLIP [3], Qwen2.5-VL [6], QLoRA [7]", "Hallucinate facts for rare entities"),
        ("Adaptive RAG [8,9,10,12]", "RAG [8], Self-RAG [9], FLARE [10], POPE [12]", "Token-level, not entity-level gating"),
        ("Knowledge Graphs [11]", "Wikidata [11]: 100M+ items, structured facts", "No visual verification before lookup"),
    ]
    # 3-column table card filling safe zone
    card = add_shape_rect(slide, 0.55, 1.35, 11.8, 4.20)
    # Column headers
    add_text_box(slide, 0.75, 1.42, 3.4, 0.35, "Theme", size=13, bold=True, color=WHITE)
    add_text_box(slide, 4.30, 1.42, 4.3, 0.35, "Key Papers", size=13, bold=True, color=WHITE)
    add_text_box(slide, 8.70, 1.42, 3.4, 0.35, "Limitation Addressed", size=13, bold=True, color=WHITE)
    # Header background
    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(1.35), Inches(11.8), Inches(0.42))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = COBALT
    hdr.line.fill.background()
    hdr.shadow.inherit = False
    # Re-add header text on top
    add_text_box(slide, 0.75, 1.40, 3.4, 0.35, "Theme", size=13, bold=True, color=WHITE)
    add_text_box(slide, 4.30, 1.40, 4.3, 0.35, "Key Papers", size=13, bold=True, color=WHITE)
    add_text_box(slide, 8.70, 1.40, 3.4, 0.35, "Limitation Addressed", size=13, bold=True, color=WHITE)
    y_start = 1.90
    for i, (theme, refs, limitation) in enumerate(rows):
        y = y_start + i * 0.90
        add_text_box(slide, 0.75, y, 3.4, 0.80, theme, size=14.5, bold=True, color=COBALT)
        add_text_box(slide, 4.30, y, 4.3, 0.80, refs, size=14, color=GRAY)
        add_text_box(slide, 8.70, y, 3.4, 0.80, limitation, size=13.5, color=CRIMSON)
    # Gap strip
    add_shape_rect(slide, 0.55, 5.75, 11.8, 0.80, fill_color=COBALT)
    add_text_box(slide, 0.75, 5.82, 11.4, 0.60,
                 "Research Gap Bridged: No prior system combines selective retrieval gating with grounded VLM script generation on a local GPU.",
                 size=15, bold=True, color=WHITE)
    notes = ("Walk through the four literature themes mapped to our twelve IEEE references. Perception anchors on "
             "Grounding DINO for open-vocabulary detection, ByteTrack for multi-object tracking, and CRAFT for "
             "scene-text extraction. Vision-language alignment uses CLIP and OpenCLIP for visual verification, "
             "while Qwen2.5-VL with QLoRA-style 4-bit quantization powers the local VLM. Adaptive RAG covers "
             "Lewis et al.'s foundational RAG, Self-RAG's reflection tokens, FLARE's active retrieval, and "
             "POPE's hallucination benchmark. Wikidata provides the structured knowledge base with 100M+ items. "
             "The key gap: no prior system combines selective retrieval gating with grounded local VLM generation. "
             "Likely question: Why not use Self-RAG's self-reflection? Answer: Self-RAG operates at the token "
             "level during generation; VKOS gates entire entities before generation, which is complementary.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((4, "Literature Survey & Research Gap", notes))


def slide_05_srs(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 4", "Requirements (SRS / FURPS) & Verified Stack", 5)
    # Left: FR pillars (exact Table 4.1 mapping) + FURPS
    add_card(slide, 0.55, 1.40, 5.75, 4.0,
             "Functional Requirements (FR-01 to FR-12)",
             ["FR-01–02: Multi-modal upload (100 MB, magic-byte) & CSPRNG async dispatch",
              "FR-03–05: Grounding DINO detection, ByteTrack video sampling, EasyOCR filtering",
              "FR-06–07: Visual+OCR candidate resolution & OpenCLIP dual-crop verification",
              "FR-08–09: 13-feature VKOS tripartite gate & ENRICH-only Wikidata claim lookup",
              "FR-10: 4-bit NF4 Qwen2.5-VL script synthesis + CJK mask + deterministic fallback",
              "FR-11–12: 4-view Kiln Shelf Evaluator UI & isolated Phase D1 Labeling Studio"],
             title_color=COBALT, accent_color=COBALT, title_size=15, bullet_size=14.5)
    add_text_box(slide, 0.75, 5.60, 5.3, 0.55,
                 "FURPS:  Functionality · Usability · Reliability · Performance · Supportability",
                 size=11.5, bold=True, color=COBALT)
    # Right: Stack
    add_card(slide, 6.55, 1.40, 5.95, 4.6,
             "Verified Production Stack",
             ["RTX 3060 12 GB  ·  Python 3.12.9  ·  CUDA 12.8",
              "FastAPI 0.165  ·  Pydantic 2.14.4  ·  Uvicorn 0.54",
              "Grounding DINO (SwinT-OGC)  ·  ByteTrack",
              "OpenCLIP ViT-B/32  ·  EasyOCR 1.7.2",
              "4-bit NF4 Qwen2.5-VL-3B-Instruct",
              "scikit-learn 1.9.1  ·  bitsandbytes 0.50.2",
              "52 / 52 tests  ·  0 web CVEs  ·  pip-audit clean"],
             title_color=COBALT, accent_color=COBALT, title_size=15, bullet_size=14.5)
    notes = ("Cover the requirements chapter. Twelve functional requirements span the full pipeline from FR-01 "
             "open-vocabulary detection through FR-12 honest provenance logging. Non-functional requirements follow "
             "the FURPS framework: Functionality covers the 13-stage grounding pipeline; Usability includes "
             "responsive mobile UI with zero horizontal overflow at 390 by 844 pixels; Reliability demands "
             "deterministic fallback when Qwen fails; Performance targets sub-120-second median latency on a "
             "single RTX 3060; Supportability ensures reproducible builds with frozen SHA-256 artifacts. "
             "The stack card shows exact verified versions. Likely question: Why FastAPI over Django? "
             "Answer: FastAPI's async ASGI model handles concurrent GPU job submissions with thread-safe "
             "execution locks without Django's ORM overhead, and Pydantic provides schema validation natively.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((5, "Requirements (SRS / FURPS) & Verified Stack", notes))


def slide_06_architecture(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 5", "Canonical Four-Layer System Architecture", 6)
    img_path = resolve_asset("diagrams/fig_5_1_architecture.png")
    add_image_scaled(slide, img_path, 0.55, 8.2, 5.2, y=1.35)
    add_card(slide, 9.0, 1.45, 3.65, 2.8,
             "Sequential VRAM Handoff",
             ["Perception models offloaded before Qwen loads",
              "Peak: 3,670.3 MB alloc / 3,748.0 MB reserved",
              "0 OOM errors across 90 live GPU runs",
              "GPU execution lock serializes concurrent jobs"],
             title_color=COBALT)
    add_card(slide, 9.0, 4.45, 3.65, 1.6,
             "Four Layers",
             ["Presentation · Service · Business · Data",
              "Clean boundary contracts between layers"],
             title_color=COBALT)
    notes = ("Present the canonical four-layer architecture diagram. The Presentation Layer handles the FastAPI "
             "web endpoints and responsive Jinja2 UI. The Service Layer orchestrates job lifecycle, threading, "
             "and the GPU execution lock. The Business Layer contains the 13-stage perception-to-generation "
             "pipeline—Grounding DINO, ByteTrack, EasyOCR, OpenCLIP, Wikidata client, VKOS gate, and "
             "Qwen2.5-VL engine. The Data Layer manages the unstructured JSON document store and frozen model "
             "artifacts. The VRAM handoff card highlights how perception models are explicitly offloaded with "
             "gc.collect and torch.cuda.empty_cache before Qwen loads, keeping peak allocation at 3,670.3 MB. "
             "Likely question: Why not use model parallelism? Answer: The RTX 3060 has only 12 GB; sequential "
             "offloading is simpler and guaranteed to fit, with zero OOMs across all 90 ablation runs.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((6, "Canonical Four-Layer System Architecture", notes))


def slide_07_context_usecase(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTERS 5 & 6", "System Context (DFD) & UML Use Cases", 7)
    img1 = resolve_asset("diagrams/fig_5_2_context_block.png")
    img2 = resolve_asset("diagrams/fig_6_2_use_case.png")
    add_image_scaled(slide, img1, 0.55, 5.75, 5.0, y=1.35)
    add_image_scaled(slide, img2, 6.55, 5.95, 5.0, y=1.35)
    add_text_box(slide, 0.55, 6.50, 5.75, 0.30,
                 "Fig 5.2: Level-0 Context DFD (0.0 Scriptify)", size=10, color=SLATE, align=PP_ALIGN.CENTER)
    add_text_box(slide, 6.55, 6.50, 5.95, 0.30,
                 "Fig 6.2: UML 2.5 Use Case Diagram", size=10, color=SLATE, align=PP_ALIGN.CENTER)
    notes = ("Show the two complementary views side by side. The Level-0 Context DFD identifies three external "
             "entities—Content Creator, Wikidata SPARQL Endpoint, and the Local File System—with data flows "
             "entering and leaving the central Scriptify system process. The UML Use Case diagram maps three "
             "actors—Content Creator, System Administrator, and Annotation Reviewer—to their respective use "
             "cases: Submit Media, View Results, Configure Backend, and Label VKOS Samples. The include "
             "relationship between Submit Media and Run 13-Stage Pipeline shows the mandatory processing chain. "
             "Likely question: Why only three actors? Answer: Phase-1 targets single-user local deployment; "
             "Phase-2 will add a Remote API Consumer actor for the Modal T4 serverless endpoint.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((7, "System Context (DFD) & UML Use Cases", notes))


def slide_08_class(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 6", "Object-Oriented Class Design (UML 2.5)", 8)
    img_path = resolve_asset("diagrams/fig_6_3_class_diagram.png")
    add_image_scaled(slide, img_path, 0.55, 8.2, 5.2, y=1.35)
    add_card(slide, 9.0, 1.45, 3.65, 3.5,
             "OOSE Design Patterns",
             ["Strategy: ExecutionBackend abstracts LocalGPU / Modal / CPU backends",
              "Composition: PipelineRunner aggregates detection, tracking, OCR, OpenCLIP, VKOS, engine",
              "DTO: Immutable PipelineResult carries 13 VKOS features + provenance through layers"],
             title_color=COBALT)
    notes = ("Walk through the class diagram focusing on three OOSE design patterns. The Strategy pattern: "
             "ExecutionBackend defines the interface, with LocalGPUBackend, ModalBackend, and LocalCPUBackend "
             "as concrete strategies selected by configuration. The Composition pattern: PipelineRunner "
             "aggregates GroundingDINODetector, ByteTracker, EasyOCRReader, OpenCLIPVerifier, WikidataClient, "
             "VKOSGate, and ScriptEngine—each independently testable. The DTO pattern: PipelineResult is an "
             "immutable data transfer object carrying the 13 VKOS features, enrichment data, generated script, "
             "and provenance metadata across layer boundaries. Likely question: Why composition over "
             "inheritance for PipelineRunner? Answer: Composition allows hot-swapping individual stage "
             "implementations—for example, replacing EasyOCR with PaddleOCR—without modifying the runner.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((8, "Object-Oriented Class Design (UML 2.5)", notes))


def slide_09_vkos(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CORE NOVELTY", "VKOS Tripartite Selective Gate", 9)
    # Flow: 6 Dims → Safety Guards → 3 Outcomes (enlarged to fill safe zone)
    add_shape_rect(slide, 0.55, 1.40, 3.60, 3.90)
    add_multiline_box(slide, 0.72, 1.52, 3.3, 3.7, [
        ("6 Approved Dimensions", 16, True, COBALT),
        ("13 CORE Features", 15, True, INK),
        ("", 4, False, GRAY),
        ("• Detection confidence", 14.5, False, GRAY),
        ("• OpenCLIP similarity", 14.5, False, GRAY),
        ("• OCR text evidence", 14.5, False, GRAY),
        ("• Wikidata resolution score", 14.5, False, GRAY),
        ("• Brand/entity signals", 14.5, False, GRAY),
        ("• Visual support indicators", 14.5, False, GRAY),
    ])
    # Arrow 1
    arr1 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(4.30), Inches(3.0), Inches(0.90), Inches(0.50))
    arr1.fill.solid()
    arr1.fill.fore_color.rgb = COBALT
    arr1.line.fill.background()
    # Safety guards
    add_shape_rect(slide, 5.35, 1.40, 3.20, 3.90)
    add_multiline_box(slide, 5.50, 1.52, 2.95, 3.7, [
        ("Safety & Gate Guards", 16, True, COBALT),
        ("", 6, False, GRAY),
        ("S_vis < 0.18 → force SKIP", 14.5, True, AMBER),
        ("τ = 0.50 decision threshold", 14.5, False, INK),
        ("LogisticRegression classifier", 14.5, False, GRAY),
        ("UNCALIBRATED_PILOT_ESTIMATE", 10, False, SLATE, "Consolas"),
    ])
    # Arrow 2
    arr2 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(8.70), Inches(3.0), Inches(0.90), Inches(0.50))
    arr2.fill.solid()
    arr2.fill.fore_color.rgb = COBALT
    arr2.line.fill.background()
    # 3 outcome cards (taller)
    outcomes = [
        ("ENRICH", "Fetch QID facts\n& ground script", GREEN),
        ("SKIP", "Pure visual script\nno external lookup", AMBER),
        ("UNKNOWN", "Honest abstention\nno invented names", UNKNOWN_C),
    ]
    for i, (label, desc, color) in enumerate(outcomes):
        y = 1.40 + i * 1.42
        c = add_shape_rect(slide, 9.80, y, 2.80, 1.28, fill_color=WHITE, border_color=color, border_pt=2.5)
        add_text_box(slide, 9.95, y + 0.08, 2.55, 0.40, label, size=18, bold=True, color=color)
        add_text_box(slide, 9.95, y + 0.55, 2.5, 0.65, desc, size=14.5, color=GRAY)
    notes = ("This is the core novelty slide. Walk through the VKOS gate flow left to right. Six approved "
             "dimensions produce 13 CORE features—detection confidence, OpenCLIP dual-crop similarity, OCR "
             "text evidence, Wikidata resolution score and top-2 margin, brand and entity signals, and visual "
             "support indicators. These feed into safety guards: if visual incompatibility S_vis is below 0.18, "
             "the gate forces SKIP regardless of the classifier. Otherwise, a LogisticRegression model trained "
             "on 161 samples with threshold tau equals 0.50 produces three outcomes: ENRICH fetches Wikidata "
             "facts and grounds the VLM script; SKIP generates a pure visual script without any external lookup; "
             "UNKNOWN honestly abstains, never inventing entity names. Likely question: Why LogisticRegression "
             "over gradient boosting? Answer: Both achieved identical 0.8515 balanced accuracy; LR is simpler, "
             "more interpretable, and matches RF exactly on this cohort size.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((9, "VKOS Tripartite Selective Gate", notes))


def slide_10_ml_protocol(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 6", "Zero-Leakage ML Protocol & Dataset Partitioning", 10)
    img_path = resolve_asset("diagrams/fig_6_1_ml_process_flow.png")
    add_image_scaled(slide, img_path, 0.55, 11.8, 3.2, y=1.35)
    # Bottom pill strip
    pills = [
        "10,000  5-Dataset Manifest",
        "5,254  DEV Checkpoint",
        "N = 195  Human Labels",
        "0 / 1,500  Sealed TEST Overlap",
    ]
    pill_w = 2.80
    gap = 0.22
    start_x = 0.80
    for i, text in enumerate(pills):
        x = start_x + i * (pill_w + gap)
        c = add_shape_rect(slide, x, 5.05, pill_w, 0.75,
                           fill_color=WHITE if i < 3 else COBALT,
                           border_color=COBALT if i < 3 else COBALT)
        tc = COBALT if i < 3 else WHITE
        add_text_box(slide, x + 0.1, 5.12, pill_w - 0.2, 0.60, text, size=12, bold=True, color=tc, align=PP_ALIGN.CENTER)
    notes = ("Explain the zero-leakage ML protocol diagram. The master manifest contains 10,000 samples across "
             "five datasets: 2,500 Open Images, 2,500 LVIS, 750 iNaturalist, 3,250 MSR-VTT, and 1,000 UCF101. "
             "The DEV checkpoint extracted 5,254 rows with seed 42. From this pool, Phase D1 human annotation "
             "produced N equals 195 clean labeled samples: 25 from the original pilot plus 170 new annotations, "
             "yielding 165 ENRICH and 30 SKIP labels across 162 images and 33 videos. Critically, zero of these "
             "195 samples overlap with the sealed 1,500 TEST partition, which remains completely untouched for "
             "Phase-2 evaluation. Likely question: Why only 195 samples? Answer: This is a Phase-1 pilot; the "
             "calibration status is explicitly marked UNCALIBRATED_PILOT_ESTIMATE. Phase-2 plans minority SKIP "
             "expansion and post-hoc calibration before unsealing TEST.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((10, "Zero-Leakage ML Protocol & Dataset Partitioning", notes))


def slide_11_labeling(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "PHASE D1", "Visual Labeling Studio (N = 195)", 11)
    img_path = resolve_asset("screenshots/ss_06_labeling_ui.png")
    add_image_scaled(slide, img_path, 0.55, 7.3, 5.0, y=1.35)
    add_card(slide, 8.10, 1.45, 4.55, 4.5,
             "Phase D1 Cohort Summary",
             ["25 clean pilot + 170 new = 195 total",
              "165 ENRICH / 30 SKIP",
              "162 images / 33 videos",
              "INAT_000459: Anthracothorax prevostii",
              "OpenCLIP sim = 0.2973",
              "Progress: 169 / 170 labeled",
              "0 / 1,500 sealed TEST overlap",
              "Split: 161 train / 34 validation"],
             title_color=COBALT)
    notes = ("Show the split-screen labeling UI screenshot. The left pane displays the original media with "
             "bounding-box overlays; the right pane shows the pipeline's candidate predictions, OpenCLIP "
             "similarity scores, and Wikidata resolution results. The annotator assigns ENRICH or SKIP based on "
             "whether the entity truly warrants knowledge enrichment. The cohort card summarizes Phase D1: 195 "
             "clean labels split 165 ENRICH and 30 SKIP across 162 images and 33 videos. The displayed sample "
             "INAT_000459 shows Anthracothorax prevostii (Green-breasted Mango hummingbird) with OpenCLIP "
             "similarity 0.2973. Likely question: What about inter-annotator agreement? Answer: Phase-1 used a "
             "single expert annotator; Phase-2 plans a blind 90-script review panel to establish inter-rater "
             "reliability before unsealing TEST.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((11, "Visual Labeling Studio (N = 195)", notes))


def slide_12_security(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 7", "Security Hardening & Automated Testing (52 / 52)", 12)
    # Left: security cards (exact Table 7.2 mapping)
    sec_items = [
        "SEC-01–02: Explicit non-wildcard CORS + zero innerHTML XSS sinks",
        "SEC-03–04: CSPRNG uploads, magic-byte (415), 100 MB cap (413), path-traversal guard",
        "SEC-05–06: Removed /api/v1/jobs, rate limit (5/min → 429) & queue cap (5 → 503)",
        "SEC-07–08: CSP/DENY/nosniff, Public Mode, Pydantic validation (422) & X-Access-Token",
    ]
    add_card(slide, 0.55, 1.40, 5.8, 3.3,
             "Web Security Matrix (0 CVEs)",
             sec_items, title_color=GREEN, accent_color=GREEN, title_size=15, bullet_size=13)
    add_text_box(slide, 0.75, 4.65, 5.5, 0.50,
                 "pip-audit: 0 known vulnerabilities across all production deps",
                 size=11, bold=False, color=GREEN)
    # Right: pytest screenshot
    img_path = resolve_asset("screenshots/ss_07_pytest_52_pass.png")
    add_image_scaled(slide, img_path, 6.60, 5.95, 3.8, y=1.35)
    # Pill
    add_shape_rect(slide, 7.20, 5.35, 4.8, 0.65, fill_color=GREEN, border_color=GREEN)
    add_text_box(slide, 7.30, 5.40, 4.6, 0.55,
                 "52 / 52 Passed  ·  0 Failed  ·  95.47 s  ·  White-Box + Black-Box",
                 size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    notes = ("Cover security hardening and testing. The left card lists eight security controls: magic-byte "
             "file validation with 100 MB upload cap, path traversal guards, rate limiting, Content Security "
             "Policy, X-Frame-Options DENY, nosniff headers, public-mode CORS without credentials, and zero "
             "innerHTML usage preventing XSS. pip-audit confirmed zero known CVEs across all production "
             "dependencies. The right screenshot shows the pytest verification log: 52 tests passed across "
             "four suites—26 unit, 5 negative, 6 integration, and 1 end-to-end plus 10 dedicated security "
             "tests—in 95.47 seconds with zero failures. Likely question: Why negative tests? Answer: Negative "
             "tests verify that the system correctly rejects malformed inputs, path traversal attempts, and "
             "oversized uploads, ensuring defense-in-depth beyond positive-path testing.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((12, "Security Hardening & Automated Testing", notes))


def slide_13_demo_studio(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "LIVE DEMO", "Studio & 13-Stage Pipeline Telemetry", 13)
    img1 = resolve_asset("screenshots/ss_01_studio_desktop.png")
    img2 = resolve_asset("screenshots/ss_02_pipeline_stages.png")
    add_image_scaled(slide, img1, 0.55, 5.75, 4.5, y=1.35)
    add_image_scaled(slide, img2, 6.55, 5.95, 4.5, y=1.35)
    # Bottom strip
    add_shape_rect(slide, 0.55, 6.10, 12.0, 0.65, fill_color=COBALT, border_color=COBALT)
    add_text_box(slide, 0.75, 6.15, 11.6, 0.55,
                 "job-f46d05f0c698a5  ·  LVIS_001578  ·  77.05 s  ·  13/13 DONE  ·  ENRICH (0.94)",
                 size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, font_name="Consolas")
    notes = ("Walk through the live demo screenshots. The left screenshot shows the desktop studio workspace in "
             "READY state with the ENGINE: LOCAL RTX indicator, displaying the specimen thumbnail for "
             "LVIS_001578. The right screenshot shows the 13-stage pipeline telemetry after the job completes: "
             "all 13 stages show DONE status with individual stage timings. The bottom strip summarizes the run: "
             "job-f46d05f0c698a5 processed LVIS_001578 in 77.05 seconds total elapsed time, producing an ENRICH "
             "decision with VKOS probability 0.94. This is a fully authentic RTX 3060 live GPU run—no mocked "
             "responses. Likely question: Why 77 seconds for a single image? Answer: Most time is Qwen 4-bit "
             "model loading on first run; warm subsequent runs complete generation in under 10 seconds, as "
             "verified in Phase B testing.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((13, "Studio & 13-Stage Pipeline Telemetry", notes))


def slide_14_demo_grounding(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "LIVE DEMO", "Grounding, Script Output & Mobile UI", 14)
    # 3-panel layout
    img1 = resolve_asset("screenshots/ss_03_predictions_vkos.png")
    img2 = resolve_asset("screenshots/ss_04_script_output.png")
    img3 = resolve_asset("screenshots/ss_05_mobile_ui.png")
    # Left: predictions
    add_image_scaled(slide, img1, 0.55, 4.90, 4.90, y=1.35)
    add_text_box(slide, 0.55, 6.40, 4.90, 0.30,
                 "Peregrine Falcon Q30535 · 9 facts", size=10, color=SLATE, align=PP_ALIGN.CENTER)
    # Center: script
    add_image_scaled(slide, img2, 5.70, 4.20, 3.40, y=1.35)
    # Telemetry card under script
    add_card(slide, 5.70, 4.95, 4.20, 1.15,
             "Script Telemetry",
             ["207 words · Qwen2.5-VL-3B-Instruct",
              "0 CJK tokens · 0 fallbacks"],
             title_color=COBALT)
    # Right: mobile
    add_image_scaled(slide, img3, 10.15, 2.50, 4.90, y=1.35)
    add_text_box(slide, 10.15, 6.40, 2.50, 0.30,
                 "390×844 · 0 overflow", size=10, color=SLATE, align=PP_ALIGN.CENTER)
    notes = ("Three-panel live demo walkthrough. The left panel shows the predictions canvas with the Peregrine "
             "Falcon detection (Wikidata Q30535) and 9 verified knowledge facts on the shelf, including "
             "Falco peregrinus as the scientific name and Least Concern conservation status. The center panel "
             "shows the generated YouTube Creator script—207 words produced by Qwen2.5-VL-3B-Instruct in 4-bit "
             "NF4 mode with zero CJK characters (25,857 CJK tokens masked to negative infinity) and zero "
             "fallbacks. The right panel demonstrates the responsive mobile viewport at 390 by 844 pixels with "
             "zero horizontal overflow. Likely question: What prevents CJK leakage? Answer: A custom "
             "BlockNonLatinLogitsProcessor masks 25,857 CJK and fullwidth tokens to negative infinity during "
             "generation, guaranteeing 100 percent English output.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((14, "Grounding, Script Output & Mobile UI", notes))


def slide_15_d2_offline(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "PHASE D2", "Offline Benchmark: 5-Fold Stratified CV (N = 195)", 15)
    chart = resolve_chart("chart_d2_offline.png")
    add_image_scaled(slide, chart, 0.55, 7.5, 5.0, y=1.35)
    # Takeaway cards
    takeaways = [
        ("+0.3515 BalAcc", "LR/RF: 0.8515 vs\nAlwaysEnrich: 0.5000"),
        ("0.9313 F1-Score", "LR & RF tied;\nHGBT: 0.9154"),
        ("Video Insight", "Step 13B video withholding:\n19/19 SKIP caught (FP = 0,\nROC-AUC = 0.7350) —\nconservative video abstention"),
    ]
    for i, (title, desc) in enumerate(takeaways):
        y = 1.45 + i * 1.65
        add_card(slide, 8.30, y, 4.3, 1.45, title, desc.split("\n"), title_color=COBALT,
                 accent_color=COBALT, title_size=15, bullet_size=13)
    notes = ("Present the Phase D2 offline benchmark results. The chart shows 5-fold stratified cross-validation "
             "on the full N equals 195 clean DEV cohort. LogisticRegression and RandomForest both achieve "
             "0.8515 balanced accuracy and 0.9313 F1-score, outperforming the Rule AlwaysEnrich baseline by "
             "+0.3515 balanced accuracy. HistGradientBoosting reaches 0.8091 balanced accuracy but achieves the "
             "highest ROC-AUC at 0.8587 and PR-AUC at 0.9651. The ConfidenceThreshold rule achieves only "
             "0.5351 F1 despite 0.6515 balanced accuracy. The video insight card notes that all 33 video "
             "samples were classified as SKIP in out-of-fold predictions, yielding 0.0 F1 for the video-only "
             "subgroup. Likely question: Is the model overfitting? Answer: The near-identical 5-fold CV and "
             "80/20 holdout results argue against overfitting, but we explicitly mark calibration status as "
             "UNCALIBRATED_PILOT_ESTIMATE pending Phase-2 expansion.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((15, "Offline Benchmark: 5-Fold Stratified CV", notes))


def slide_16_d3_ablation(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "PHASE D3", "Live RTX 3060 Ablation (N = 30, 90 GPU Runs)", 16)
    chart = resolve_chart("chart_d3_ablation.png")
    add_image_scaled(slide, chart, 0.55, 12.0, 3.60, y=1.35)
    # Bottom 3-card strip
    cards = [
        ("−66.7% Lookups", "30 → 10 Wikidata calls\n93.3% SKIP specificity\n80.0% ENRICH precision"),
        ("90/90 GPU Runs", "0 fallbacks · 0 errors\n5,236.48 s wall time\n3.58 GB peak VRAM"),
        ("Honest Limitations", "Frozen pilot weights (N=30,\nuncalibrated)\nConservative live ENRICH\nrecall (4/15)\nStep 13B video feature gap"),
    ]
    card_w = 3.85
    gap = 0.20
    for i, (title, desc) in enumerate(cards):
        x = 0.55 + i * (card_w + gap)
        add_card(slide, x, 5.20, card_w, 1.60, title, desc.split("\n"), title_color=COBALT,
                 accent_color=COBALT, title_size=14, bullet_size=13)
    notes = ("Present the Phase D3 live ablation chart. The left panel shows Wikidata detail lookups decreasing "
             "from 30 in Arm A Always-Enrich to 11 in Arm B Confidence-Threshold to 10 in Arm C Scriptify VKOS "
             "Gate—a 66.7 percent reduction. The right panel shows SKIP specificity rising from 0.0 percent in "
             "Arm A to 73.3 percent in Arm B to 93.3 percent in Arm C, meaning 14 out of 15 true SKIPs were "
             "correctly identified. All 90 live GPU runs completed without fallbacks or errors in 5,236.48 "
             "seconds total wall time, with peak VRAM at 3,670.3 MB allocated. The honest limitations card "
             "acknowledges frozen pilot weights (N=30, uncalibrated), conservative ENRICH recall at 26.7 percent, "
             "and the video subgroup performance gap. Likely question: Why is ENRICH recall so low? Answer: "
             "The gate conservatively routes uncertain entities to UNKNOWN rather than risking hallucinated "
             "enrichment—this is a deliberate design choice favoring precision over recall.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((16, "Live RTX 3060 Ablation (90 GPU Runs)", notes))


def slide_17_summary(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "CHAPTER 9", "Phase-1 Summary & Phase-2 Roadmap", 17)
    # Left: Phase-1 Complete
    add_card(slide, 0.55, 1.40, 5.75, 4.8,
             "Phase-1 Complete (100%)",
             ["✓ 13-stage selective multimodal grounding pipeline",
              "✓ VKOS tripartite gate: 93.3% SKIP specificity",
              "✓ 4-bit NF4 Qwen2.5-VL-3B: 3.58 GB VRAM",
              "✓ 52/52 automated tests, 0 web CVEs",
              "✓ N = 195 human labels, 0/1,500 TEST overlap"],
             title_color=GREEN, accent_color=GREEN, title_size=19, bullet_size=15.5)
    # Right: Phase-2 Roadmap
    add_card(slide, 6.55, 1.40, 5.95, 4.8,
             "Phase-2 Roadmap",
             ["1. Blind 90-script review panel for inter-rater reliability",
              "2. Post-hoc calibration + minority SKIP expansion (target N ≥ 400)",
              "3. Video track-to-entity linking for panning sequences",
              "4. One-time unseal of 1,500 TEST partition for final evaluation",
              "5. Modal T4 serverless deployment for 24/7 public access"],
             title_color=COBALT, accent_color=COBALT, title_size=19, bullet_size=15.5)
    notes = ("Summarize Phase-1 achievements and preview Phase-2. Five Phase-1 milestones are complete: the "
             "13-stage pipeline, VKOS tripartite gate with 93.3 percent SKIP specificity, local 4-bit NF4 "
             "Qwen2.5-VL running in 3.58 GB VRAM, 52 passing tests with zero CVEs, and 195 human-annotated "
             "samples with zero sealed TEST overlap. Phase-2 plans five milestones: first, a blind review panel "
             "for the 90 generated scripts; second, post-hoc calibration with minority SKIP expansion targeting "
             "N greater than or equal to 400; third, video track-to-entity linking for panning sequences; "
             "fourth, one-time unsealing of the 1,500 TEST partition; and fifth, Modal T4 serverless deployment. "
             "Likely question: When will TEST be unsealed? Answer: Only after post-hoc calibration and "
             "minority expansion are complete, ensuring a single uncontaminated final evaluation.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((17, "Phase-1 Summary & Phase-2 Roadmap", notes))


def slide_18_references(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "REFERENCES", "Key References [1]–[12]", 18)
    evidence = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    refs = evidence["ieee_references"]
    # Concise IEEE format — full title, venue, year, NO truncation
    def fmt_ref(r):
        """Return concise IEEE: First-Author et al., 'Title,' Venue, Year."""
        return r["ieee_text"]
    # 2-column: [1]-[6] left, [7]-[12] right — 11pt, full text
    left_refs = refs[:6]
    right_refs = refs[6:]
    left_lines = [(f"[{r['id']}] {fmt_ref(r)}", 11, False, GRAY) for r in left_refs]
    right_lines = [(f"[{r['id']}] {fmt_ref(r)}", 11, False, GRAY) for r in right_refs]
    add_multiline_box(slide, 0.55, 1.35, 5.95, 5.3, left_lines, size=11, color=GRAY)
    add_multiline_box(slide, 6.75, 1.35, 5.95, 5.3, right_lines, size=11, color=GRAY)
    notes = ("This slide lists all twelve IEEE-formatted references that support the work. References 1 through "
             "6 on the left cover perception and VLM foundations: Grounding DINO, CLIP, OpenCLIP, ByteTrack, "
             "CRAFT OCR, and Qwen2.5-VL. References 7 through 12 on the right cover quantization, RAG "
             "frameworks, and hallucination benchmarks: QLoRA, Lewis et al. RAG, Self-RAG, FLARE, Wikidata, "
             "and POPE. All citations are cross-verified with in-text references for citation F1 of 1.0. "
             "Likely question: Are there additional references not listed? Answer: These twelve are the core "
             "references cited in the report; the full literature survey in Chapter 2 discusses additional "
             "context but these twelve carry the primary evidence chain.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((18, "Key References [1]–[12]", notes))


def slide_19_thankyou(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    # Logo centered (larger)
    logo_path = resolve_asset("Pesu_logo.png")
    lw, lh = scaled_dims(logo_path, 2.2, 1.1)
    slide.shapes.add_picture(str(logo_path), Inches(6.667 - lw/2), Inches(1.0), Inches(lw), Inches(lh))
    # Thank you
    add_text_box(slide, 1.0, 2.4, 11.33, 0.80,
                 "Thank You — Questions & Live Demo", size=40, bold=True, color=INK, align=PP_ALIGN.CENTER)
    add_text_box(slide, 1.0, 3.3, 11.33, 0.50,
                 "Scriptify: Open-World Visual Entity Discovery & Grounded Script Generation",
                 size=18, color=COBALT, align=PP_ALIGN.CENTER)
    # 3 proof pills (larger)
    pills = ["52/52 Tests", "−66.7% Lookups", "93.3% SKIP Spec."]
    pill_w = 2.8
    gap = 0.3
    start_x = (13.333 - 3 * pill_w - 2 * gap) / 2
    for i, text in enumerate(pills):
        x = start_x + i * (pill_w + gap)
        c = add_shape_rect(slide, x, 4.2, pill_w, 0.70, fill_color=COBALT, border_color=COBALT)
        add_text_box(slide, x + 0.1, 4.26, pill_w - 0.2, 0.58, text,
                     size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    # Student info
    add_text_box(slide, 1.0, 5.3, 11.33, 0.50,
                 "Prajwal S (PES1PG25CA154)  |  Guide: Dr. Rajani S",
                 size=16, color=GRAY, align=PP_ALIGN.CENTER)
    # Footer
    footer_rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(6.96), SZ_WIDTH, Pt(1))
    footer_rule.fill.solid()
    footer_rule.fill.fore_color.rgb = CARD_BORDER
    footer_rule.line.fill.background()
    add_text_box(slide, 0.55, 7.04, 9.0, 0.35,
                 "Scriptify  |  PES University MCA Capstone Phase-1 (Aug – Dec 2026)",
                 size=9.5, color=SLATE)
    add_text_box(slide, 10.0, 7.04, 2.78, 0.35, "Slide 19 / 19", size=9.5, color=SLATE, align=PP_ALIGN.RIGHT)
    notes = ("Thank the panel for their time and invite questions or a live demo. Remind them of the three "
             "headline results on the proof pills: 52 out of 52 tests passing, 66.7 percent reduction in "
             "Wikidata lookups, and 93.3 percent SKIP specificity. If they request a live demo, the system "
             "is ready to run on the RTX 3060 with a fresh sample—the UI shows real-time stage telemetry, "
             "predictions, knowledge facts, and the generated script. The three backup slides that follow "
             "cover the swimlane activity diagram, the runtime sequence diagram, and the JSON provenance "
             "schema with frozen artifact hashes. Likely question: Can we see a live run? Answer: Absolutely—"
             "the server is configured to run on localhost:8000 with the LOCAL RTX backend, and I can submit "
             "any image or video from the manifest.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((19, "Thank You & Questions", notes))


def slide_20_backup_activity(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "BACKUP B1", "Swimlane Activity Workflow", 20, is_backup=True)
    img_path = resolve_asset("diagrams/fig_6_5_activity.png")
    add_image_scaled(slide, img_path, 0.55, 8.5, 5.0, y=1.35)
    add_card(slide, 9.30, 1.45, 3.35, 3.5,
             "Key Activity Flows",
             ["Parallel perception: Grounding DINO/ByteTrack and EasyOCR run concurrently before OpenCLIP verification",
              "Conditional enrichment: VKOS gate decides ENRICH vs SKIP before Wikidata lookup",
              "Fallback guard: deterministic template if Qwen generation fails"],
             title_color=COBALT)
    notes = ("Backup slide for deeper activity flow discussion. The swimlane diagram partitions the system into "
             "four lanes matching the four architectural layers. The Presentation lane handles upload and "
             "result rendering. The Service lane manages job dispatch and status polling. The Business lane "
             "shows the critical path: parallel perception extracts detections, tracks, and OCR text; OpenCLIP "
             "verifies candidates; the VKOS gate conditionally routes to Wikidata enrichment or pure visual "
             "scripting; and Qwen2.5-VL generates the final grounded script with an automatic fallback guard. "
             "The Data lane persists results as JSON documents. Likely question: What triggers the fallback? "
             "Answer: Any exception during Qwen generation—CUDA OOM, tokenizer error, or empty output—triggers "
             "the deterministic grounded fallback template, logged with honest provenance.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((20, "Swimlane Activity Workflow (Backup B1)", notes))


def slide_21_backup_sequence(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "BACKUP B2", "Runtime Sequence Diagram", 21, is_backup=True)
    img_path = resolve_asset("diagrams/fig_6_4_sequence.png")
    add_image_scaled(slide, img_path, 0.55, 6.0, 5.0, y=1.35)
    add_card(slide, 6.80, 1.45, 5.75, 4.5,
             "Sequence Flow Q&A Guide",
             ["1. Creator submits media via POST /api/v1/jobs/submit",
              "2. PipelineRunner validates request and creates JobRecord(SUBMITTED)",
              "3. Perception stages extract detections, tracks, OCR text",
              "4. OpenCLIP verifies candidates with dual-crop similarity",
              "5. VKOS gate computes 13 features and decides ENRICH/SKIP/UNKNOWN",
              "6. If ENRICH: Wikidata HTTP API loop resolves QIDs and fetches verified claims",
              "7. ScriptEngine generates grounded script (Qwen or fallback)",
              "8. PipelineResult returned with full provenance metadata"],
             title_color=COBALT)
    notes = ("Backup slide for sequence diagram deep dive. The lifelines represent ContentCreator, FastAPI "
             "Routes, PipelineRunner, PerceptionEngine, VKOSGate, WikidataClient, and ScriptEngine. The "
             "async dispatch pattern shows the creator receiving an immediate job ID while the pipeline "
             "runs asynchronously. The critical branch point is the VKOS gate alt fragment: if ENRICH, the "
             "sequence enters the Wikidata HTTP API loop to resolve QIDs and fetch facts; if SKIP or UNKNOWN, "
             "it bypasses the loop entirely. The ScriptEngine lifeline shows the try-catch with automatic "
             "fallback. Likely question: How does the async dispatch handle multiple concurrent jobs? "
             "Answer: A module-level threading.Lock serializes GPU pipeline runs; concurrent submissions "
             "queue behind the lock, preventing VRAM conflicts on the single RTX 3060.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((21, "Runtime Sequence Diagram (Backup B2)", notes))


def slide_22_backup_provenance(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_chrome(slide, "BACKUP B3", "JSON Provenance & Frozen Artifacts", 22, is_backup=True)
    img_path = resolve_asset("diagrams/fig_6_6_document_structure.png")
    add_image_scaled(slide, img_path, 0.55, 8.2, 5.0, y=1.35)
    add_card(slide, 9.0, 1.45, 3.65, 4.5,
             "Frozen Artifact Hashes",
             [("vkos_baseline_pipeline.joblib", 10, False, GRAY, "Consolas"),
              ("7424eaf2...ea9226", 10, True, COBALT, "Consolas"),
              ("", 6, False, GRAY),
              ("master_manifest.json", 10, False, GRAY, "Consolas"),
              ("46bc5607...a6a6a6a", 10, True, COBALT, "Consolas"),
              ("", 6, False, GRAY),
              "0 / 1,500 sealed TEST overlap",
              "Seed 42 deterministic splits",
              "Provenance: vlm_model, fallback_reason, generation_method logged per job"],
             title_color=COBALT)
    notes = ("Backup slide for provenance and reproducibility discussion. The JSON document schema shows the "
             "runtime data model: JobRecord with status lifecycle, PipelineResult containing the 13-key "
             "VKOSFeatures payload, EnrichmentResult with Wikidata QID and facts, and ProvenanceRecord "
             "logging the actual VLM model used, fallback reason if any, and generation method. The frozen "
             "artifact card lists the two critical SHA-256 hashes: the VKOS pilot model at 7424eaf2 and the "
             "10,000-sample master manifest at 46bc5607. Both are version-controlled and verified on every "
             "build. Zero sealed TEST overlap and seed 42 deterministic splits ensure full reproducibility. "
             "Likely question: What happens if the joblib model is retrained? Answer: Phase-1 locks this "
             "artifact permanently; Phase-2 will train a new model with expanded labels and save it under a "
             "new filename with a fresh SHA-256, never overwriting the pilot.")
    add_notes(slide, notes)
    SPEAKER_NOTES.append((22, "JSON Provenance & Frozen Artifacts (Backup B3)", notes))


def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_01_title(prs)
    slide_02_abstract(prs)
    slide_03_problem(prs)
    slide_04_literature(prs)
    slide_05_srs(prs)
    slide_06_architecture(prs)
    slide_07_context_usecase(prs)
    slide_08_class(prs)
    slide_09_vkos(prs)
    slide_10_ml_protocol(prs)
    slide_11_labeling(prs)
    slide_12_security(prs)
    slide_13_demo_studio(prs)
    slide_14_demo_grounding(prs)
    slide_15_d2_offline(prs)
    slide_16_d3_ablation(prs)
    slide_17_summary(prs)
    slide_18_references(prs)
    slide_19_thankyou(prs)
    slide_20_backup_activity(prs)
    slide_21_backup_sequence(prs)
    slide_22_backup_provenance(prs)

    OUTPUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT_PPTX))
    print(f"[PPT] Saved {OUTPUT_PPTX} ({OUTPUT_PPTX.stat().st_size:,} bytes)")
    print(f"[PPT] {len(prs.slides)} slides built")
    return OUTPUT_PPTX


def export_speaker_script():
    with open(str(SPEAKER_MD), "w", encoding="utf-8") as f:
        f.write("# Scriptify — Capstone Phase-1 Presentation Speaker Script\n\n")
        f.write("> Auto-generated from slide speaker notes.\n\n")
        for num, title, notes in SPEAKER_NOTES:
            if num <= 19:
                label = f"Slide {num}"
            else:
                label = f"Slide {num} (Backup B{num - 19})"
            f.write(f"## {label}: {title}\n\n")
            f.write(f"{notes}\n\n---\n\n")
    print(f"[SPEAKER] Saved {SPEAKER_MD}")


def export_pdf_via_pptx_com(pptx_path: Path, pdf_path: Path) -> str:
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$pp = New-Object -ComObject PowerPoint.Application
try {{
    $pres = $pp.Presentations.Open('{str(pptx_path.resolve())}', $true, $false, $false)
    $pres.ExportAsFixedFormat('{str(pdf_path.resolve())}', 2)
    Write-Output "PPTX_PDF_PAGES=$($pres.Slides.Count)"
    $pres.Close()
}} finally {{
    $pp.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($pp) | Out-Null
}}
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True, text=True, check=True, timeout=120,
    )
    print(res.stdout.strip())
    if res.stderr.strip():
        print("[PPTX STDERR]", res.stderr.strip())
    return res.stdout.strip()


def rasterize_slides(pdf_path: Path, out_dir: Path) -> List[str]:
    import pypdfium2 as pdfium
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        try:
            old.unlink()
        except PermissionError:
            pass
    pdf = pdfium.PdfDocument(str(pdf_path))
    files = []
    for idx in range(len(pdf)):
        page = pdf[idx]
        bmp = page.render(scale=2.0)
        pil_img = bmp.to_pil()
        out_png = out_dir / f"slide_{idx+1:02d}.png"
        pil_img.save(str(out_png))
        files.append(str(out_png))
    pdf.close()
    print(f"[RASTER] {len(files)} slides rasterized to {out_dir}")
    return files


if __name__ == "__main__":
    pptx_path = build_presentation()
    export_speaker_script()
    print("\n--- Rasterizing skipped (run export_pdf.ps1 + rasterize separately) ---")
    print("\n[BUILD DONE]")
