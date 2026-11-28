"""
Reproducible PES University MCA Capstone Project Phase-1 Report Compiler.

Assembles modular chapters from docs/report/pipeline/chapters/ and verified
assets from docs/report/assets/ into:
    docs/report/output/Scriptify_Capstone_Phase1_Report.docx

Hard Lock Compliance:
- Zero modifications outside docs/report/
- Isolated third-party dependencies loaded strictly from C:\\scriptify_cache\\report_deps
- Strict 3-section header/footer isolation (Section 1 blank, Section 2 lowerRoman,
  Section 3 decimal restart at 1 with PESU running header/footer)
- A4 geometry (8.27" x 11.69", L=1.25", R=1.0", T=1.0", B=1.0"; printable width 6.02")
- Zero margin bleed (all tables <= 6.0", landscape figures <= 5.85")
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

# Hard Lock #2: load isolated python-docx & Pillow without touching .venv
REPORT_DEPS = Path(r"C:\scriptify_cache\report_deps")
if REPORT_DEPS.exists() and str(REPORT_DEPS) not in sys.path:
    sys.path.insert(0, str(REPORT_DEPS))

from PIL import Image  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING  # noqa: E402
from docx.oxml import OxmlElement, parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402

REPORT_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = REPORT_DIR / "pipeline"
ASSETS_DIR = REPORT_DIR / "assets"
OUTPUT_DIR = REPORT_DIR / "output"
OUTPUT_DOCX = OUTPUT_DIR / "Scriptify_Capstone_Phase1_Report.docx"

if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from chapters.front_matter import FRONT_MATTER  # noqa: E402
from chapters.ch01_ch03 import CHAPTER_1, CHAPTER_2, CHAPTER_3  # noqa: E402
from chapters.ch04_ch05 import CHAPTER_4, CHAPTER_5  # noqa: E402
from chapters.ch06_detailed_design import CHAPTER_6  # noqa: E402
from chapters.ch07_implementation import CHAPTER_7  # noqa: E402
from chapters.ch08_ch09_back import APPENDIX_A, CHAPTER_8, CHAPTER_9  # noqa: E402


# ============================================================================
# Low-level OOXML helpers
# ============================================================================

def resolve_asset_path(rel_path: str) -> Path:
    """Resolve an asset under docs/report/assets/ case-insensitively."""
    direct = ASSETS_DIR / rel_path
    if direct.is_file():
        return direct
    target_norm = rel_path.replace("\\", "/").lower()
    for p in ASSETS_DIR.rglob("*"):
        if p.is_file():
            rel = p.relative_to(ASSETS_DIR).as_posix().lower()
            if rel == target_norm:
                return p
    raise FileNotFoundError(f"Missing required report asset: {rel_path} under {ASSETS_DIR}")


def set_update_fields_on_open(doc: Document) -> None:
    """Set <w:updateFields w:val='true'/> in word/settings.xml."""
    settings_el = doc.settings.element
    for existing in settings_el.findall(qn("w:updateFields")):
        settings_el.remove(existing)
    uf = OxmlElement("w:updateFields")
    uf.set(qn("w:val"), "true")
    settings_el.append(uf)


def configure_a4_section(section) -> None:
    """Apply PESU A4 margins (L=1.25", R=1.0", T=1.0", B=1.0")."""
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.left_margin = Inches(1.25)
    section.right_margin = Inches(1.00)
    section.top_margin = Inches(1.00)
    section.bottom_margin = Inches(1.00)
    section.header_distance = Inches(0.45)
    section.footer_distance = Inches(0.45)


def set_section_page_numbering(section, fmt: str, start: int = 1) -> None:
    """Attach explicit <w:pgNumType w:fmt='...' w:start='...'/> to sectPr."""
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:fmt"), fmt)
    pg_num.set(qn("w:start"), str(start))
    sect_pr.append(pg_num)


def set_rfonts_explicit(rpr, font_name: str = "Times New Roman") -> None:
    """Explicitly set w:ascii, w:hAnsi, w:cs, w:eastAsia and strip all *Theme attributes."""
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        qn_attr = qn(theme_attr)
        if qn_attr in rfonts.attrib:
            del rfonts.attrib[qn_attr]
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)


def append_simple_field(paragraph, instr: str, font_name: str = "Times New Roman", font_size_pt: float = 10.0) -> None:
    """Insert <w:fldSimple w:instr='...'/> with explicit run formatting."""
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instr)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    set_rfonts_explicit(rpr, font_name)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(font_size_pt * 2)))
    sz_cs = OxmlElement("w:szCs")
    sz_cs.set(qn("w:val"), str(int(font_size_pt * 2)))
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "000000")
    rpr.append(sz)
    rpr.append(sz_cs)
    rpr.append(color)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    paragraph._p.append(fld)


def append_complex_toc_field(paragraph, instr: str, placeholder_lines: Sequence[str]) -> None:
    """Insert a proper Word TOC/LOF/LOT complex field populated with initial readable lines."""
    p = paragraph._p

    def _make_run(el_child) -> OxmlElement:
        r = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        set_rfonts_explicit(rpr, "Times New Roman")
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "20")
        sz_cs = OxmlElement("w:szCs")
        sz_cs.set(qn("w:val"), "20")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "000000")
        rpr.append(sz)
        rpr.append(sz_cs)
        rpr.append(color)
        r.append(rpr)
        r.append(el_child)
        return r

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    p.append(_make_run(begin))

    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    p.append(_make_run(instr_el))

    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    p.append(_make_run(sep))

    for idx, line in enumerate(placeholder_lines):
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = line
        p.append(_make_run(t))
        if idx < len(placeholder_lines) - 1:
            p.append(_make_run(OxmlElement("w:br")))

    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    p.append(_make_run(end))


def set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def set_cell_margins(cell, top_dxa: int = 80, bottom_dxa: int = 80, left_dxa: int = 90, right_dxa: int = 90) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(old)
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top_dxa), ("bottom", bottom_dxa), ("left", left_dxa), ("right", right_dxa)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def set_cell_width_dxa(cell, width_in: float) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcW")):
        tc_pr.remove(old)
    tc_w = OxmlElement("w:tcW")
    tc_w.set(qn("w:w"), str(int(round(width_in * 1440))))
    tc_w.set(qn("w:type"), "dxa")
    tc_pr.append(tc_w)


def set_table_fixed_width(table, col_widths: Sequence[float]) -> None:
    """Enforce exact fixed table layout and total width <= 6.0"."""
    total_in = sum(col_widths)
    assert total_in <= 6.02, f"Table width {total_in:.2f}\" exceeds A4 printable width!"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_pr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        for old in tbl_pr.findall(qn(tag)):
            tbl_pr.remove(old)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(int(round(total_in * 1440))))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.append(tbl_w)

    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)

    # Explicit tblGrid
    tbl_grid = table._tbl.tblGrid
    if tbl_grid is not None:
        for gc in list(tbl_grid):
            tbl_grid.remove(gc)
        for w in col_widths:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w * 1440))))
            tbl_grid.append(gc)

    for row in table.rows:
        for idx, w in enumerate(col_widths):
            set_cell_width_dxa(row.cells[idx], w)


