# Scriptify

Scriptify is a multimodal creator-assistance and documentary narration system built around selective, visually grounded knowledge enrichment. It analyzes images and videos through a staged perception, entity resolution, visual verification, and gating pipeline before generating narration scripts with full provenance tracking.

Project status: Phase 1 core pipeline, web interface, and test suites are in place. Phase 2 development is currently in progress.

## Architecture

The end-to-end pipeline in `scriptify/pipeline/runner.py` orchestrates the following stages:

1. Media ingestion and keyframe sampling (`scriptify/pipeline/ingestion.py`).
2. Multimodal perception with open-vocabulary object detection (Grounding DINO), multi-object tracking (ByteTrack), and OCR (EasyOCR) (`scriptify/perception/`).
3. Perceptual evidence fusion and grounded candidate generation (`scriptify/candidates/`).
4. Wikidata entity retrieval with local caching (`scriptify/retrieval/`).
5. Multi-signal entity resolution (`scriptify/resolution/`).
6. Dual-crop visual verification with OpenCLIP (`scriptify/verification/`).
7. Visual Knowledge Optimization Score (VKOS) feature extraction and tripartite decision gating (`ENRICH`, `SKIP`, `UNKNOWN`) (`scriptify/vkos/`).
8. Selective factual enrichment when approved by the gate (`scriptify/pipeline/runner.py`).
9. Grounded script generation via Qwen2.5-VL-3B-Instruct with deterministic grounded fallback (`scriptify/generation/`).
10. Structured output and provenance assembly served through the FastAPI backend and web interface (`scriptify/api/`, `scriptify/web/`, `scriptify/jobs/`, `scriptify/execution/`).

## Tech Stack

- Backend and API: Python 3.11+, FastAPI, Uvicorn, Pydantic, Jinja2, httpx
- Computer Vision and Perception: PyTorch, OpenCV, Pillow, Grounding DINO, ByteTrack, EasyOCR, OpenCLIP
- Knowledge and Gating: Wikidata API, scikit-learn, joblib, pandas, NumPy
- Script Generation: Qwen2.5-VL-3B-Instruct (Transformers) with deterministic fallback templates
- Execution Backends: Local GPU, Local CPU, and Kaggle remote execution adapter
- Testing: pytest, pytest-asyncio

## Repository Structure

- `scriptify/` - Core application package (API, web UI, pipeline, perception, candidates, retrieval, resolution, verification, VKOS gate, generation, execution backends, job manager, schemas)
- `tests/` - Unit, integration, negative, and end-to-end test suites
- `experiments/` - Offline VKOS labeling utilities, training/evaluation scripts, and ablation benchmark runners
- `tools/` - Verification utilities and Kaggle worker scripts
- `scripts/` - Helper scripts for public tunnel launch
- `docs/` - Architecture notes, audits, handoff state, and Capstone Phase 1 documentation assets

## Setup

1. Create and activate a Python 3.11+ virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install base dependencies:

```bash
pip install -r requirements.txt
```

For local GPU perception and vision-language inference, install PyTorch (with CUDA as appropriate for your GPU) along with `transformers`, `accelerate`, `open_clip_torch`, `easyocr`, `supervision`, and `bitsandbytes`.

3. Configure environment variables:

```bash
copy .env.example .env
```

Edit `.env` locally to set execution backend, model cache paths, and any optional credentials. Never commit `.env` or credential files.

## Running Locally

Start the FastAPI web server directly:

```bash
uvicorn scriptify.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Or on Windows, launch using the provided script:

```bat
start_server.bat
```

Health diagnostics are exposed at `GET /api/v1/health`, and the web UI is served at `http://127.0.0.1:8000`.

## Verification

Run the test suite with pytest:

```bash
pytest tests/unit/ tests/negative/ -v
```

## License

MIT License. See [LICENSE](LICENSE) for details.
