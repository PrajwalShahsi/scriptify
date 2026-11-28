"""
Strict-Guidelines Formatting Backup Copy of the PES University MCA Capstone Phase-1 Report.

Applies 5 PESU layout rules on top of the original build_report.py pipeline:
1. Top/Bottom margins 0.75" on all 3 sections
2. ZERO page numbers on Section 1 AND Section 2 (both footers empty),
   Arabic numbering starts at 1 on Section 3 Chapter 1
3. 24 pt space after chapter titles / 20 pt before+after ABSTRACT
4. Figure captions 10 pt TNR Bold (12 pt above, 6 pt between, 12 pt after)
5. 3-column body footer (Left: PES University, Center: Department of Computer Applications, Right: <PAGE>)

Output: docs/report/output/Scriptify_Capstone_Phase1_Report_StrictGuidelines.docx
"""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Set

REPORT_DEPS = Path(r"C:\scriptify_cache\report_deps")
if REPORT_DEPS.exists() and str(REPORT_DEPS) not in sys.path:
    sys.path.insert(0, str(REPORT_DEPS))

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

REPORT_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = REPORT_DIR / "pipeline"
OUTPUT_DIR = REPORT_DIR / "output"
OUTPUT_DOCX = OUTPUT_DIR / "Scriptify_Capstone_Phase1_Report_StrictGuidelines.docx"
OUTPUT_PDF = OUTPUT_DIR / "Scriptify_Capstone_Phase1_Report_StrictGuidelines_preview.pdf"

# Import all helpers and chapter content from the original build_report.py
sys.path.insert(0, str(REPORT_DIR))
from build_report import (  # noqa: E402
    CHAPTER_1, CHAPTER_2, CHAPTER_3, CHAPTER_4, CHAPTER_5,
    CHAPTER_6, CHAPTER_7, CHAPTER_8, CHAPTER_9, APPENDIX_A,
    FRONT_MATTER,
    add_algorithm_block, add_body_paragraph, add_centered_line,
    add_equation_block, add_figure_block, add_rich_runs, add_run,
    add_scaled_image, add_styled_table,
    append_complex_toc_field, append_simple_field,
    configure_a4_section, enforce_doc_defaults_tnr, enforce_theme_tnr,
    render_references, resolve_asset_path, set_rfonts_explicit,
    set_section_page_numbering, set_update_fields_on_open, setup_styles,
    set_table_fixed_width, set_table_borderless, set_table_borders,
    set_cell_margins, set_cell_shading, set_cell_width_dxa,
    set_row_cant_split, set_row_header,
)


def configure_strict_a4_section(section) -> None:
    """Apply PESU strict margins: L=1.25", R=1.0", T=0.75", B=0.75"."""
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.left_margin = Inches(1.25)
    section.right_margin = Inches(1.00)
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.header_distance = Inches(0.40)
    section.footer_distance = Inches(0.40)


def setup_strict_styles(doc: Document) -> None:
    """Setup styles with strict-guidelines overrides."""
    setup_styles(doc)

    # Override Heading 1 (chapter titles): 24 pt space after
    h1 = doc.styles["Heading 1"]
    h1.paragraph_format.space_after = Pt(24)

    # Override FigureCaption: 10 pt, with 6 pt space after (between caption and next)
    fc = doc.styles["FigureCaption"]
    fc.font.size = Pt(10)

    # Override TableCaption too for consistency
    tc = doc.styles["TableCaption"]
    tc.font.size = Pt(10)


def add_strict_figure_block(doc: Document, rel_path: str, caption: str, max_w: float = 5.85, max_h: float = 4.2) -> None:
    """Figure block with strict-guidelines caption sizing: 12pt above, 6pt between, 12pt after."""
    add_scaled_image(doc, rel_path, max_w=max_w, max_h=max_h, keep_with_next=True, space_before=12, space_after=6)
    cap = doc.add_paragraph(style="FigureCaption")
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(12)
    add_run(cap, caption, size_pt=10.0, bold=True)