def set_table_borders(table, outer_color: str = "000000", inner_color: str = "BFBFBF", outer_sz: str = "6", inner_sz: str = "4") -> None:
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:bottom w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:left w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:right w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:insideH w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{inner_color}"/>'
        f'  <w:insideV w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{inner_color}"/>'
        f'</w:tblBorders>'
    )
    tbl_pr.append(borders)


def set_table_borderless(table, top_border: bool = False, bottom_border: bool = False) -> None:
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    top_xml = '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>' if top_border else '<w:top w:val="none"/>'
    bot_xml = '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>' if bottom_border else '<w:bottom w:val="none"/>'
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  {top_xml}{bot_xml}'
        f'  <w:left w:val="none"/><w:right w:val="none"/>'
        f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tbl_pr.append(borders)


def set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        tr_pr.append(OxmlElement("w:tblHeader"))


# ============================================================================
# Styles & Document Helpers
# ============================================================================

def enforce_doc_defaults_tnr(doc: Document) -> None:
    """Explicitly lock word/styles.xml docDefaults and active report styles to Times New Roman."""
    styles_el = doc.styles.element
    doc_defaults = styles_el.find(qn("w:docDefaults"))
    if doc_defaults is None:
        doc_defaults = OxmlElement("w:docDefaults")
        styles_el.insert(0, doc_defaults)
    rpr_default = doc_defaults.find(qn("w:rPrDefault"))
    if rpr_default is None:
        rpr_default = OxmlElement("w:rPrDefault")
        doc_defaults.insert(0, rpr_default)
    rpr = rpr_default.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpr_default.append(rpr)
    set_rfonts_explicit(rpr, "Times New Roman")

    # Strip theme/default font bindings from all active & structural styles in styles.xml
    active_names = {
        "Normal", "Heading 1", "Heading 2", "Heading 3",
        "TOC 1", "TOC 2", "TOC 3", "Table of Figures", "Caption",
        "FigureCaption", "TableCaption", "Hyperlink", "FollowedHyperlink",
        "Header", "Footer", "Default Paragraph Font", "TOC Heading",
    }
    for st_el in styles_el.findall(qn("w:style")):
        name_el = st_el.find(qn("w:name"))
        st_name = name_el.get(qn("w:val")) if name_el is not None else ""
        st_id = st_el.get(qn("w:styleId")) or ""
        if st_name in active_names or st_id in {
            "Normal", "Heading1", "Heading2", "Heading3",
            "TOC1", "TOC2", "TOC3", "TableofFigures", "Caption",
            "FigureCaption", "TableCaption", "Hyperlink", "FollowedHyperlink",
            "Header", "Footer", "DefaultParagraphFont", "TOCHeading",
        }:
            st_rpr = st_el.find(qn("w:rPr"))
            if st_rpr is None:
                st_rpr = OxmlElement("w:rPr")
                st_el.append(st_rpr)
            set_rfonts_explicit(st_rpr, "Times New Roman")


