# Scriptify Phase R2 / R2.1 — Stage 4 Autorater, Font XML & Visual PDF Audit Log

> **Audit Date:** 2026-11-28 (Phase R2.1 Final Pass)  
> **Deliverable `.docx`:** `docs/report/output/Scriptify_Capstone_Phase1_Report.docx` (`8,009,000 B` pre-COM / updated live via Word COM)  
> **Verification `.pdf`:** `docs/report/output/Scriptify_Capstone_Phase1_Report_preview.pdf`  
> **PDF Converter Used:** Microsoft Word COM (`Word.Application` 16.0 — live `TablesOfContents.Update()` + `Fields.Update()` + `ExportAsFixedFormat(17)`)  
> **Final Rendered Page Count:** **41 A4 Pages** *(Strictly within target `38–42` pages; `0` blank pages)*

---

## 1. Automated Gate Scorecard (Phase R2.1 Final Pass)

| # | Quality Gate | Measured Result | Target / Lock | Status |
|---|---|---|---|---|
| 1 | Embedded Unique Media Assets (`word/media/*`) | `16 / 16` non-zero PNGs (`Pesu_logo.png` + `fig_5_1`..`fig_6_6` + `ss_01`..`ss_07`) | `16 / 16` | **PASS** |
| 2 | Placeholder & Stub Scan (`TODO`, `TBD`, `INSERT`, `Lorem`, `[XX]`, `???`) | `0` hits | `0` | **PASS** |
| 3 | Citation Integrity (`F1` across in-text `[k]` vs. References `[1]`–`[12]`) | `F1 = 1.0000` (all `12/12` cited in body; `0` undefined IDs) | `1.00` | **PASS** |
| 4 | Claim-to-Evidence Token Cross-Check (`evidence_citation_map.json`) | `19 / 19` required tokens matched verbatim (`52`, `195`, `165`, `30`, `1,500`, `66.7%`, `93.3%`, `3,670.3`, `3,748.0`, `77.05`, `207`, `7424eaf2`, `Q30535`, `2026`, `INAT_000459`, `0.2973`, `95.47`, `0.8515`, `job-f46d05f0c698a5`) | `0` missing | **PASS** |
| 5 | Date Anchor Guard (Academic Term `August 2026 – December 2026`) | `0` forbidden `2024`/`2025` term hits | `0` | **PASS** |
| 6 | VKOS Expansion Accuracy (`docs/scriptify_extend.md:65,327`) | `0` `"Visual Knowledge Over-Search"` acronym hits; `3` canonical `"Visual Knowledge Opportunity Score"` expansions (Abstract, Abbreviations, §1.1) | `0` wrong acronym | **PASS** |
| 7 | Full OOXML Font & Theme Audit (`document.xml`, `header*.xml`, `footer*.xml`, `styles.xml` `docDefaults` + active styles, `theme1.xml`) | **ONLY** `["Courier New", "Times New Roman"]`; `0` disallowed fonts (`0` Calibri/Aptos/Cambria/Arial/Segoe UI); `0` `*Theme` attributes | Pure TNR + Courier New | **PASS** |
| 8 | Native Word Subscript/Superscript & Math Glyphs | `0` unparsed markup hits (`mono{`, `**{`, `_{`, `^{`); `0` missing-glyph Unicode math (`ℝ`, `ᵀ`, `₁`, `₂`) | `0` hits | **PASS** |
| 9 | OOXML 3-Section Isolation & Numbering | `3` sections; Sec 2 & Sec 3 headers/footers `unlinked = True`; Sec 2 `lowerRoman start=1`; Sec 3 `decimal start=1`; `<w:updateFields w:val="true"/>` | Exact PESU numbering | **PASS** |
| 10 | Content Tables & Boxed Algorithm Integrity | `13 / 13` multi-column tables (`#000000` header + `tblHeader` + `cantSplit`); `3 / 3` boxed algorithm/command blocks (`#000000` header + `cantSplit` + `keepNext`, NO `tblHeader` duplication) | `100%` | **PASS** |
| 11 | Exact Rendered A4 PDF Page Count | **41 pages** (Sec 1: 3p, Sec 2: 5p `i`–`v`, Sec 3: 33p `Page 1`–`Page 33`, `0` blank pages) | `38–42` pages | **PASS** |
| 12 | Visual PDF Inspection (Phase R2 + Phase R2.1 Target Pages via `pypdfium2` + `read_file`) | Verified `P05`, `P06`, `P08`, `P09`, `P16`, `P18`, `P24`–`P26`, `P28`–`P29`, `P35`, `P40`–`P41`: zero duplicate Algorithm 6.1 header, crisp native math/subscripts, unbroken Table 7.1/8.2/A.1 identifiers, explicit `−∞ (-inf)` | Zero visual defects | **PASS** |