def render_strict_chapter(doc: Document, chapter: dict, page_break_before: bool) -> None:
    """Same as render_chapter but with strict figure caption sizing."""
    h = doc.add_paragraph(style="Heading 1")
    h.paragraph_format.page_break_before = page_break_before
    add_run(h, chapter["title"].upper(), size_pt=16.0, bold=True)

    prev_kind = None
    for block in chapter["blocks"]:
        kind = block[0]
        if prev_kind in ("table", "algorithm", "equation") and kind in ("table", "algorithm", "equation"):
            sep = doc.add_paragraph()
            sep.paragraph_format.space_before = Pt(0)
            sep.paragraph_format.space_after = Pt(4)
            sep.paragraph_format.line_spacing = 0.4
        if kind == "h1":
            p = doc.add_paragraph(style="Heading 2")
            add_run(p, block[1], size_pt=14.0, bold=True)
        elif kind == "h2":
            p = doc.add_paragraph(style="Heading 3")
            add_run(p, block[1], size_pt=12.0, bold=True)
        elif kind == "p":
            add_body_paragraph(doc, block[1])
        elif kind == "table":
            _, caption, headers, rows, widths = block
            add_styled_table(doc, caption=caption, headers=headers, rows=rows, col_widths=widths)
        elif kind == "figure":
            _, rel_path, caption, max_w, max_h = block
            add_strict_figure_block(doc, rel_path=rel_path, caption=caption, max_w=max_w, max_h=max_h)
        elif kind == "equation":
            _, lines, eq_num = block
            add_equation_block(doc, lines, eq_num)
        elif kind == "algorithm":
            _, title, lines = block
            add_algorithm_block(doc, title, lines)
        else:
            raise ValueError(f"Unknown block type: {kind}")
        prev_kind = kind