def setup_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    h1 = doc.styles["Heading 1"]
    h1.font.name = "Times New Roman"
    h1.font.size = Pt(16)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(12)
    h1.paragraph_format.line_spacing = 1.15
    h1.paragraph_format.keep_with_next = True

    h2 = doc.styles["Heading 2"]
    h2.font.name = "Times New Roman"
    h2.font.size = Pt(14)
    h2.font.bold = True
    h2.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.space_before = Pt(12)
    h2.paragraph_format.space_after = Pt(6)
    h2.paragraph_format.line_spacing = 1.15
    h2.paragraph_format.keep_with_next = True

    h3 = doc.styles["Heading 3"]
    h3.font.name = "Times New Roman"
    h3.font.size = Pt(12)
    h3.font.bold = True
    h3.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3.paragraph_format.space_before = Pt(8)
    h3.paragraph_format.space_after = Pt(4)
    h3.paragraph_format.line_spacing = 1.15
    h3.paragraph_format.keep_with_next = True

    for style_name, before_pt, after_pt, keep_next in (
        ("FigureCaption", 3, 7, False),
        ("TableCaption", 7, 3, True),
    ):
        if style_name not in doc.styles:
            st = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
        else:
            st = doc.styles[style_name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(11)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        st.paragraph_format.space_before = Pt(before_pt)
        st.paragraph_format.space_after = Pt(after_pt)
        st.paragraph_format.line_spacing = 1.12
        st.paragraph_format.keep_with_next = keep_next

    # Compact TOC/LOF/LOT styles so Word COM field updates render tight, clean front-matter lists
    for toc_style, sz_pt, bold_flag, indent_in in (
        ("TOC 1", 10.5, True, 0.0),
        ("TOC 2", 10.0, False, 0.22),
        ("TOC 3", 9.5, False, 0.42),
    ):
        if toc_style not in doc.styles:
            tst = doc.styles.add_style(toc_style, WD_STYLE_TYPE.PARAGRAPH)
        else:
            tst = doc.styles[toc_style]
        tst.font.name = "Times New Roman"
        tst.font.size = Pt(sz_pt)
        tst.font.bold = bold_flag
        tst.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        tst.paragraph_format.left_indent = Inches(indent_in)
        tst.paragraph_format.line_spacing = 1.06
        tst.paragraph_format.space_before = Pt(1.5 if toc_style == "TOC 1" else 0.5)
        tst.paragraph_format.space_after = Pt(1.5)

    for extra_style, sz_pt in (("Table of Figures", 9.5), ("Caption", 11.0)):
        if extra_style not in doc.styles:
            est = doc.styles.add_style(extra_style, WD_STYLE_TYPE.PARAGRAPH)
        else:
            est = doc.styles[extra_style]
        est.font.name = "Times New Roman"
        est.font.size = Pt(sz_pt)
        est.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

    for link_style in ("Hyperlink", "FollowedHyperlink"):
        if link_style not in doc.styles:
            lst = doc.styles.add_style(link_style, WD_STYLE_TYPE.CHARACTER)
        else:
            lst = doc.styles[link_style]
        lst.font.name = "Times New Roman"
        lst.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        lst.font.underline = False

    enforce_doc_defaults_tnr(doc)
    enforce_theme_tnr(doc)


def enforce_theme_tnr(doc: Document) -> None:
    """Replace Calibri/Cambria in package theme1.xml with Times New Roman so Word never falls back."""
    from lxml import etree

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


def add_run(
    p,
    text: str,
    size_pt: float = 12.0,
    bold: bool = False,
    italic: bool = False,
    font_name: str = "Times New Roman",
    color_rgb: Optional[Tuple[int, int, int]] = None,
    subscript: bool = False,
    superscript: bool = False,
):
    r = p.add_run(text)
    r.font.name = font_name
    set_rfonts_explicit(r._r.get_or_add_rPr(), font_name)
    r.font.size = Pt(size_pt)
    r.bold = bold
    r.italic = italic
    if subscript:
        r.font.subscript = True
    if superscript:
        r.font.superscript = True
    if color_rgb is not None:
        r.font.color.rgb = RGBColor(*color_rgb)
    else:
        r.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    return r


def _extract_braced(text: str, open_idx: int) -> Tuple[str, int]:
    """Extract balanced {...} inner substring starting at open_idx."""
    depth = 0
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : idx], idx + 1
    return text[open_idx + 1 :], len(text)