---

## 2. Iterative Refinement Pass Log (Phase R2 + Phase R2.1 Surgical Polish)

| Pass | Rendered PDF Pages | Defects Caught | Surgical Fixes Applied |
|---|---:|---|---|
| **Initial Build (Pass 1)** | `61` | (a) Word `TOC 1`/`TOC 2` inherited `1.5` line spacing expanding TOC to 3 pages; (b) `4.2–5.8"` figure heights created half-empty pages across Ch 5–7; (c) Word COM save stripped `<w:updateFields>` and default `w:fmt="decimal"`; (d) landmark finder matched LOF on page 9. | Added `post_com_ensure_xml_flags()`, fixed body-only landmark indexing, tuned table padding/fonts, calibrated diagram/screenshot max heights, and tightened repetitive prose while keeping 100% of metrics and citations. |
| **Refinement Pass 1 (Pass 2)** | `52` | (a) `TOC 1`/`TOC 2` built-in Word styles still expanded TOC/LOF to 5 pages; (b) Table 8.4 `Words` header wrapped as `Word / s` and Table 8.1 `TC-12` wrapped `=tr / ue`; (c) trailing spillovers on Ch 4, Ch 5, Ch 6, Ch 8. | Formatted built-in Word `TOC 1`–`TOC 3` styles directly inside Word COM before `Update()`, widened Table 8.4 `Words` column (`0.36"` → `0.48"`), cleaned `TC-12` label, tuned Ch 6/7 figure boxes and `8.5 pt` Courier New algorithm blocks. |
| **Refinement Pass 2 (Pass 3)** | `45` → `43` | (a) `doc.add_page_break()` after Algorithm 6.2 created 1 blank page (`P30`); (b) TOC spilled 1 line (`A.2`) onto a 2nd page; (c) Table 8.3 `CM` header wrapped final `P)`. | Replaced `doc.add_page_break()` on chapter headings with `page_break_before = True` (0 blank pages), tightened `TOC 1`/`TOC 2` to `9.5 pt`/`9.0 pt` (single-page TOC `iii`), and widened Table 8.3 `CM` column (`0.76"` → `0.86"`). |
| **Refinement Pass 3 (R2 Final)** | **41** | Zero remaining programmatic or visual defects across all 10 inspected landmark pages (`P01`, `P02`, `P06`, `P09`, `P19`, `P23`, `P31`, `P32`, `P34`, `P36`). | Trimmed remaining 2-line Ch 4 and 4-line Ch 5 spillovers; recompiled and verified `41` pages cleanly inside `38–42`. |
| **Phase R2.1 Surgical Polish** | **41** | (a) `VKOS` expanded as `Visual Knowledge Over-Search`; (b) orphaned/duplicate `Algorithm 6.1` header row at bottom of Arabic Page 17; (c) Unicode `ℝ`/`ᵀ`/`₁`/`₂` in Eqs (6.1)–(6.3) & inline math; (d) `−∞` lacked explicit `(-inf)`; (e) Table 7.1 `knowledge_candidate_count`, Table 8.2 `58/53/51/28/5`, Table A.1 routes & `SCRIPTIFY_PUBLIC_MODE=true` minor wraps; (f) `docDefaults`/active styles/`theme1.xml` explicit TNR audit. | Corrected VKOS to `Visual Knowledge Opportunity Score` (`docs/scriptify_extend.md:65,327`); removed `set_row_header()` + added `keep_with_next=True` on `add_algorithm_block()`; added balanced-brace `add_rich_runs()` with native Word `subscript`/`superscript` and `Courier New` mono spans; locked `docDefaults`, active styles, `theme1.xml`, and Word COM styles strictly to `Times New Roman` + `Courier New`; tuned Table 7.1/8.2/A.1 widths and verified `41` pages (`0` blank) visually. |