def build_strict_section_1(doc: Document) -> None:
    """Section 1: Title, Certificate, Declaration — ZERO page numbers, 0.75" T/B margins."""
    sec1 = doc.sections[0]
    configure_strict_a4_section(sec1)
    sec1.different_first_page_header_footer = False
    sec1.header.paragraphs[0].text = ""
    sec1.footer.paragraphs[0].text = ""

    # --- PAGE 1: TITLE PAGE ---
    tp = FRONT_MATTER["title_page"]
    add_centered_line(doc, tp["university"], size_pt=18, bold=True, space_before=6, space_after=2)
    add_centered_line(doc, tp["act_line"], size_pt=11, italic=True, space_before=0, space_after=2)
    add_centered_line(doc, tp["address"], size_pt=11, space_before=0, space_after=14)

    add_scaled_image(doc, tp["logo"], max_w=2.20, max_h=1.20, keep_with_next=False, space_before=6, space_after=16)

    add_centered_line(doc, tp["doc_type"], size_pt=15, bold=True, space_before=8, space_after=4)
    add_centered_line(doc, "on", size_pt=12, italic=True, space_before=2, space_after=8)
    add_centered_line(doc, tp["title"], size_pt=16, bold=True, space_before=4, space_after=22, line_spacing=1.25)

    add_centered_line(doc, "Submitted by", size_pt=12, italic=True, space_before=10, space_after=6)
    add_centered_line(doc, tp["student_line"], size_pt=14, bold=True, space_before=2, space_after=4)
    add_centered_line(doc, tp["program_line"], size_pt=12, space_before=0, space_after=14)
    add_centered_line(doc, tp["term_line"], size_pt=12, bold=True, space_before=4, space_after=22)

    add_centered_line(doc, "under the guidance of", size_pt=12, italic=True, space_before=6, space_after=8)
    add_centered_line(doc, tp["guide_name"], size_pt=13, bold=True, space_before=2, space_after=2)
    add_centered_line(doc, tp["guide_designation"], size_pt=12, space_before=0, space_after=2)
    add_centered_line(doc, tp["guide_dept"], size_pt=12, space_before=0, space_after=0)

    # --- PAGE 2: CERTIFICATE PAGE ---
    doc.add_page_break()
    cert = FRONT_MATTER["certificate"]
    add_scaled_image(doc, cert["logo"], max_w=1.80, max_h=0.95, keep_with_next=False, space_before=0, space_after=8)
    add_centered_line(doc, cert["faculty"], size_pt=13, bold=True, space_before=2, space_after=2)
    add_centered_line(doc, cert["department"], size_pt=13, bold=True, space_before=0, space_after=2)
    add_centered_line(doc, cert["program"], size_pt=12, bold=True, space_before=0, space_after=14)
    add_centered_line(doc, cert["heading"], size_pt=16, bold=True, space_before=4, space_after=14)

    add_centered_line(doc, cert["body_1"], size_pt=12, space_before=4, space_after=6)
    add_centered_line(doc, cert["title"], size_pt=13.5, bold=True, space_before=4, space_after=8, line_spacing=1.25)
    add_centered_line(doc, cert["body_2"], size_pt=12, space_before=4, space_after=6)
    add_centered_line(doc, cert["student"], size_pt=13, bold=True, space_before=2, space_after=10)

    from docx.enum.text import WD_LINE_SPACING
    p_cert = doc.add_paragraph(style="Normal")
    p_cert.paragraph_format.space_before = Pt(4)
    p_cert.paragraph_format.space_after = Pt(28)
    add_run(p_cert, cert["body_3"], size_pt=12.0)

    # Signature blocks
    from docx.enum.table import WD_TABLE_ALIGNMENT
    sig_tbl = doc.add_table(rows=2, cols=2)
    set_table_fixed_width(sig_tbl, [3.00, 3.00])
    set_table_borderless(sig_tbl)
    for row in sig_tbl.rows:
        set_row_cant_split(row)

    for idx, lines in enumerate((cert["guide_block"], cert["chair_block"])):
        c = sig_tbl.rows[0].cells[idx]
        set_cell_margins(c, top_dxa=260, bottom_dxa=220, left_dxa=60, right_dxa=60)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        add_run(p, "______________________________\n", size_pt=11.0)
        for li, line in enumerate(lines):
            add_run(p, line + ("\n" if li < len(lines) - 1 else ""), size_pt=11.0, bold=(li in (1, 2)))

    for idx, lines in enumerate((cert["examiner_1"], cert["examiner_2"])):
        c = sig_tbl.rows[1].cells[idx]
        set_cell_margins(c, top_dxa=300, bottom_dxa=80, left_dxa=60, right_dxa=60)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        add_run(p, "______________________________\n", size_pt=11.0)
        for li, line in enumerate(lines):
            add_run(p, line + ("\n" if li < len(lines) - 1 else ""), size_pt=11.0, bold=(li == 0))

    # --- PAGE 3: DECLARATION PAGE ---
    doc.add_page_break()
    decl = FRONT_MATTER["declaration"]
    add_centered_line(doc, decl["heading"], size_pt=16, bold=True, space_before=12, space_after=18)
    p_decl = doc.add_paragraph(style="Normal")
    p_decl.paragraph_format.space_after = Pt(36)
    add_run(p_decl, decl["body"], size_pt=12.0)

    d_tbl = doc.add_table(rows=1, cols=2)
    set_table_fixed_width(d_tbl, [3.00, 3.00])
    set_table_borderless(d_tbl)
    set_row_cant_split(d_tbl.rows[0])

    c_left, c_right = d_tbl.rows[0].cells[0], d_tbl.rows[0].cells[1]
    set_cell_margins(c_left, top_dxa=180, bottom_dxa=60, left_dxa=40, right_dxa=40)
    set_cell_margins(c_right, top_dxa=180, bottom_dxa=60, left_dxa=40, right_dxa=40)

    pl = c_left.paragraphs[0]
    pl.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pl.paragraph_format.line_spacing = 1.5
    add_run(pl, f"{decl['place']}\n{decl['date']}", size_pt=12.0, bold=True)

    pr = c_right.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    pr.paragraph_format.line_spacing = 1.35
    add_run(pr, "_________________________\n", size_pt=12.0)
    add_run(pr, f"{decl['sig_name']}\n", size_pt=12.0, bold=True)
    add_run(pr, decl["sig_srn"], size_pt=12.0)


