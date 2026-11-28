"""
Stage 4 Automated Critique, Word COM Field Update + PDF Export & Visual Render Helper.

Runs:
1. Programmatic Integrity Audit on docs/report/output/Scriptify_Capstone_Phase1_Report.docx:
   - 16/16 unique images embedded in word/media/ (non-zero sizes)
   - Zero placeholders (TODO, TBD, INSERT, Lorem, [XX], ???)
   - Citation F1 = 1.00 across in-text [k] and References [1]-[12]
   - Claim-to-Evidence cross-check against evidence_citation_map.json
   - XML compliance (sectPr == 3, linkToPrevious False on Sec 2 & 3, lowerRoman / decimal start=1,
     #000000 headers + tblHeader + cantSplit on content tables)
2. Exports docs/report/output/Scriptify_Capstone_Phase1_Report_preview.pdf via Microsoft Word COM
   after updating all Fields, TOC, LOF, and LOT (and re-saving the .docx with live page numbers!).
3. Counts exact rendered PDF pages and rasterizes key target pages via pypdfium2 to a temp folder
   for visual inspection.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Set

REPORT_DEPS = Path(r"C:\scriptify_cache\report_deps")
if REPORT_DEPS.exists() and str(REPORT_DEPS) not in sys.path:
    sys.path.insert(0, str(REPORT_DEPS))

import pypdfium2 as pdfium  # noqa: E402
from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

REPORT_DIR = Path(__file__).resolve().parents[1]
PIPELINE_DIR = REPORT_DIR / "pipeline"
OUTPUT_DIR = REPORT_DIR / "output"
DOCX_PATH = OUTPUT_DIR / "Scriptify_Capstone_Phase1_Report.docx"
PDF_PATH = OUTPUT_DIR / "Scriptify_Capstone_Phase1_Report_preview.pdf"
RENDER_DIR = PIPELINE_DIR / "_tmp_page_renders"


def export_pdf_via_word_com(docx_path: Path, pdf_path: Path) -> str:
    """Update Word TOC/LOF/LOT fields, enforce TNR styles, save .docx, and export PDF via Word COM."""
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
        }} catch {{
            Write-Output "WARN_STYLE_$($sName): $($_.Exception.Message)"
        }}
    }}
    foreach ($sName in @('Hyperlink', 'FollowedHyperlink')) {{
        try {{
            $st = $doc.Styles.Item($sName)
            $st.Font.Name = 'Times New Roman'
            $st.Font.Color = 0
            $st.Font.Underline = 0
        }} catch {{
            Write-Output "WARN_STYLE_$($sName): $($_.Exception.Message)"
        }}
    }}
    foreach ($sName in @('TOC 1', 'TOC 2', 'TOC 3')) {{
        try {{
            $st = $doc.Styles.Item($sName)
            $st.Font.Name = 'Times New Roman'
            $st.Font.Size = if ($sName -eq 'TOC 1') {{ 9.5 }} else {{ 9.0 }}
            $st.Font.Bold = ($sName -eq 'TOC 1')
            $st.Font.Color = 0
            $st.ParagraphFormat.LineSpacingRule = 0
            $st.ParagraphFormat.SpaceBefore = if ($sName -eq 'TOC 1') {{ 0.5 }} else {{ 0.0 }}
            $st.ParagraphFormat.SpaceAfter = 0.5
        }} catch {{
            Write-Output "WARN_STYLE_$($sName): $($_.Exception.Message)"
        }}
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
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    print(res.stdout.strip())
    if res.stderr.strip():
        print("[WORD STDERR]", res.stderr.strip())
    return "Microsoft Word COM (16.0)"


def run_font_xml_audit(docx_path: Path) -> Dict[str, object]:
    """Scan every <w:rFonts> in document/header/footer XML plus docDefaults & active styles in styles.xml."""
    from lxml import etree

    allowed_fonts = {"Times New Roman", "Courier New"}
    font_attrs = (qn("w:ascii"), qn("w:hAnsi"), qn("w:cs"), qn("w:eastAsia"))
    theme_attrs = (qn("w:asciiTheme"), qn("w:hAnsiTheme"), qn("w:cstheme"), qn("w:eastAsiaTheme"))

    content_fonts: Set[str] = set()
    style_fonts: Set[str] = set()
    theme_hits: List[str] = []
    disallowed_locations: List[str] = []

    active_style_ids = {
        "Normal", "Heading1", "Heading2", "Heading3",
        "TOC1", "TOC2", "TOC3", "TableofFigures", "Caption",
        "FigureCaption", "TableCaption", "Hyperlink", "FollowedHyperlink",
        "Header", "Footer", "DefaultParagraphFont", "TOCHeading",
    }
    active_style_names = {
        "Normal", "Heading 1", "Heading 2", "Heading 3",
        "TOC 1", "TOC 2", "TOC 3", "Table of Figures", "Caption",
        "FigureCaption", "TableCaption", "Hyperlink", "FollowedHyperlink",
        "Header", "Footer", "Default Paragraph Font", "TOC Heading",
    }

    with zipfile.ZipFile(docx_path, "r") as zf:
        content_parts = [
            name for name in zf.namelist()
            if name == "word/document.xml"
            or re.fullmatch(r"word/(header|footer)\d+\.xml", name)
        ]
        for part in sorted(content_parts):
            root = etree.fromstring(zf.read(part))
            for rf in root.iter(qn("w:rFonts")):
                for attr in font_attrs:
                    val = rf.get(attr)
                    if val:
                        content_fonts.add(val)
                        if val not in allowed_fonts:
                            disallowed_locations.append(f"{part}:{val}")
                for tattr in theme_attrs:
                    tval = rf.get(tattr)
                    if tval:
                        theme_hits.append(f"{part}:{tattr.split('}')[-1]}={tval}")

        if "word/styles.xml" in zf.namelist():
            sroot = etree.fromstring(zf.read("word/styles.xml"))
            doc_def = sroot.find(qn("w:docDefaults"))
            if doc_def is not None:
                for rf in doc_def.iter(qn("w:rFonts")):
                    for attr in font_attrs:
                        val = rf.get(attr)
                        if val:
                            style_fonts.add(val)
                            if val not in allowed_fonts:
                                disallowed_locations.append(f"styles.xml:docDefaults:{val}")
                    for tattr in theme_attrs:
                        tval = rf.get(tattr)
                        if tval:
                            theme_hits.append(f"styles.xml:docDefaults:{tattr.split('}')[-1]}={tval}")

            for st_el in sroot.findall(qn("w:style")):
                st_id = st_el.get(qn("w:styleId")) or ""
                name_el = st_el.find(qn("w:name"))
                st_name = name_el.get(qn("w:val")) if name_el is not None else ""
                if st_id in active_style_ids or st_name in active_style_names:
                    for rf in st_el.iter(qn("w:rFonts")):
                        for attr in font_attrs:
                            val = rf.get(attr)
                            if val:
                                style_fonts.add(val)
                                if val not in allowed_fonts:
                                    disallowed_locations.append(f"styles.xml:{st_name or st_id}:{val}")
                        for tattr in theme_attrs:
                            tval = rf.get(tattr)
                            if tval:
                                theme_hits.append(f"styles.xml:{st_name or st_id}:{tattr.split('}')[-1]}={tval}")

    all_fonts = sorted(content_fonts | style_fonts)
    disallowed_fonts = sorted((content_fonts | style_fonts) - allowed_fonts)
    return {
        "content_fonts": sorted(content_fonts),
        "active_style_fonts": sorted(style_fonts),
        "all_fonts": all_fonts,
        "disallowed_fonts": disallowed_fonts,
        "disallowed_locations": disallowed_locations[:25],
        "theme_attr_hits": theme_hits[:25],
        "font_audit_pass": (len(disallowed_fonts) == 0 and len(theme_hits) == 0),
    }


def run_programmatic_audit(docx_path: Path) -> Dict[str, object]:
    evidence = json.loads((PIPELINE_DIR / "evidence_citation_map.json").read_text(encoding="utf-8"))
    doc = Document(str(docx_path))

    # 1. Media count in zip
    with zipfile.ZipFile(docx_path, "r") as zf:
        media_entries = [
            (info.filename, info.file_size)
            for info in zf.infolist()
            if info.filename.startswith("word/media/") and info.file_size > 0
        ]
        settings_xml = zf.read("word/settings.xml").decode("utf-8", errors="ignore")

    # 2. Gather full text (body + tables) split into before-References and References
    all_texts: List[str] = []
    body_before_refs: List[str] = []
    refs_texts: List[str] = []
    in_refs = False
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        all_texts.append(t)
        if t == "REFERENCES":
            in_refs = True
            continue
        if t.startswith("APPENDIX A"):
            in_refs = False
        if in_refs:
            refs_texts.append(t)
        else:
            body_before_refs.append(t)
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                ct = cell.text.strip()
                if ct:
                    all_texts.append(ct)
                    body_before_refs.append(ct)

    full_text = "\n".join(all_texts)
    body_text = "\n".join(body_before_refs)

    # 3. Placeholder check
    placeholder_patterns = [r"\bTODO\b", r"\bTBD\b", r"\bINSERT\b", r"\bLorem\b", r"\[XX\]", r"\?\?\?"]
    placeholder_hits: List[str] = []
    for pat in placeholder_patterns:
        for m in re.finditer(pat, full_text):
            placeholder_hits.append(m.group(0))

    # 4. Citation F1
    cited_ids: Set[int] = {int(m.group(1)) for m in re.finditer(r"\[(\d+)\]", body_text)}
    ref_ids: Set[int] = {int(r["id"]) for r in evidence["ieee_references"]}
    tp = len(cited_ids & ref_ids)
    fp = len(cited_ids - ref_ids)
    fn = len(ref_ids - cited_ids)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0

    # 5. Claim-to-Evidence tokens
    required_tokens = [
        "52", "195", "165", "30", "1,500", "66.7%", "93.3%",
        "3,670.3", "3,748.0", "77.05", "207", "7424eaf2", "Q30535", "2026",
        "INAT_000459", "0.2973", "95.47", "0.8515", "job-f46d05f0c698a5",
    ]
    missing_tokens = [tok for tok in required_tokens if tok not in full_text]
    forbidden_terms = ["2024 – 2025", "2024-2025", "Aug - Dec 2025", "August 2025"]
    forbidden_hits = [ft for ft in forbidden_terms if ft in full_text]

    # 6. XML section & table checks
    secs = doc.sections
    sec_checks = {
        "section_count": len(secs),
        "sec2_header_unlinked": not secs[1].header.is_linked_to_previous if len(secs) > 1 else False,
        "sec2_footer_unlinked": not secs[1].footer.is_linked_to_previous if len(secs) > 1 else False,
        "sec3_header_unlinked": not secs[2].header.is_linked_to_previous if len(secs) > 2 else False,
        "sec3_footer_unlinked": not secs[2].footer.is_linked_to_previous if len(secs) > 2 else False,
        "sec2_pgnum": secs[1]._sectPr.find(qn("w:pgNumType")).attrib if len(secs) > 1 and secs[1]._sectPr.find(qn("w:pgNumType")) is not None else {},
        "sec3_pgnum": secs[2]._sectPr.find(qn("w:pgNumType")).attrib if len(secs) > 2 and secs[2]._sectPr.find(qn("w:pgNumType")) is not None else {},
        "update_fields_xml": "updateFields" in settings_xml,
    }

    # Check content tables (multi-column) vs boxed algorithms (1-column, 2-row)
    styled_tables = 0
    styled_tables_ok = 0
    algorithm_boxes = 0
    algorithm_boxes_ok = 0
    for tbl in doc.tables:
        if len(tbl.rows) < 2:
            continue
        r0 = tbl.rows[0]
        shd0 = r0.cells[0]._tc.find(".//" + qn("w:shd"))
        if shd0 is not None and shd0.get(qn("w:fill")) == "000000":
            has_hdr = r0._tr.find("./" + qn("w:trPr") + "/" + qn("w:tblHeader")) is not None
            all_cant_split = all(
                r._tr.find("./" + qn("w:trPr") + "/" + qn("w:cantSplit")) is not None
                for r in tbl.rows
            )
            if len(tbl.columns) == 1 and len(tbl.rows) == 2:
                algorithm_boxes += 1
                p0_pr = r0.cells[0].paragraphs[0]._p.find(qn("w:pPr"))
                has_keep_next = p0_pr is not None and p0_pr.find(qn("w:keepNext")) is not None
                if (not has_hdr) and all_cant_split and has_keep_next:
                    algorithm_boxes_ok += 1
            else:
                styled_tables += 1
                if has_hdr and all_cant_split:
                    styled_tables_ok += 1

    # Phase R2.1 checks: VKOS acronym expansion, unparsed markup, disallowed math glyphs, font XML audit
    vkos_oversearch_title_hits = len(re.findall(r"Visual Knowledge Over-Search", full_text))
    vkos_opportunity_hits = len(re.findall(r"Visual Knowledge Opportunity Score", full_text))
    unparsed_markup_hits = re.findall(r"(?:mono\{|\*\*\{|_\{|\^\{)", full_text)
    disallowed_math_glyph_hits = re.findall(r"[\u211d\u1d40\u2081\u2082]", full_text)
    font_audit = run_font_xml_audit(docx_path)

    return {
        "media_count": len(media_entries),
        "media_entries": media_entries,
        "placeholder_hits": placeholder_hits,
        "cited_ids": sorted(cited_ids),
        "ref_ids": sorted(ref_ids),
        "citation_f1": round(f1, 4),
        "missing_evidence_tokens": missing_tokens,
        "forbidden_date_hits": forbidden_hits,
        "vkos_oversearch_title_hits": vkos_oversearch_title_hits,
        "vkos_opportunity_hits": vkos_opportunity_hits,
        "unparsed_markup_hits": unparsed_markup_hits,
        "disallowed_math_glyph_hits": disallowed_math_glyph_hits,
        "font_audit": font_audit,
        "sec_checks": sec_checks,
        "styled_tables": styled_tables,
        "styled_tables_ok": styled_tables_ok,
        "algorithm_boxes": algorithm_boxes,
        "algorithm_boxes_ok": algorithm_boxes_ok,
    }


def post_com_ensure_xml_flags(docx_path: Path) -> None:
    """Re-ensure <w:updateFields w:val='true'/>, explicit decimal fmt, and strip Word COM *Theme rFonts."""
    from docx.oxml import OxmlElement

    doc = Document(str(docx_path))
    settings_el = doc.settings.element
    for old in settings_el.findall(qn("w:updateFields")):
        settings_el.remove(old)
    uf = OxmlElement("w:updateFields")
    uf.set(qn("w:val"), "true")
    settings_el.append(uf)

    if len(doc.sections) >= 3:
        sec3_pr = doc.sections[2]._sectPr
        pg = sec3_pr.find(qn("w:pgNumType"))
        if pg is None:
            pg = OxmlElement("w:pgNumType")
            sec3_pr.append(pg)
        pg.set(qn("w:fmt"), "decimal")
        pg.set(qn("w:start"), "1")

    # Replace any Word-COM-reintroduced *Theme attributes on rFonts with explicit Times New Roman
    theme_attrs = (qn("w:asciiTheme"), qn("w:hAnsiTheme"), qn("w:cstheme"), qn("w:eastAsiaTheme"))
    font_attrs = (qn("w:ascii"), qn("w:hAnsi"), qn("w:cs"), qn("w:eastAsia"))

    def _clean_tree_rfonts(root_el) -> None:
        for rf in root_el.iter(qn("w:rFonts")):
            had_theme = False
            for ta in theme_attrs:
                if ta in rf.attrib:
                    del rf.attrib[ta]
                    had_theme = True
            existing = {rf.get(fa) for fa in font_attrs if rf.get(fa)}
            target_font = "Courier New" if existing == {"Courier New"} else "Times New Roman"
            if had_theme or not existing:
                for fa in font_attrs:
                    rf.set(fa, target_font)

    _clean_tree_rfonts(doc.element)
    for sec in doc.sections:
        _clean_tree_rfonts(sec.header._element)
        _clean_tree_rfonts(sec.footer._element)
    _clean_tree_rfonts(doc.styles.element)

    doc.save(str(docx_path))


def render_pdf_pages(pdf_path: Path, out_dir: Path) -> Dict[str, object]:
    """Count pages, locate key landmarks accurately (skipping front matter for chapters/figures), and rasterize."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        try:
            old.unlink()
        except PermissionError:
            pass

    pdf = pdfium.PdfDocument(str(pdf_path))
    total_pages = len(pdf)
    page_texts: List[str] = []
    page_summaries = []
    for idx in range(total_pages):
        txt = pdf[idx].get_textpage().get_text_range()
        page_texts.append(txt)
        body_lines = [
            ln.strip()
            for ln in txt.splitlines()
            if ln.strip()
            and "Scriptify: Open-World" not in ln
            and "Department of Computer Applications, PES University" not in ln
        ]
        page_summaries.append((idx + 1, " | ".join(body_lines[:2])[:95]))

    # Find Section 3 start (Chapter 1 actual page — first page with running header + CHAPTER 1)
    ch1_idx = 0
    for idx, txt in enumerate(page_texts):
        if "CHAPTER 1: INTRODUCTION" in txt and "Page 1" in txt:
            ch1_idx = idx
            break

    landmarks: Dict[str, int] = {
        "title_page": 1,
        "certificate_page": 2,
        "ch1_page": ch1_idx + 1,
    }
    for idx in range(ch1_idx):
        if "TABLE OF CONTENTS" in page_texts[idx] and "toc_page" not in landmarks:
            landmarks["toc_page"] = idx + 1

    body_targets = {
        "table_4_1": "Table 4.1:",
        "table_4_2": "Table 4.2:",
        "alg_6_1": "Algorithm 6.1:",
        "alg_6_2": "Algorithm 6.2:",
        "table_7_1": "Table 7.1:",
        "table_7_2": "Table 7.2:",
        "table_8_2": "Table 8.2:",
        "appendix_a": "APPENDIX A:",
    }
    for idx in range(ch1_idx, total_pages):
        txt = page_texts[idx]
        for key, needle in body_targets.items():
            if key not in landmarks and needle in txt:
                landmarks[key] = idx + 1

    # Phase R2.1 targeted visual inspection pages + dynamic landmarks
    explicit_r21_pages = [5, 6, 8, 9, 16, 18, 24, 25, 26, 28, 29, 35, 40, 41]
    pages_to_render = sorted(
        {p for p in explicit_r21_pages if 1 <= p <= total_pages}
        | set(landmarks.values())
    )
    rendered_files = []
    for pno in pages_to_render:
        page = pdf[pno - 1]
        bmp = page.render(scale=1.5)
        pil_img = bmp.to_pil()
        out_png = out_dir / f"page_{pno:02d}.png"
        pil_img.save(str(out_png))
        rendered_files.append(str(out_png))
    pdf.close()

    # Check for blank pages (0 body lines)
    blank_pages = [pno for pno, head in page_summaries if not head.strip()]

    return {
        "total_pages": total_pages,
        "blank_pages": blank_pages,
        "landmarks": landmarks,
        "page_summaries": page_summaries,
        "rendered_files": rendered_files,
    }


def main() -> int:
    converter = export_pdf_via_word_com(DOCX_PATH, PDF_PATH)
    post_com_ensure_xml_flags(DOCX_PATH)
    audit = run_programmatic_audit(DOCX_PATH)
    pdf_info = render_pdf_pages(PDF_PATH, RENDER_DIR)

    report = {
        "converter": converter,
        "audit": audit,
        "pdf": {
            "total_pages": pdf_info["total_pages"],
            "blank_pages": pdf_info["blank_pages"],
            "landmarks": pdf_info["landmarks"],
            "rendered_files": pdf_info["rendered_files"],
        },
    }
    print(json.dumps(report, indent=2, default=str))
    print("\n=== PAGE MAP ===")
    for pno, head in pdf_info["page_summaries"]:
        print(f"P{pno:02d}: {head}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