---

## 3. Visual Inspection Summary (Final 41-Page PDF — Phase R2 + R2.1)
- **Page 1 (`Title Page`):** Official PESU logo centered, exact `August 2026 – December 2026` term, solo `Prajwal S - (PES1PG25CA154)`, `Dr. Rajani S`, zero header/footer leakage.
- **Page 2 (`Certificate`):** Official PESU logo, verbatim MCA Phase-1 certificate text, Guide (`Dr. Rajani S`), Chairperson (`Dr. Veena S`), and Examiner 1 & 2 signature blocks, zero header/footer leakage.
- **Page 5 (`Abstract`, Roman `ii`) & Page 8 (`Abbreviations`, Roman `v`):** Canonical `Visual Knowledge Opportunity Score (VKOS)` verified in Times New Roman.
- **Page 6 (`Table of Contents`, Roman `iii`):** Single-page pure Times New Roman TOC spanning Chapters 1–9, References, and Appendix A with live Word-calculated Arabic page numbers (`1`–`32`).
- **Page 9 (`Chapter 1`, Arabic `Page 1`):** §1.1 retains lowercase `visual knowledge over-search` as failure mode and introduces `Visual Knowledge Opportunity Score (VKOS)` cleanly; §1.3 renders native `S_vis < 0.18`.
- **Pages 16 & 18 (`Table 4.1` & `Table 4.2`):** Captions sit strictly above tables (`keep_with_next=True`); `FR-08` renders `τ = 0.50` and `S_vis < 0.18`.
- **Pages 24–26 (`Equations 6.1–6.3` & `Algorithms 6.1–6.2`, Arabic `Pages 16–18`):** Native Word subscripts/superscripts (`L₂`, `I_obj`, `I_ctx`, `φ_I`, `φ_T`, `s_lex`..`1_media`, `ΔR = max(0, R(c₁) − R(c₂))`, `z(x) ∈ R²³`, `wᵀ z(x) + b`); ZERO duplicate `Algorithm 6.1` header on Page 17; both algorithms fit cleanly on Page 18 with razor-sharp underscores and `←`/`==`/`>=`.
- **Pages 28–29 (`Table 7.1` & `Table 7.2`, Arabic `Pages 20–21`):** Explicit `−∞ (-inf)` CJK masking sign; all 13 CORE feature keys including `knowledge_candidate_count` and `visual_verification_score` unbroken in Courier New.
- **Page 35 (`Table 8.2` & `Table 8.3`, Arabic `Page 27`):** `58 / 53 / 51 / 28 / 5` unbroken on a single line; `CM (TN/FP/FN/TP)` crisp.
- **Pages 40–41 (`Appendix A`, Arabic `Pages 32–33`):** `Table A.1` routes (`/api/v1/jobs/{job_id}/status`, `/api/v1/jobs/{job_id}/results`) and `SCRIPTIFY_PUBLIC_MODE=true` completely unbroken in uniform Courier New; `Table A.2` and PowerShell reproduction commands fill Page 33 cleanly.