def add_rich_runs(
    p,
    text: str,
    size_pt: float = 12.0,
    bold: bool = False,
    italic: bool = False,
    font_name: str = "Times New Roman",
    color_rgb: Optional[Tuple[int, int, int]] = None,
) -> None:
    """Emit runs with native Word _{sub}, ^{sup}, **{bold}**, mono{Courier New}, and \\n breaks."""
    buf: List[str] = []

    def _flush() -> None:
        if buf:
            add_run(
                p,
                "".join(buf),
                size_pt=size_pt,
                bold=bold,
                italic=italic,
                font_name=font_name,
                color_rgb=color_rgb,
            )
            buf.clear()

    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\n":
            _flush()
            p.add_run().add_break()
            i += 1
        elif text.startswith("mono{", i):
            _flush()
            inner, next_i = _extract_braced(text, i + 4)
            mono_sz = min(size_pt, 8.5) if size_pt <= 10.0 else min(size_pt, 10.0)
            parts = inner.split("\n")
            for pi, part in enumerate(parts):
                if pi > 0:
                    p.add_run().add_break()
                if part:
                    add_run(
                        p,
                        part,
                        size_pt=mono_sz,
                        bold=bold,
                        italic=False,
                        font_name="Courier New",
                        color_rgb=color_rgb,
                    )
            i = next_i
        elif text.startswith("**{", i):
            _flush()
            inner, next_i = _extract_braced(text, i + 2)
            if text.startswith("**", next_i):
                next_i += 2
            add_rich_runs(
                p,
                inner,
                size_pt=size_pt,
                bold=True,
                italic=False,
                font_name=font_name,
                color_rgb=color_rgb,
            )
            i = next_i
        elif text.startswith("_{", i):
            _flush()
            inner, next_i = _extract_braced(text, i + 1)
            add_run(
                p,
                inner,
                size_pt=size_pt,
                bold=bold,
                italic=italic,
                font_name=font_name,
                color_rgb=color_rgb,
                subscript=True,
            )
            i = next_i
        elif text.startswith("^{", i):
            _flush()
            inner, next_i = _extract_braced(text, i + 1)
            add_run(
                p,
                inner,
                size_pt=size_pt,
                bold=bold,
                italic=italic,
                font_name=font_name,
                color_rgb=color_rgb,
                superscript=True,
            )
            i = next_i
        else:
            buf.append(text[i])
            i += 1
    _flush()