def build_strict_section_2(doc: Document, outline: dict) -> None:
    """Section 2: Front matter — ZERO page numbers (empty footer), 20pt before+after ABSTRACT."""
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_strict_a4_section(sec2)
    sec2.header.is_linked_to_previous = False
    sec2.footer.is_linked_to_previous = False
    sec2.different_first_page_header_footer = False
    sec2.header.paragraphs[0].text = ""
    # ZERO page numbers — footer is completely empty
    sec2.footer.paragraphs[0].text = ""

    # --- ACKNOWLEDGEMENT ---
    add_centered_line(doc, "ACKNOWLEDGEMENT", size_pt=16, bold=True, space_before=0, space_after=14)
    for para in FRONT_MATTER["acknowledgement"]:
        add_body_paragraph(doc, para)

    # --- ABSTRACT with 20 pt before + after ---
    doc.add_page_break()
    p_abs_title = add_centered_line(doc, "ABSTRACT", size_pt=16, bold=True, space_before=20, space_after=20)
    add_body_paragraph(doc, FRONT_MATTER["abstract"])

    # --- TABLE OF CONTENTS ---
    doc.add_page_break()
    add_centered_line(doc, "TABLE OF CONTENTS", size_pt=16, bold=True, space_before=0, space_after=10)
    toc_placeholders = [ch["title"] for ch in outline["sections"][2]["chapters"]]
    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.line_spacing = 1.25
    p_toc.paragraph_format.space_after = Pt(4)
    append_complex_toc_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', toc_placeholders)

    # --- LIST OF FIGURES & LIST OF TABLES ---
    doc.add_page_break()
    add_centered_line(doc, "LIST OF FIGURES", size_pt=16, bold=True, space_before=0, space_after=8)
    lof_placeholders = [
        fig["caption"]
        for ch in outline["sections"][2]["chapters"]
        for fig in ch.get("figures", [])
    ]
    p_lof = doc.add_paragraph()
    p_lof.paragraph_format.line_spacing = 1.2
    p_lof.paragraph_format.space_after = Pt(12)
    append_complex_toc_field(p_lof, 'TOC \\h \\z \\t "FigureCaption,1"', lof_placeholders)

    add_centered_line(doc, "LIST OF TABLES", size_pt=16, bold=True, space_before=12, space_after=8)
    lot_placeholders = [
        tb["caption"]
        for ch in outline["sections"][2]["chapters"]
        for tb in ch.get("tables", [])
    ]
    p_lot = doc.add_paragraph()
    p_lot.paragraph_format.line_spacing = 1.2
    p_lot.paragraph_format.space_after = Pt(4)
    append_complex_toc_field(p_lot, 'TOC \\h \\z \\t "TableCaption,1"', lot_placeholders)

    # --- LIST OF ABBREVIATIONS ---
    doc.add_page_break()
    add_centered_line(doc, "LIST OF ABBREVIATIONS", size_pt=16, bold=True, space_before=0, space_after=10)
    abbr_rows = [[k, v] for k, v in FRONT_MATTER["abbreviations"]]
    half = (len(abbr_rows) + 1) // 2
    paired_rows = []
    for idx in range(half):
        l_k, l_v = abbr_rows[idx]
        if idx + half < len(abbr_rows):
            r_k, r_v = abbr_rows[idx + half]
        else:
            r_k, r_v = "", ""
        paired_rows.append([l_k, l_v, r_k, r_v])
    add_styled_table(
        doc,
        caption=None,
        headers=["Abbr.", "Full Expansion", "Abbr.", "Full Expansion"],
        rows=paired_rows,
        col_widths=[0.65, 2.35, 0.65, 2.35],
    )


