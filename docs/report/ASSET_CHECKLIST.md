# Scriptify — Phase R1 Asset & Screenshot Capture Checklist

> Use this exact filename checklist before running Phase R2 (final PESU project report assembly). Every diagram PNG, screenshot PNG, and logo path below will be auto-embedded by Phase R2 into the report document.

---

## 1. Diagram PNGs → `docs/report/assets/diagrams/` (8 Required)

Export all 8 figures as crisp **high-resolution PNG** (`300 DPI` / white background, no cut-off edges) into `docs/report/assets/diagrams/`:

| # | Target PNG Filename | Source Spec / File | Authoring Tool |
|---|---|---|---|
| 1 | `fig_5_1_architecture.png` | `docs/report/drawio/fig_5_1_architecture.drawio` | `app.diagrams.net` (File → Export as → PNG, Zoom `200%`, Border `10`) |
| 2 | `fig_5_2_context_block.png` | `docs/report/drawio/fig_5_2_context_block.drawio` | `app.diagrams.net` (Export PNG, Zoom `200%`, Border `10`) |
| 3 | `fig_6_1_ml_process_flow.png` | `docs/report/drawio/fig_6_1_ml_process_flow.drawio` | `app.diagrams.net` (Export PNG, Zoom `200%`, Border `10`) |
| 4 | `fig_6_2_use_case.png` | `docs/report/STARUML_SPECS.md` §Fig 6.2 | **StarUML** (Export Diagram As → PNG, `300 DPI`) |
| 5 | `fig_6_3_class_diagram.png` | `docs/report/STARUML_SPECS.md` §Fig 6.3 | **StarUML** (Export Diagram As → PNG, `300 DPI`) |
| 6 | `fig_6_4_sequence.png` | `docs/report/STARUML_SPECS.md` §Fig 6.4 | **StarUML** (Export Diagram As → PNG, `300 DPI`) |
| 7 | `fig_6_5_activity.png` | `docs/report/STARUML_SPECS.md` §Fig 6.5 | **StarUML** (Export Diagram As → PNG, `300 DPI`) |
| 8 | `fig_6_6_document_structure.png` | `docs/report/drawio/fig_6_6_document_structure.drawio` | `app.diagrams.net` (Export PNG, Zoom `200%`, Border `10`) |

---

## 2. Live UI & Verification Screenshots → `docs/report/assets/screenshots/` (7 Required)

Launch Scriptify cleanly with `start_server.bat` (opens `http://127.0.0.1:8000` with RTX 3060 GPU; do not run simultaneously while benchmarks are executing) and capture cleanly cropped browser/terminal screenshots:

| # | Target PNG Filename | What to Show & Exact Capture Steps |
|---|---|---|
| 1 | `ss_01_studio_desktop.png` | **01 STUDIO** view on desktop (`1440×900` viewport): Left studio rail (`STATUS: READY`, `ENGINE: LOCAL RTX`), selected test image (`data/uploads/download.webp` macaw or vehicle), selected narration style (`YouTube Creator` or `Documentary`), and `Generate Script` button. |
| 2 | `ss_02_pipeline_stages.png` | **02 PIPELINE** view (`13-Stage Pipeline Telemetry`) during or immediately after a run showing `100%` progress, elapsed time, and all 4 band cards (`01–05 Perception & Tracking`, `06–08 Discovery & Resolution`, `09–11 Verification & VKOS Gate`, `12–13 Grounding & Script Generation`). |
| 3 | `ss_03_predictions_vkos.png` | **03 PREDICTIONS** or **04 VKOS & AUDIT** view showing cobalt wireframe bounding boxes on the specimen canvas, `Verified Knowledge Shelf` (or `ENRICH` / `SKIP` entity table), OR the `0.00–1.00` VKOS threshold ruler (`0.50`) + `13 CORE` feature grid (`UNCALIBRATED_PILOT_ESTIMATE`). *(If helpful, ensure the selected object & Wikidata QID match cleanly.)* |
| 4 | `ss_04_script_output.png` | **01 STUDIO** Hero Script Paper Sheet populated after an `ENRICH` run (`Qwen2.5-VL-3B-Instruct`, style badge, word count badge, formatted `[Visual Cue: ...]` beats + grounded Wikidata facts, `Copy Script` & `Download .txt`). |
| 5 | `ss_05_mobile_ui.png` | **Mobile responsive view** (`390×844` iPhone/DevTools viewport on `http://127.0.0.1:8000` or live `*.trycloudflare.com` tunnel from `start_public.bat`) showing the compact mobile top navigation bar and stacked Studio/Script output cleanly without horizontal overflow. |
| 6 | `ss_06_labeling_ui.png` | **Phase D1 Local Visual Labeling UI** (`.\.venv\Scripts\python.exe experiments\label_vkos_ui.py` at `http://127.0.0.1:8001` — local-only) showing the split-screen annotation workspace (`ENRICH` / `SKIP` / `Undo`, DEV sample metadata, companion OpenCLIP/Wikidata scores, and `170` DEV pool counter). Close the labeling server after screenshot capture. |
| 7 | `ss_07_pytest_52_pass.png` | **PowerShell terminal screenshot** showing clean completion of `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v` ending with `================= 52 passed, 29 warnings in ... =================` and frozen `vkos_baseline_pipeline.joblib` SHA-256 verification. |

---

## 3. Official PES University Logo → `docs/report/assets/pesu_logo.png`

Neither `D:\My Drive\Scriptify` nor `D:\My Drive\Visual2Script\docs` currently contains a `.docx` guidelines template or `pesu_logo.png` file. Before Phase R2 builds the final Word/PDF report:

1. **If you have the official PESU Capstone Project Guidelines `.docx` on your PC**, extract the embedded logo image directly without quality loss:
   ```powershell
   # Run from any temporary folder (replace path to your guidelines.docx)
   Expand-Archive -Path "C:\path\to\PESU_Guidelines.docx" -DestinationPath "$env:TEMP\pesu_docx_extract" -Force
   Get-ChildItem "$env:TEMP\pesu_docx_extract\word\media"
   ```
   Copy the matching logo image from `word\media\` to `D:\My Drive\Scriptify\docs\report\assets\pesu_logo.png`.
2. **Otherwise**, save the official transparent/white-background **PES University** emblem PNG manually to:
   `D:\My Drive\Scriptify\docs\report\assets\pesu_logo.png`