def add_body_paragraph(doc: Document, text: str):
    p = doc.add_paragraph(style="Normal")
    add_rich_runs(p, text, size_pt=12.0)
    return p


def add_centered_line(doc: Document, text: str, size_pt: float = 12.0, bold: bool = False, italic: bool = False, space_before: float = 0, space_after: float = 4, line_spacing: float = 1.15):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    add_run(p, text, size_pt=size_pt, bold=bold, italic=italic)
    return p


def add_scaled_image(doc: Document, rel_path: str, max_w: float, max_h: float, keep_with_next: bool = True, space_before: float = 8, space_after: float = 4) -> None:
    img_path = resolve_asset_path(rel_path)
    with Image.open(img_path) as im:
        px_w, px_h = im.size
    aspect = px_w / float(px_h)
    draw_w = max_w
    draw_h = draw_w / aspect
    if draw_h > max_h:
        draw_h = max_h
        draw_w = draw_h * aspect
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = keep_with_next
    run = p.add_run()
    run.add_picture(str(img_path), width=Inches(draw_w), height=Inches(draw_h))


def add_figure_block(doc: Document, rel_path: str, caption: str, max_w: float = 5.85, max_h: float = 4.2) -> None:
    add_scaled_image(doc, rel_path, max_w=max_w, max_h=max_h, keep_with_next=True, space_before=5, space_after=3)
    cap = doc.add_paragraph(style="FigureCaption")
    add_run(cap, caption, size_pt=11.0, bold=True)


def add_styled_table(doc: Document, caption: Optional[str], headers: Sequence[str], rows: Sequence[Sequence[str]], col_widths: Sequence[float]) -> None:
    if caption:
        cap = doc.add_paragraph(style="TableCaption")
        add_run(cap, caption, size_pt=11.0, bold=True)

    ncols = len(headers)
    table = doc.add_table(rows=1 + len(rows), cols=ncols)
    set_table_fixed_width(table, col_widths)
    set_table_borders(table)

    cell_pt = 8.0 if ncols >= 8 else (9.0 if ncols >= 5 else 9.5)
    pad_lr = 45 if ncols >= 8 else 70

    # Header row
    hdr_row = table.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for j, htext in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "000000")
        set_cell_margins(cell, top_dxa=55, bottom_dxa=55, left_dxa=pad_lr, right_dxa=pad_lr)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j == 0 or ncols >= 8 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.02
        add_run(p, htext, size_pt=cell_pt, bold=True, color_rgb=(0xFF, 0xFF, 0xFF))

    # Data rows
    for i, rdata in enumerate(rows):
        row = table.rows[i + 1]
        set_row_cant_split(row)
        shade = "F5F5F5" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, shade)
            set_cell_margins(cell, top_dxa=34, bottom_dxa=34, left_dxa=pad_lr, right_dxa=pad_lr)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (ncols >= 8 and j >= 2) or (j == 0 and len(str(val)) <= 6) else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.02
            add_rich_runs(p, str(val), size_pt=cell_pt, bold=(j == 0 and ncols <= 5 and len(str(val)) <= 22 and "mono{" not in str(val)))


def add_equation_block(doc: Document, formula_lines: Sequence[str], eq_num: str) -> None:
    tbl = doc.add_table(rows=1, cols=2)
    set_table_fixed_width(tbl, [5.20, 0.80])
    set_table_borderless(tbl)
    row = tbl.rows[0]
    set_row_cant_split(row)

    c0, c1 = row.cells[0], row.cells[1]
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_cell_margins(c0, top_dxa=70, bottom_dxa=70, left_dxa=60, right_dxa=60)
    set_cell_margins(c1, top_dxa=70, bottom_dxa=70, left_dxa=40, right_dxa=40)

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(0)
    p0.paragraph_format.line_spacing = 1.2
    for idx, line in enumerate(formula_lines):
        if idx > 0:
            p0.add_run().add_break()
        add_rich_runs(p0, line, size_pt=10.5, italic=True)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    p1.paragraph_format.line_spacing = 1.0
    add_run(p1, eq_num, size_pt=11.0, bold=False)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    sp.paragraph_format.line_spacing = 1.0