def configure_strict_section_3_header_footer(sec3, meta: dict) -> None:
    """Section 3: 3-column footer (PES University | Dept of CA | Page X), Arabic restart at 1."""
    sec3.header.is_linked_to_previous = False
    sec3.footer.is_linked_to_previous = False
    sec3.different_first_page_header_footer = False
    set_section_page_numbering(sec3, fmt="decimal", start=1)

    # Header: same as original — 2-column with running header
    hdr = sec3.header
    hdr.paragraphs[0].text = ""
    hdr.paragraphs[0].paragraph_format.space_before = Pt(0)
    hdr.paragraphs[0].paragraph_format.space_after = Pt(0)
    hdr.paragraphs[0].paragraph_format.line_spacing = 0.2
    h_tbl = hdr.add_table(rows=1, cols=2, width=Inches(6.00))
    set_table_fixed_width(h_tbl, [4.80, 1.20])
    set_table_borderless(h_tbl, top_border=False, bottom_border=True)
    hc0, hc1 = h_tbl.rows[0].cells[0], h_tbl.rows[0].cells[1]
    set_cell_margins(hc0, top_dxa=20, bottom_dxa=50, left_dxa=0, right_dxa=40)
    set_cell_margins(hc1, top_dxa=20, bottom_dxa=50, left_dxa=40, right_dxa=0)

    hp0 = hc0.paragraphs[0]
    hp0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hp0.paragraph_format.space_before = Pt(0)
    hp0.paragraph_format.space_after = Pt(0)
    hp0.paragraph_format.line_spacing = 1.0
    add_run(hp0, meta["running_header_left"], size_pt=9.5, italic=True)

    hp1 = hc1.paragraphs[0]
    hp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp1.paragraph_format.space_before = Pt(0)
    hp1.paragraph_format.space_after = Pt(0)
    hp1.paragraph_format.line_spacing = 1.0
    add_run(hp1, meta["running_header_right"], size_pt=9.5, italic=True)

    # Footer: 3-column (PES University | Department of Computer Applications | Page X)
    ftr = sec3.footer
    ftr.paragraphs[0].text = ""
    ftr.paragraphs[0].paragraph_format.space_before = Pt(0)
    ftr.paragraphs[0].paragraph_format.space_after = Pt(0)
    ftr.paragraphs[0].paragraph_format.line_spacing = 0.2
    f_tbl = ftr.add_table(rows=1, cols=3, width=Inches(6.00))
    set_table_fixed_width(f_tbl, [2.00, 2.80, 1.20])
    set_table_borderless(f_tbl, top_border=True, bottom_border=False)

    fc0, fc1, fc2 = f_tbl.rows[0].cells[0], f_tbl.rows[0].cells[1], f_tbl.rows[0].cells[2]
    set_cell_margins(fc0, top_dxa=50, bottom_dxa=20, left_dxa=0, right_dxa=30)
    set_cell_margins(fc1, top_dxa=50, bottom_dxa=20, left_dxa=30, right_dxa=30)
    set_cell_margins(fc2, top_dxa=50, bottom_dxa=20, left_dxa=30, right_dxa=0)

    # Left: PES University
    fp0 = fc0.paragraphs[0]
    fp0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fp0.paragraph_format.space_before = Pt(0)
    fp0.paragraph_format.space_after = Pt(0)
    fp0.paragraph_format.line_spacing = 1.0
    add_run(fp0, "PES University", size_pt=9.0)

    # Center: Department of Computer Applications
    fp1 = fc1.paragraphs[0]
    fp1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp1.paragraph_format.space_before = Pt(0)
    fp1.paragraph_format.space_after = Pt(0)
    fp1.paragraph_format.line_spacing = 1.0
    add_run(fp1, "Department of Computer Applications", size_pt=9.0)

    # Right: Page X
    fp2 = fc2.paragraphs[0]
    fp2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp2.paragraph_format.space_before = Pt(0)
    fp2.paragraph_format.space_after = Pt(0)
    fp2.paragraph_format.line_spacing = 1.0
    add_run(fp2, "Page ", size_pt=9.0)
    append_simple_field(fp2, "PAGE", font_size_pt=9.0)


def build_strict_report(output_path: Path = OUTPUT_DOCX) -> Path:
    outline = json.loads((PIPELINE_DIR / "outline.json").read_text(encoding="utf-8"))
    evidence = json.loads((PIPELINE_DIR / "evidence_citation_map.json").read_text(encoding="utf-8"))

    doc = Document()
    setup_strict_styles(doc)
    set_update_fields_on_open(doc)

    # Section 1: Title, Certificate, Declaration (no page numbers, 0.75" T/B)
    build_strict_section_1(doc)

    # Section 2: Front matter (ZERO page numbers, 0.75" T/B)
    build_strict_section_2(doc, outline)

    # Section 3: Chapters 1-9, References, Appendix A (decimal restart at 1, 3-col footer)
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_strict_a4_section(sec3)
    configure_strict_section_3_header_footer(sec3, outline["project_metadata"])

    chapters = [
        CHAPTER_1, CHAPTER_2, CHAPTER_3, CHAPTER_4, CHAPTER_5,
        CHAPTER_6, CHAPTER_7, CHAPTER_8, CHAPTER_9,
    ]
    for idx, ch in enumerate(chapters):
        render_strict_chapter(doc, ch, page_break_before=(idx > 0))

    render_references(doc, evidence["ieee_references"])
    render_strict_chapter(doc, APPENDIX_A, page_break_before=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"[BUILD OK] Saved {output_path} ({output_path.stat().st_size:,} bytes)")
    return output_path


def export_strict_pdf(docx_path: Path, pdf_path: Path) -> str:
    """Word COM: update fields, enforce TNR, export PDF."""
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {{
    $doc = $word.Documents.Open('{str(docx_path.resolve())}')
    foreach ($sName in @('Normal', 'Heading 1', 'Heading 2', 'Heading 3', 'Table of Figures', 'Caption', 'Header', 'Footer')) {{
        try {{
            $st = $doc.Styles.Item($sName)
            $st.Font.Name = 'Times New Roman'
        }} catch {{}}
    }}
    foreach ($toc in $doc.TablesOfContents) {{
        $toc.Update()
    }}
    $doc.Fields.Update() | Out-Null
    foreach ($sec in $doc.Sections) {{
        $sec.Headers.Item(1).Range.Fields.Update() | Out-Null
        $sec.Footers.Item(1).Range.Fields.Update() | Out-Null
    }}
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) {{
        $toc.UpdatePageNumbers()
        $toc.Range.Font.Name = 'Times New Roman'
        $toc.Range.Font.Color = 0
        $toc.Range.Font.Underline = 0
    }}
    $doc.Save()
    $doc.ExportAsFixedFormat('{str(pdf_path.resolve())}', 17)
    $pages = $doc.ComputeStatistics(2)
    Write-Output "WORD_COM_PAGES=$pages"
    $doc.Close([ref]$false)
}} finally {{
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}}
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True, text=True, check=True, timeout=180,
    )
    print(res.stdout.strip())
    if res.stderr.strip():
        print("[WORD STDERR]", res.stderr.strip())
    return res.stdout.strip()


def run_strict_font_audit(docx_path: Path) -> dict:
    """Scan for disallowed fonts in the strict-guidelines copy."""
    from lxml import etree

    allowed_fonts = {"Times New Roman", "Courier New"}
    font_attrs = (qn("w:ascii"), qn("w:hAnsi"), qn("w:cs"), qn("w:eastAsia"))
    theme_attrs = (qn("w:asciiTheme"), qn("w:hAnsiTheme"), qn("w:cstheme"), qn("w:eastAsiaTheme"))

    content_fonts: Set[str] = set()
    theme_hits: List[str] = []

    with zipfile.ZipFile(docx_path, "r") as zf:
        content_parts = [
            name for name in zf.namelist()
            if name == "word/document.xml"
            or name.startswith("word/header") or name.startswith("word/footer")
            or name == "word/styles.xml"
        ]
        for part in sorted(content_parts):
            root = etree.fromstring(zf.read(part))
            for rf in root.iter(qn("w:rFonts")):
                for attr in font_attrs:
                    val = rf.get(attr)
                    if val:
                        content_fonts.add(val)
                for tattr in theme_attrs:
                    tval = rf.get(tattr)
                    if tval:
                        theme_hits.append(f"{part}:{tattr.split('}')[-1]}={tval}")

    disallowed = sorted(content_fonts - allowed_fonts)
    return {
        "all_fonts": sorted(content_fonts),
        "disallowed_fonts": disallowed,
        "theme_attr_hits": theme_hits[:20],
        "font_audit_pass": len(disallowed) == 0 and len(theme_hits) == 0,
    }