def add_algorithm_block(doc: Document, title: str, lines: Sequence[str]) -> None:
    tbl = doc.add_table(rows=2, cols=1)
    set_table_fixed_width(tbl, [6.00])
    set_table_borders(tbl, outer_color="000000", inner_color="000000", outer_sz="6", inner_sz="4")

    r0, r1 = tbl.rows[0], tbl.rows[1]
    set_row_cant_split(r0)
    set_row_cant_split(r1)

    c0 = r0.cells[0]
    set_cell_shading(c0, "000000")
    set_cell_margins(c0, top_dxa=40, bottom_dxa=40, left_dxa=85, right_dxa=85)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(0)
    p0.paragraph_format.line_spacing = 1.02
    p0.paragraph_format.keep_with_next = True
    add_run(p0, title, size_pt=9.5, bold=True, color_rgb=(0xFF, 0xFF, 0xFF))

    c1 = r1.cells[0]
    set_cell_shading(c1, "F7F7F7")
    set_cell_margins(c1, top_dxa=30, bottom_dxa=30, left_dxa=80, right_dxa=70)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    p1.paragraph_format.line_spacing = 1.04
    for idx, line in enumerate(lines):
        if idx > 0:
            p1.add_run().add_break()
        add_run(p1, line, size_pt=8.1, font_name="Courier New")


# ============================================================================
# Section Builders
# ============================================================================

def build_section_1_preliminaries(doc: Document) -> None:
    """Section 1 (Unnumbered): Title Page, Certificate Page, Declaration Page."""
    sec1 = doc.sections[0]
    configure_a4_section(sec1)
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

    p_cert = doc.add_paragraph(style="Normal")
    p_cert.paragraph_format.space_before = Pt(4)
    p_cert.paragraph_format.space_after = Pt(28)
    add_run(p_cert, cert["body_3"], size_pt=12.0)

    # Signature blocks: Guide & Chairperson, then Examiners 1 & 2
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


def build_section_2_front_matter(doc: Document, outline: dict) -> None:
    """Section 2 (Lowercase Roman i, ii, ...): Ack, Abstract, TOC, LOF, LOT, Abbreviations."""
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_a4_section(sec2)
    sec2.header.is_linked_to_previous = False
    sec2.footer.is_linked_to_previous = False
    sec2.different_first_page_header_footer = False
    sec2.header.paragraphs[0].text = ""
    set_section_page_numbering(sec2, fmt="lowerRoman", start=1)

    fp = sec2.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.space_after = Pt(0)
    append_simple_field(fp, "PAGE", font_size_pt=10.5)

    # --- ACKNOWLEDGEMENT ---
    add_centered_line(doc, "ACKNOWLEDGEMENT", size_pt=16, bold=True, space_before=0, space_after=14)
    for para in FRONT_MATTER["acknowledgement"]:
        add_body_paragraph(doc, para)

    # --- ABSTRACT ---
    doc.add_page_break()
    add_centered_line(doc, "ABSTRACT", size_pt=16, bold=True, space_before=10, space_after=14)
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
    # Two-column paired compact table so 38 abbreviations fit crisply on 1 page!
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


def configure_section_3_header_footer(sec3, meta: dict) -> None:
    """Attach isolated PESU running header & footer with Arabic Page 1 restart."""
    sec3.header.is_linked_to_previous = False
    sec3.footer.is_linked_to_previous = False
    sec3.different_first_page_header_footer = False
    set_section_page_numbering(sec3, fmt="decimal", start=1)

    # Clear default empty paragraph inside header/footer safely by placing table cleanly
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

    ftr = sec3.footer
    ftr.paragraphs[0].text = ""
    ftr.paragraphs[0].paragraph_format.space_before = Pt(0)
    ftr.paragraphs[0].paragraph_format.space_after = Pt(0)
    ftr.paragraphs[0].paragraph_format.line_spacing = 0.2
    f_tbl = ftr.add_table(rows=1, cols=2, width=Inches(6.00))
    set_table_fixed_width(f_tbl, [4.80, 1.20])
    set_table_borderless(f_tbl, top_border=True, bottom_border=False)
    fc0, fc1 = f_tbl.rows[0].cells[0], f_tbl.rows[0].cells[1]
    set_cell_margins(fc0, top_dxa=50, bottom_dxa=20, left_dxa=0, right_dxa=40)
    set_cell_margins(fc1, top_dxa=50, bottom_dxa=20, left_dxa=40, right_dxa=0)

    fp0 = fc0.paragraphs[0]
    fp0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fp0.paragraph_format.space_before = Pt(0)
    fp0.paragraph_format.space_after = Pt(0)
    fp0.paragraph_format.line_spacing = 1.0
    add_run(fp0, meta["running_footer_left"], size_pt=9.5)

    fp1 = fc1.paragraphs[0]
    fp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp1.paragraph_format.space_before = Pt(0)
    fp1.paragraph_format.space_after = Pt(0)
    fp1.paragraph_format.line_spacing = 1.0
    add_run(fp1, "Page ", size_pt=9.5)
    append_simple_field(fp1, "PAGE", font_size_pt=9.5)


def render_chapter(doc: Document, chapter: dict, page_break_before: bool) -> None:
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
            add_figure_block(doc, rel_path=rel_path, caption=caption, max_w=max_w, max_h=max_h)
        elif kind == "equation":
            _, lines, eq_num = block
            add_equation_block(doc, lines, eq_num)
        elif kind == "algorithm":
            _, title, lines = block
            add_algorithm_block(doc, title, lines)
        else:
            raise ValueError(f"Unknown block type: {kind}")
        prev_kind = kind


def render_references(doc: Document, references: Sequence[dict]) -> None:
    h = doc.add_paragraph(style="Heading 1")
    h.paragraph_format.page_break_before = True
    add_run(h, "REFERENCES", size_pt=16.0, bold=True)

    for ref in references:
        p = doc.add_paragraph(style="Normal")
        p.paragraph_format.left_indent = Inches(0.38)
        p.paragraph_format.first_line_indent = Inches(-0.38)
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_after = Pt(3)
        add_run(p, f"[{ref['id']}]\t", size_pt=10.5, bold=True)
        add_run(p, ref["ieee_text"], size_pt=10.5)


def build_report(output_path: Path = OUTPUT_DOCX) -> Path:
    outline = json.loads((PIPELINE_DIR / "outline.json").read_text(encoding="utf-8"))
    evidence = json.loads((PIPELINE_DIR / "evidence_citation_map.json").read_text(encoding="utf-8"))

    doc = Document()
    setup_styles(doc)
    set_update_fields_on_open(doc)

    # Section 1: Title, Certificate, Declaration (no page numbers)
    build_section_1_preliminaries(doc)

    # Section 2: Acknowledgement, Abstract, TOC, LOF, LOT, Abbreviations (lowerRoman)
    build_section_2_front_matter(doc, outline)

    # Section 3: Main Body (Chapters 1-9, References, Appendix A; decimal restart at 1)
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_a4_section(sec3)
    configure_section_3_header_footer(sec3, outline["project_metadata"])

    chapters = [
        CHAPTER_1,
        CHAPTER_2,
        CHAPTER_3,
        CHAPTER_4,
        CHAPTER_5,
        CHAPTER_6,
        CHAPTER_7,
        CHAPTER_8,
        CHAPTER_9,
    ]
    for idx, ch in enumerate(chapters):
        render_chapter(doc, ch, page_break_before=(idx > 0))

    render_references(doc, evidence["ieee_references"])
    render_chapter(doc, APPENDIX_A, page_break_before=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"[BUILD OK] Saved {output_path} ({output_path.stat().st_size:,} bytes)")
    return output_path


if __name__ == "__main__":
    build_report()