def post_com_cleanup(docx_path: Path) -> None:
    """Strip Word COM-reintroduced *Theme attrs and 'Courier' (without New) font references."""
    from lxml import etree

    doc = Document(str(docx_path))
    theme_attrs_qn = (qn("w:asciiTheme"), qn("w:hAnsiTheme"), qn("w:cstheme"), qn("w:eastAsiaTheme"))
    font_attrs_qn = (qn("w:ascii"), qn("w:hAnsi"), qn("w:cs"), qn("w:eastAsia"))

    def _clean_tree(root_el) -> None:
        for rf in root_el.iter(qn("w:rFonts")):
            had_theme = False
            for ta in theme_attrs_qn:
                if ta in rf.attrib:
                    del rf.attrib[ta]
                    had_theme = True
            existing = {rf.get(fa) for fa in font_attrs_qn if rf.get(fa)}
            # Normalize bare "Courier" to "Courier New"
            if "Courier" in existing and "Courier New" not in existing:
                target_font = "Courier New"
            elif existing == {"Courier New"} or "Courier New" in existing:
                target_font = "Courier New"
            else:
                target_font = "Times New Roman"
            if had_theme or not existing or "Courier" in existing:
                for fa in font_attrs_qn:
                    cur = rf.get(fa)
                    if cur == "Courier":
                        rf.set(fa, "Courier New")
                    elif had_theme and (not cur or cur not in ("Times New Roman", "Courier New")):
                        rf.set(fa, target_font)

    _clean_tree(doc.element)
    for sec in doc.sections:
        _clean_tree(sec.header._element)
        _clean_tree(sec.footer._element)
    _clean_tree(doc.styles.element)

    # Re-ensure updateFields and decimal fmt on sec3
    settings_el = doc.settings.element
    for old in settings_el.findall(qn("w:updateFields")):
        settings_el.remove(old)
    uf = OxmlElement("w:updateFields")
    uf.set(qn("w:val"), "true")
    settings_el.append(uf)

    # Also patch theme1.xml
    a_ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    for part in doc.part.package.iter_parts():
        if part.partname.endswith("theme1.xml"):
            root = etree.fromstring(part.blob)
            for tag in ("majorFont", "minorFont"):
                for block in root.iter(f"{a_ns}{tag}"):
                    for child_tag in ("latin", "ea", "cs"):
                        el = block.find(f"{a_ns}{child_tag}")
                        if el is not None:
                            el.set("typeface", "Times New Roman")
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    doc.save(str(docx_path))
    print("[POST-COM] Cleaned theme attrs and bare Courier references")


if __name__ == "__main__":
    docx = build_strict_report()
    print("\n--- Exporting PDF via Word COM ---")
    com_output = export_strict_pdf(docx, OUTPUT_PDF)

    print("\n--- Post-COM XML cleanup ---")
    post_com_cleanup(docx)

    # Re-export PDF after cleanup (COM will re-introduce theme attrs but rendered fonts are clean now)
    print("\n--- Re-exporting PDF after cleanup ---")
    com_output2 = export_strict_pdf(docx, OUTPUT_PDF)

    # Final post-COM cleanup to strip theme attrs from the saved .docx (PDF already exported correctly)
    print("\n--- Final post-COM cleanup ---")
    post_com_cleanup(docx)

    print("\n--- Font Audit (post-final-cleanup) ---")
    audit = run_strict_font_audit(docx)
    for k, v in audit.items():
        print(f"  {k}: {v}")

    print("\n--- Page Count ---")
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(str(OUTPUT_PDF))
    total_pages = len(pdf)
    blank_pages = []
    page_map = []
    for idx in range(total_pages):
        txt = pdf[idx].get_textpage().get_text_range()
        body = [ln.strip() for ln in txt.splitlines() if ln.strip()
                and "Scriptify: Open-World" not in ln
                and "Department of Computer Applications" not in ln
                and "PES University" not in ln]
        if not body:
            blank_pages.append(idx + 1)
        head = " | ".join(body[:2])[:90] if body else "(BLANK)"
        page_map.append(f"P{idx+1:02d}: {head}")
    pdf.close()
    print(f"  total_pages: {total_pages}")
    print(f"  blank_pages: {blank_pages}")
    print("\n--- Page Map ---")
    for line in page_map:
        print(f"  {line}")
    print(f"\n  PASS: {total_pages >= 35 and len(blank_pages) == 0 and audit['font_audit_pass']}")
