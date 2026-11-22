// Scriptify "Kiln Shelf" Client Application (Zero-Dependency Vanilla JS, XSS & CSP Safe)
document.addEventListener("DOMContentLoaded", () => {
  // =========================================================================
  // Constants & Canonical 13-Stage Definitions
  // =========================================================================
  const MAX_UPLOAD_MB = 100;
  const ALLOWED_EXTENSIONS = new Set([
    ".jpg", ".jpeg", ".png", ".webp",
    ".mp4", ".mov", ".avi", ".mkv", ".webm",
  ]);
  const VIDEO_EXTENSIONS = new Set([".mp4", ".mov", ".avi", ".mkv", ".webm"]);
  const STRICT_QID_RE = /^Q\d+$/i;
  const PANNING_KEYFRAME_RATIOS = [0.05, 0.22, 0.40, 0.58, 0.76, 0.92];

  const STYLE_LABELS = {
    youtube_creator: "YOUTUBE CREATOR",
    instagram_reel: "INSTAGRAM REEL",
    documentary_narration: "DOCUMENTARY",
    cinematic_overview: "CINEMATIC OVERVIEW",
  };

  const PIPELINE_BANDS = [
    {
      title: "01–05 Perception & Tracking",
      stages: [
        { num: "01", key: "ingestion", name: "Media Ingestion" },
        { num: "02", key: "detection", name: "Object Detection" },
        { num: "03", key: "tracking", name: "Multi-Object Tracking" },
        { num: "04", key: "ocr", name: "Scene OCR Extraction" },
        { num: "05", key: "fusion", name: "Evidence Fusion" },
      ],
    },
    {
      title: "06–08 Discovery & Resolution",
      stages: [
        { num: "06", key: "candidates", name: "Candidate Generation" },
        { num: "07", key: "retrieval", name: "Wikidata Retrieval" },
        { num: "08", key: "resolution", name: "Entity Resolution" },
      ],
    },
    {
      title: "09–11 Verification & VKOS Gate",
      stages: [
        { num: "09", key: "verification", name: "OpenCLIP Verification" },
        { num: "10", key: "vkos_features", name: "VKOS 13-Feature Extract" },
        { num: "11", key: "vkos_gate", name: "Tripartite Decision Gate" },
      ],
    },
    {
      title: "12–13 Grounding & Script Generation",
      stages: [
        { num: "12", key: "enrichment", name: "Selective Enrichment" },
        { num: "13", key: "generation", name: "VLM Script & Provenance" },
      ],
    },
  ];

  // =========================================================================
  // DOM References
  // =========================================================================
  const bodyEl = document.body;
  const navBtns = Array.from(document.querySelectorAll(".rail-nav-btn[data-view]"));
  const viewPanels = Array.from(document.querySelectorAll(".view-panel[data-panel]"));

  const navPipelineMeta = document.getElementById("navPipelineMeta");
  const navPredMeta = document.getElementById("navPredMeta");
  const navVkosMeta = document.getElementById("navVkosMeta");
  const railStatusDot = document.getElementById("railStatusDot");
  const railStatusText = document.getElementById("railStatusText");
  const railEngineText = document.getElementById("railEngineText");
  const accessTokenInput = document.getElementById("accessTokenInput");

  // Page 01: Studio
  const topbarBackendText = document.getElementById("topbarBackendText");
  const topbarVkosStamp = document.getElementById("topbarVkosStamp");
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  const uploadEmptyState = document.getElementById("uploadEmptyState");
  const uploadSelectedState = document.getElementById("uploadSelectedState");
  const uploadThumbFrame = document.getElementById("uploadThumbFrame");
  const uploadFileName = document.getElementById("uploadFileName");
  const uploadFileType = document.getElementById("uploadFileType");
  const uploadFileSize = document.getElementById("uploadFileSize");
  const clearFileBtn = document.getElementById("clearFileBtn");

  const styleCards = Array.from(document.querySelectorAll(".style-card[data-style]"));
  const submitBtn = document.getElementById("submitBtn");
  const backendSelect = document.getElementById("backendSelect");
  const forceFallbackCheck = document.getElementById("forceFallbackCheck");

  const studioErrorBanner = document.getElementById("studioErrorBanner");
  const studioErrorText = document.getElementById("studioErrorText");
  const dismissErrorBtn = document.getElementById("dismissErrorBtn");

  const progressContainer = document.getElementById("progressContainer");
  const progressPct = document.getElementById("progressPct");
  const progressStage = document.getElementById("progressStage");
  const progressFill = document.getElementById("progressFill");
  const watchStagesBtn = document.getElementById("watchStagesBtn");

  const scriptStyleBadge = document.getElementById("scriptStyleBadge");
  const scriptWordBadge = document.getElementById("scriptWordBadge");
  const scriptDurationBadge = document.getElementById("scriptDurationBadge");
  const scriptModelBadge = document.getElementById("scriptModelBadge");
  const formatFormattedBtn = document.getElementById("formatFormattedBtn");
  const formatRawBtn = document.getElementById("formatRawBtn");
  const copyScriptBtn = document.getElementById("copyScriptBtn");
  const downloadScriptBtn = document.getElementById("downloadScriptBtn");
  const scriptOutput = document.getElementById("scriptOutput");

  // Page 02: Pipeline
  const pipelineStatusStamp = document.getElementById("pipelineStatusStamp");
  const pipelinePctText = document.getElementById("pipelinePctText");
  const pipelineElapsedText = document.getElementById("pipelineElapsedText");
  const pipelineActiveStageText = document.getElementById("pipelineActiveStageText");
  const pipelineJobIdText = document.getElementById("pipelineJobIdText");
  const pipelineProgressFill = document.getElementById("pipelineProgressFill");
  const pipelineBandsContainer = document.getElementById("pipelineBandsContainer");

  // Page 03: Predictions
  const predSummaryStamp = document.getElementById("predSummaryStamp");
  const mediaStageTitle = document.getElementById("mediaStageTitle");
  const overlayBtns = Array.from(document.querySelectorAll("#overlayModeControl .seg-btn[data-overlay]"));
  const previewMediaContainer = document.getElementById("previewMediaContainer");
  const keyframeStrip = document.getElementById("keyframeStrip");
  const knowledgeCountNote = document.getElementById("knowledgeCountNote");
  const knowledgeShelfContent = document.getElementById("knowledgeShelfContent");
  const hideUnknownToggle = document.getElementById("hideUnknownToggle");
  const entitiesTableBody = document.getElementById("entitiesTableBody");

  // Page 04: VKOS & Audit
  const vkosCard = document.getElementById("vkosCard");
  const vkosCalibrationBadge = document.getElementById("vkosCalibrationBadge");
  const vkosDecisionText = document.getElementById("vkosDecisionText");
  const vkosDecisionStamp = document.getElementById("vkosDecisionStamp");
  const vkosProbText = document.getElementById("vkosProbText");
  const vkosRulerFill = document.getElementById("vkosRulerFill");
  const vkosReasonText = document.getElementById("vkosReasonText");
  const vkosFeatureCountNote = document.getElementById("vkosFeatureCountNote");
  const vkosFeaturesGrid = document.getElementById("vkosFeaturesGrid");
  const provVersionNote = document.getElementById("provVersionNote");
  const provDetails = document.getElementById("provDetails");
  const provToggle = document.getElementById("provToggle");
  const provToggleArrow = document.getElementById("provToggleArrow");
  const provBody = document.getElementById("provBody");
  const copyJsonBtn = document.getElementById("copyJsonBtn");
  const rawJsonPre = document.getElementById("rawJsonPre");

  // =========================================================================
  // Application State
  // =========================================================================
  let activeView = "studio";
  let selectedFile = null;
  let activeObjectUrl = null;
  let selectedStyle = "documentary_narration";
  let scriptFormatMode = "formatted";
  let overlayMode = "key"; // "key" | "all" | "clean"
  let activeKeyframeFilter = "all"; // "all" | "kf0" | ...
  let activeJobId = null;
  let lastResultData = null;
  let pollInterval = null;
  let elapsedInterval = null;
  let runStartMs = null;
  let stageCardsMap = new Map();
  let mediaResizeObserver = null;

  // =========================================================================
  // Safe DOM & Formatting Utilities
  // =========================================================================
  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function buildAuthHeaders() {
    const headers = {};
    if (accessTokenInput && accessTokenInput.value.trim()) {
      headers["X-Access-Token"] = accessTokenInput.value.trim();
    }
    return headers;
  }

  function getFileExtension(name) {
    const idx = String(name || "").lastIndexOf(".");
    return idx >= 0 ? String(name).slice(idx).toLowerCase() : "";
  }

  function isVideoFile(file) {
    if (!file) return false;
    if (file.type && file.type.startsWith("video/")) return true;
    return VIDEO_EXTENSIONS.has(getFileExtension(file.name));
  }

  function showError(msg) {
    studioErrorText.textContent = String(msg || "An unexpected error occurred.");
    studioErrorBanner.classList.remove("is-hidden");
  }

  function hideError() {
    studioErrorBanner.classList.add("is-hidden");
    studioErrorText.textContent = "";
  }

  function updateEngineIndicators() {
    const backend = backendSelect ? backendSelect.value : (bodyEl.dataset.defaultBackend || "local_gpu");
    const fallbackOnly = Boolean(forceFallbackCheck && forceFallbackCheck.checked);

    if (topbarBackendText) {
      if (backend === "local_gpu") topbarBackendText.textContent = "GPU";
      else if (backend === "local_cpu") topbarBackendText.textContent = "CPU";
      else topbarBackendText.textContent = "KAGGLE";
    }

    if (railEngineText) {
      if (fallbackOnly) {
        railEngineText.textContent = "FALLBACK";
      } else if (backend === "local_gpu") {
        railEngineText.textContent = "LOCAL RTX";
      } else if (backend === "local_cpu") {
        railEngineText.textContent = "LOCAL CPU";
      } else {
        railEngineText.textContent = "KAGGLE";
      }
    }
  }

  function setRailStatus(stateLabel, mode) {
    if (railStatusText) railStatusText.textContent = stateLabel;
    if (railStatusDot) {
      railStatusDot.classList.remove("is-running", "is-offline");
      if (mode === "running") railStatusDot.classList.add("is-running");
      else if (mode === "offline") railStatusDot.classList.add("is-offline");
    }
  }

  function setStamp(el, text, variant) {
    if (!el) return;
    el.textContent = text;
    el.className = "stamp";
    if (variant) el.classList.add(`stamp--${variant}`);
  }

  function formatModelDisplayName(prov, scriptObj) {
    const vlm = (prov && prov.vlm_model) ? String(prov.vlm_model) : "";
    const method = (scriptObj && scriptObj.generation_method) ? String(scriptObj.generation_method) : "";
    if (vlm.includes("Qwen2.5-VL-3B")) return "Qwen2.5-VL-3B-Instruct";
    if (vlm.includes("gemini")) return vlm;
    if (vlm === "deterministic_grounded_fallback" || method.includes("fallback")) return "Deterministic Fallback";
    return vlm || method || "Grounded Engine";
  }

  // =========================================================================
  // 4-Page Single-Page Navigation
  // =========================================================================
  function switchView(targetView) {
    activeView = targetView;
    navBtns.forEach((btn) => {
      const active = btn.dataset.view === targetView;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    viewPanels.forEach((panel) => {
      panel.classList.toggle("is-active", panel.dataset.panel === targetView);
    });

    if (targetView === "predictions") {
      requestAnimationFrame(() => drawBoundingBoxes());
    }
  }

  navBtns.forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  if (watchStagesBtn) {
    watchStagesBtn.addEventListener("click", () => switchView("pipeline"));
  }

  // =========================================================================
  // Page 02: Build Canonical 13-Stage Specimen Grid
  // =========================================================================
  function initPipelineGrid() {
    pipelineBandsContainer.replaceChildren();
    stageCardsMap.clear();

    PIPELINE_BANDS.forEach((band) => {
      const bandEl = createEl("div", "pipeline-band");
      const titleRow = createEl("div", "pipeline-band-title");
      titleRow.appendChild(createEl("span", null, band.title));
      titleRow.appendChild(createEl("span", "mono", `${band.stages.length} STAGES`));
      bandEl.appendChild(titleRow);

      const gridEl = createEl("div", "stage-grid");
      band.stages.forEach((stage) => {
        const card = createEl("div", "stage-card");
        card.dataset.stageNum = stage.num;

        const head = createEl("div", "stage-card-head");
        head.appendChild(createEl("span", "stage-num", stage.num));
        const statusEl = createEl("span", "stage-status", "IDLE");
        head.appendChild(statusEl);
        card.appendChild(head);

        card.appendChild(createEl("div", "stage-name", stage.name));

        const gauge = createEl("div", "tick-gauge");
        const ticks = [];
        for (let i = 0; i < 8; i += 1) {
          const tick = createEl("span", "tick-bar");
          gauge.appendChild(tick);
          ticks.push(tick);
        }
        card.appendChild(gauge);

        const telemetryEl = createEl("div", "stage-telemetry", "Standby");
        card.appendChild(telemetryEl);

        gridEl.appendChild(card);
        stageCardsMap.set(Number(stage.num), {
          card,
          statusEl,
          ticks,
          telemetryEl,
        });
      });

      bandEl.appendChild(gridEl);
      pipelineBandsContainer.appendChild(bandEl);
    });
  }

  function setStageCardState(stageIndex, state, fillTicks, telemetryText) {
    const entry = stageCardsMap.get(stageIndex);
    if (!entry) return;
    entry.card.classList.remove("is-active", "is-done");
    if (state === "ACTIVE") entry.card.classList.add("is-active");
    else if (state === "DONE") entry.card.classList.add("is-done");
    entry.statusEl.textContent = state;
    entry.ticks.forEach((bar, idx) => {
      bar.classList.toggle("is-filled", idx < fillTicks);
    });
    if (telemetryText !== undefined && telemetryText !== null) {
      entry.telemetryEl.textContent = telemetryText;
    }
  }

  function resetPipelineTelemetry() {
    setStamp(pipelineStatusStamp, "IDLE", null);
    pipelinePctText.textContent = "0%";
    pipelineElapsedText.textContent = "0.0s";
    pipelineActiveStageText.textContent = "Idle";
    pipelineJobIdText.textContent = "--";
    pipelineProgressFill.style.width = "0%";
    navPipelineMeta.textContent = "13";

    for (let i = 1; i <= 13; i += 1) {
      setStageCardState(i, "IDLE", 0, "Standby");
    }
  }

  function updatePipelineLiveStages(pct, stageLabel) {
    const safePct = Math.max(0, Math.min(100, Number(pct) || 0));
    const lowerStage = String(stageLabel || "").toLowerCase();

    pipelinePctText.textContent = `${safePct}%`;
    pipelineActiveStageText.textContent = stageLabel || "Running";
    pipelineProgressFill.style.width = `${safePct}%`;
    navPipelineMeta.textContent = `${safePct}%`;
    setStamp(pipelineStatusStamp, "RUNNING", "cobalt");

    // Determine active stage range from backend percentage & stage title
    let activeStart = 1;
    let activeEnd = 1;
    if (safePct >= 100 || lowerStage.includes("completion")) {
      activeStart = 14;
      activeEnd = 14;
    } else if (safePct >= 90 || lowerStage.includes("script") || lowerStage.includes("enrichment")) {
      activeStart = 12;
      activeEnd = 13;
    } else if (safePct >= 80 || lowerStage.includes("vkos")) {
      activeStart = 10;
      activeEnd = 11;
    } else if (safePct >= 70 || lowerStage.includes("openclip") || lowerStage.includes("verif")) {
      activeStart = 9;
      activeEnd = 9;
    } else if (safePct >= 55 || lowerStage.includes("knowledge") || lowerStage.includes("resolution")) {
      activeStart = 7;
      activeEnd = 8;
    } else if (safePct >= 35 || lowerStage.includes("candidate")) {
      activeStart = 6;
      activeEnd = 6;
    } else if (safePct >= 15 || lowerStage.includes("perception")) {
      activeStart = 2;
      activeEnd = 5;
    } else {
      activeStart = 1;
      activeEnd = 1;
    }

    for (let i = 1; i <= 13; i += 1) {
      if (i < activeStart) {
        setStageCardState(i, "DONE", 8, "Completed");
      } else if (i >= activeStart && i <= activeEnd) {
        setStageCardState(i, "ACTIVE", 5, stageLabel || "Executing...");
      } else {
        setStageCardState(i, "IDLE", 0, "Queued");
      }
    }
  }

  function populatePipelineCompleted(data) {
    setStamp(pipelineStatusStamp, "DONE", "ENRICH");
    pipelinePctText.textContent = "100%";
    pipelineActiveStageText.textContent = "Complete";
    pipelineProgressFill.style.width = "100%";
    navPipelineMeta.textContent = "13/13";

    const prov = data.provenance || {};
    if (prov.execution_latency_seconds !== null && prov.execution_latency_seconds !== undefined) {
      pipelineElapsedText.textContent = `${Number(prov.execution_latency_seconds).toFixed(2)}s`;
    }
    pipelineJobIdText.textContent = (data.sample_id || activeJobId || "--").slice(0, 18);

    const objs = data.objects || [];
    const tracks = data.tracks || [];
    const ocr = data.ocr_texts || [];
    const candGen = data.candidate_generation || {};
    const cands = candGen.candidates || [];
    const ranked = data.ranked_entities || [];
    const verifs = data.verification_results || [];
    const feats = prov.vkos_features || {};
    const dec = data.vkos_decision || {};
    const enrich = data.enrichment || null;
    const scriptObj = data.script || {};

    const kfCount = extractKeyframes(objs).length;
    const resolvedMatches = ranked.filter((r) => r.selected_candidate && r.selected_candidate.qid);
    const topResScore = resolvedMatches.length && resolvedMatches[0].resolution_score_best != null
      ? `${(resolvedMatches[0].resolution_score_best * 100).toFixed(0)}%`
      : "none";
    const supportedVerifs = verifs.filter((v) => v.status === "VISUALLY_SUPPORTED");
    const bestClipScore = verifs.reduce((acc, v) => (v.score != null && v.score > acc ? v.score : acc), 0);

    const telemetry = {
      1: `${String(data.modality || "image").toUpperCase()}${kfCount ? ` · ${kfCount} KFs` : ""}`,
      2: `${objs.length} box${objs.length === 1 ? "" : "es"}`,
      3: data.modality === "video" ? `${tracks.length} tracks · ${kfCount} KFs` : "Image mode (N/A)",
      4: `${ocr.length} text token${ocr.length === 1 ? "" : "s"}`,
      5: `${ranked.length} fused group${ranked.length === 1 ? "" : "s"}`,
      6: `${cands.length} prop · ${candGen.method || "visual"}`,
      7: `${ranked.reduce((s, r) => s + (r.candidate_count || 0), 0)} Wikidata hits`,
      8: `${resolvedMatches.length} matched · top ${topResScore}`,
      9: `${supportedVerifs.length} verified · max ${bestClipScore.toFixed(2)}`,
      10: `${Object.keys(feats).length} / 13 CORE`,
      11: `${dec.decision || "UNKNOWN"}${dec.enrich_probability != null ? ` (${dec.enrich_probability.toFixed(2)})` : ""}`,
      12: enrich && enrich.status === "ENRICHED"
        ? `${(enrich.facts || []).length} facts · ${enrich.entity_label || enrich.qid}`
        : "Withheld (abstained)",
      13: `${formatModelDisplayName(prov, scriptObj)} · ${scriptObj.word_count || 0}w`,
    };

    for (let i = 1; i <= 13; i += 1) {
      setStageCardState(i, "DONE", 8, telemetry[i]);
    }
  }

  // =========================================================================
  // Upload Handling & Client-Side Blob Preview (Works in SCRIPTIFY_PUBLIC_MODE)
  // =========================================================================
  function revokeActiveObjectUrl() {
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }
  }

  function renderPredictionMediaStage() {
    if (mediaResizeObserver) {
      mediaResizeObserver.disconnect();
      mediaResizeObserver = null;
    }
    previewMediaContainer.replaceChildren();

    if (!selectedFile || !activeObjectUrl) {
      previewMediaContainer.appendChild(
        createEl("div", "media-empty-note", "Upload media in 01 STUDIO to inspect wireframe predictions.")
      );
      mediaStageTitle.textContent = "Media Canvas";
      return;
    }

    const video = isVideoFile(selectedFile);
    mediaStageTitle.textContent = `${video ? "Video" : "Image"} Canvas — ${selectedFile.name}`;

    let mediaEl;
    if (video) {
      mediaEl = document.createElement("video");
      mediaEl.id = "activeMediaElem";
      mediaEl.controls = true;
      mediaEl.playsInline = true;
      mediaEl.muted = true;
      mediaEl.src = activeObjectUrl;
      mediaEl.addEventListener("loadedmetadata", () => drawBoundingBoxes());
      mediaEl.addEventListener("loadeddata", () => drawBoundingBoxes());
    } else {
      mediaEl = document.createElement("img");
      mediaEl.id = "activeMediaElem";
      mediaEl.alt = "Uploaded specimen preview";
      mediaEl.src = activeObjectUrl;
      mediaEl.addEventListener("load", () => drawBoundingBoxes());
    }

    const canvas = document.createElement("canvas");
    canvas.id = "canvasOverlay";
    canvas.className = "canvas-overlay";

    previewMediaContainer.appendChild(mediaEl);
    previewMediaContainer.appendChild(canvas);

    if (typeof ResizeObserver !== "undefined") {
      mediaResizeObserver = new ResizeObserver(() => drawBoundingBoxes());
      mediaResizeObserver.observe(mediaEl);
    }
  }

  function handleFileSelected(file) {
    hideError();
    if (!file) return;

    const ext = getFileExtension(file.name);
    if (ext && !ALLOWED_EXTENSIONS.has(ext)) {
      showError(`Unsupported file extension '${ext}'. Allowed: JPG, PNG, WEBP, MP4, MOV, AVI, MKV, WEBM.`);
      return;
    }
    const sizeMb = file.size / (1024 * 1024);
    if (sizeMb > MAX_UPLOAD_MB) {
      showError(`File size (${sizeMb.toFixed(1)} MB) exceeds the ${MAX_UPLOAD_MB} MB upload limit.`);
      return;
    }

    revokeActiveObjectUrl();
    selectedFile = file;
    activeObjectUrl = URL.createObjectURL(file);
    activeKeyframeFilter = "all";

    const video = isVideoFile(file);
    uploadFileName.textContent = file.name;
    uploadFileType.textContent = video ? "VIDEO" : "IMAGE";
    uploadFileSize.textContent = `${sizeMb.toFixed(2)} MB`;

    // Inline studio thumbnail (safe DOM creation via blob URL)
    uploadThumbFrame.replaceChildren();
    if (video) {
      const thumbVid = document.createElement("video");
      thumbVid.muted = true;
      thumbVid.playsInline = true;
      thumbVid.preload = "metadata";
      thumbVid.src = activeObjectUrl;
      uploadThumbFrame.appendChild(thumbVid);
    } else {
      const thumbImg = document.createElement("img");
      thumbImg.alt = "Selected preview";
      thumbImg.src = activeObjectUrl;
      uploadThumbFrame.appendChild(thumbImg);
    }

    uploadEmptyState.classList.add("is-hidden");
    uploadSelectedState.classList.remove("is-hidden");
    submitBtn.removeAttribute("disabled");

    renderPredictionMediaStage();
  }

  function clearSelectedFile(e) {
    if (e) e.stopPropagation();
    revokeActiveObjectUrl();
    selectedFile = null;
    fileInput.value = "";
    uploadThumbFrame.replaceChildren();
    uploadSelectedState.classList.add("is-hidden");
    uploadEmptyState.classList.remove("is-hidden");
    submitBtn.setAttribute("disabled", "true");
    hideError();
    renderPredictionMediaStage();
  }

  dropzone.addEventListener("click", (e) => {
    if (e.target === clearFileBtn || clearFileBtn.contains(e.target)) return;
    fileInput.click();
  });

  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });

  clearFileBtn.addEventListener("click", clearSelectedFile);

  fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  ["dragenter", "dragover"].forEach((ev) => {
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((ev) => {
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });

  dropzone.addEventListener("drop", (e) => {
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  });

  window.addEventListener("paste", (e) => {
    const items = e.clipboardData && e.clipboardData.items;
    if (!items) return;
    for (let i = 0; i < items.length; i += 1) {
      const item = items[i];
      if (item.type && item.type.startsWith("image/")) {
        const pasted = item.getAsFile();
        if (pasted) {
          handleFileSelected(pasted);
          break;
        }
      }
    }
  });

  dismissErrorBtn.addEventListener("click", hideError);

  // =========================================================================
  // Style Cards & Engine Controls
  // =========================================================================
  styleCards.forEach((card) => {
    card.addEventListener("click", () => {
      selectedStyle = card.dataset.style || "documentary_narration";
      styleCards.forEach((c) => {
        const active = c === card;
        c.classList.toggle("is-selected", active);
        c.setAttribute("aria-pressed", active ? "true" : "false");
      });
      if (!lastResultData) {
        scriptStyleBadge.textContent = STYLE_LABELS[selectedStyle] || selectedStyle.toUpperCase();
      }
    });
  });

  if (backendSelect) backendSelect.addEventListener("change", updateEngineIndicators);
  if (forceFallbackCheck) forceFallbackCheck.addEventListener("change", updateEngineIndicators);

  // =========================================================================
  // Job Submission, Polling & Timer
  // =========================================================================
  function stopTimers() {
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
    if (elapsedInterval) {
      clearInterval(elapsedInterval);
      elapsedInterval = null;
    }
  }

  function startElapsedTimer() {
    runStartMs = Date.now();
    if (elapsedInterval) clearInterval(elapsedInterval);
    elapsedInterval = setInterval(() => {
      if (!runStartMs) return;
      const secs = (Date.now() - runStartMs) / 1000;
      pipelineElapsedText.textContent = `${secs.toFixed(1)}s`;
    }, 100);
  }

  function updateStudioProgress(stageText, pct) {
    const safePct = Math.max(0, Math.min(100, Number(pct) || 0));
    progressPct.textContent = `${safePct}%`;
    progressStage.textContent = String(stageText || "Processing...");
    progressFill.style.width = `${safePct}%`;
    updatePipelineLiveStages(safePct, stageText);
  }

  submitBtn.addEventListener("click", async () => {
    if (!selectedFile) return;
    hideError();
    stopTimers();

    submitBtn.setAttribute("disabled", "true");
    progressContainer.classList.remove("is-hidden");
    setRailStatus("RUNNING", "running");
    setStamp(topbarVkosStamp, "RUNNING", "cobalt");
    resetPipelineTelemetry();
    startElapsedTimer();
    updateStudioProgress("Uploading & submitting specimen...", 8);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("style", selectedStyle);
    formData.append("force_fallback", String(Boolean(forceFallbackCheck && forceFallbackCheck.checked)));
    if (backendSelect && backendSelect.value) {
      formData.append("backend", backendSelect.value);
    }

    try {
      const resp = await fetch("/api/v1/jobs/submit", {
        method: "POST",
        headers: buildAuthHeaders(),
        body: formData,
      });

      if (!resp.ok) {
        let errDetail = `Request rejected (HTTP ${resp.status})`;
        try {
          const errJson = await resp.json();
          if (errJson && errJson.detail) errDetail = String(errJson.detail);
        } catch (_) {}
        throw new Error(errDetail);
      }

      const jobData = await resp.json();
      activeJobId = jobData.job_id;
      pipelineJobIdText.textContent = String(activeJobId || "--").slice(0, 18);

      if (jobData.status === "EXECUTION_UNAVAILABLE") {
        handleExecutionUnavailable(jobData.error || jobData.message);
        return;
      }

      updateStudioProgress(jobData.stage || "Queued on backend", jobData.progress_pct || 12);
      beginStatusPolling();
    } catch (exc) {
      stopTimers();
      showError(exc.message || "Submission failed.");
      progressContainer.classList.add("is-hidden");
      setRailStatus("READY", "ready");
      setStamp(topbarVkosStamp, "ERROR", "ERROR");
      setStamp(pipelineStatusStamp, "FAILED", "ERROR");
      submitBtn.removeAttribute("disabled");
    }
  });

  function beginStatusPolling() {
    if (pollInterval) clearInterval(pollInterval);

    pollInterval = setInterval(async () => {
      if (!activeJobId) return;

      try {
        const res = await fetch(`/api/v1/jobs/${encodeURIComponent(activeJobId)}/status`, {
          headers: buildAuthHeaders(),
        });
        if (!res.ok) {
          if (res.status === 401 || res.status === 404) {
            stopTimers();
            showError(`Status check failed (HTTP ${res.status}).`);
            setRailStatus("READY", "ready");
            submitBtn.removeAttribute("disabled");
          }
          return;
        }

        const data = await res.json();
        updateStudioProgress(data.stage, data.progress_pct);

        if (data.status === "COMPLETED") {
          stopTimers();
          await fetchFinalResults(activeJobId);
        } else if (data.status === "FAILED") {
          stopTimers();
          showError(`Pipeline failed: ${data.error || "Execution error."}`);
          setRailStatus("READY", "ready");
          setStamp(topbarVkosStamp, "FAILED", "ERROR");
          setStamp(pipelineStatusStamp, "FAILED", "ERROR");
          submitBtn.removeAttribute("disabled");
        } else if (data.status === "EXECUTION_UNAVAILABLE") {
          stopTimers();
          handleExecutionUnavailable(data.error || data.message);
        }
      } catch (err) {
        console.error("Polling error:", err);
      }
    }, 1500);
  }

  function handleExecutionUnavailable(message) {
    stopTimers();
    const msg = message || "Requested execution backend is unavailable.";
    showError(msg);
    setRailStatus("OFFLINE", "offline");
    setStamp(topbarVkosStamp, "UNAVAILABLE", "ERROR");
    setStamp(pipelineStatusStamp, "UNAVAILABLE", "ERROR");
    vkosDecisionText.textContent = "EXECUTION UNAVAILABLE";
    setStamp(vkosDecisionStamp, "UNAVAILABLE", "ERROR");
    vkosReasonText.textContent = msg;
    submitBtn.removeAttribute("disabled");
  }

  async function fetchFinalResults(jobId) {
    try {
      const res = await fetch(`/api/v1/jobs/${encodeURIComponent(jobId)}/results`, {
        headers: buildAuthHeaders(),
      });
      if (!res.ok) {
        throw new Error(`Could not retrieve results (HTTP ${res.status}).`);
      }

      const data = await res.json();
      lastResultData = data;
      renderAllPages(data);
    } catch (exc) {
      showError(exc.message || "Error loading pipeline results.");
    } finally {
      setRailStatus("READY", "ready");
      submitBtn.removeAttribute("disabled");
    }
  }

  // =========================================================================
  // Render All 4 Pages From PipelineResult
  // =========================================================================
  function renderAllPages(data) {
    const dec = (data.vkos_decision && data.vkos_decision.decision) ? String(data.vkos_decision.decision) : "UNKNOWN";
    const safeDec = ["ENRICH", "SKIP", "UNKNOWN"].includes(dec) ? dec : "UNKNOWN";

    // Sync topbar & left rail badges
    setStamp(topbarVkosStamp, safeDec, safeDec);
    navPredMeta.textContent = String((data.objects || []).length);
    navVkosMeta.textContent = safeDec;

    // Hide inline bar cleanly after brief completion cue
    progressPct.textContent = "100%";
    progressStage.textContent = "Complete — inspect 02 PIPELINE, 03 PREDICTIONS, or 04 VKOS & AUDIT";
    progressFill.style.width = "100%";

    renderScriptSheet(data);
    populatePipelineCompleted(data);
    renderPredictionsPage(data);
    renderVkosAuditPage(data);
  }

  // =========================================================================
  // Page 01: XSS-Safe Script Beat Formatter & Export Controls
  // =========================================================================
  function renderScriptSheet(data) {
    const scriptObj = data.script || {};
    const prov = data.provenance || {};
    const styleKey = scriptObj.script_style || selectedStyle;
    const words = Number(scriptObj.word_count) || 0;
    const estSeconds = words > 0 ? Math.max(1, Math.round(words / 2.5)) : 0;

    scriptStyleBadge.textContent = STYLE_LABELS[styleKey] || String(styleKey).toUpperCase();
    scriptWordBadge.textContent = `${words} WORDS`;
    scriptDurationBadge.textContent = `~${estSeconds}s`;
    scriptModelBadge.textContent = formatModelDisplayName(prov, scriptObj);

    copyScriptBtn.removeAttribute("disabled");
    downloadScriptBtn.removeAttribute("disabled");

    renderScriptOutput(scriptObj.narration_script || "");
  }

  function appendInlineCueText(parentEl, lineText) {
    const cueRe = /(\[[^\]\n]{1,120}\])/g;
    let lastIndex = 0;
    let match;
    while ((match = cueRe.exec(lineText)) !== null) {
      if (match.index > lastIndex) {
        parentEl.appendChild(document.createTextNode(lineText.slice(lastIndex, match.index)));
      }
      parentEl.appendChild(createEl("span", "script-inline-cue", match[1]));
      lastIndex = cueRe.lastIndex;
    }
    if (lastIndex < lineText.length) {
      parentEl.appendChild(document.createTextNode(lineText.slice(lastIndex)));
    }
  }

  function renderScriptOutput(rawText) {
    scriptOutput.replaceChildren();
    const text = String(rawText || "").trim();
    if (!text) {
      scriptOutput.appendChild(createEl("div", "script-placeholder", "No script generated."));
      return;
    }

    if (scriptFormatMode === "raw") {
      scriptOutput.appendChild(createEl("pre", "script-raw", text));
      return;
    }

    // Editorial beat formatter using strictly createElement + textContent
    const container = createEl("div", "script-editorial");
    const blocks = text.split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean);

    blocks.forEach((block) => {
      const beatDiv = createEl("div", "script-beat");
      const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);

      lines.forEach((line) => {
        // Standalone bracketed beat marker like [HOOK (0-3s)] or [Visual Cue: ...]
        if (/^\[[^\]\n]{1,140}\]$/.test(line)) {
          beatDiv.appendChild(createEl("span", "script-cue", line));
          return;
        }

        // Line starting with a bracketed cue followed by narration text
        const leadingCueMatch = line.match(/^(\[[^\]\n]{1,140}\])\s+(.+)$/);
        if (leadingCueMatch) {
          beatDiv.appendChild(createEl("span", "script-cue", leadingCueMatch[1]));
          const p = createEl("p", "script-para");
          appendInlineCueText(p, leadingCueMatch[2]);
          beatDiv.appendChild(p);
          return;
        }

        const p = createEl("p", "script-para");
        appendInlineCueText(p, line);
        beatDiv.appendChild(p);
      });

      container.appendChild(beatDiv);
    });

    scriptOutput.appendChild(container);
  }

  function setScriptFormatMode(mode) {
    scriptFormatMode = mode;
    formatFormattedBtn.classList.toggle("is-active", mode === "formatted");
    formatRawBtn.classList.toggle("is-active", mode === "raw");
    if (lastResultData && lastResultData.script) {
      renderScriptOutput(lastResultData.script.narration_script || "");
    }
  }

  formatFormattedBtn.addEventListener("click", () => setScriptFormatMode("formatted"));
  formatRawBtn.addEventListener("click", () => setScriptFormatMode("raw"));

  copyScriptBtn.addEventListener("click", () => {
    const raw = lastResultData && lastResultData.script ? lastResultData.script.narration_script : "";
    if (!raw) return;
    navigator.clipboard.writeText(raw).then(() => {
      copyScriptBtn.textContent = "Copied";
      setTimeout(() => { copyScriptBtn.textContent = "Copy Script"; }, 1800);
    }).catch(() => {});
  });

  downloadScriptBtn.addEventListener("click", () => {
    const raw = lastResultData && lastResultData.script ? lastResultData.script.narration_script : "";
    if (!raw) return;
    const blob = new Blob([raw], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const safeId = String(lastResultData.sample_id || "script").replace(/[^A-Za-z0-9_-]/g, "");
    link.href = url;
    link.download = `scriptify_${safeId || "output"}.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 500);
  });

  // =========================================================================
  // Page 03: Predictions, Cobalt Wireframes, Keyframe Strip & Score Ledger
  // =========================================================================
  function extractKeyframes(objects) {
    const map = new Map();
    (objects || []).forEach((obj) => {
      const id = String(obj.detection_id || "");
      const m = id.match(/^(kf\d+)_/i);
      if (!m) return;
      const kfKey = m[1].toLowerCase();
      if (!map.has(kfKey)) map.set(kfKey, []);
      map.get(kfKey).push(obj);
    });
    return Array.from(map.entries()).sort((a, b) => {
      const na = parseInt(a[0].slice(2), 10) || 0;
      const nb = parseInt(b[0].slice(2), 10) || 0;
      return na - nb;
    });
  }

  function selectKeySubjects(objects) {
    if (!objects || objects.length === 0) return [];
    const scored = objects.map((o) => {
      const area = o.box ? Math.max(0, o.box.x2 - o.box.x1) * Math.max(0, o.box.y2 - o.box.y1) : 0;
      const prom = o.prominence != null ? o.prominence : area;
      const saliency = prom * (o.confidence || 0);
      return { obj: o, saliency };
    });
    scored.sort((a, b) => b.saliency - a.saliency);

    const chosen = [];
    for (let i = 0; i < scored.length && chosen.length < 4; i += 1) {
      const cand = scored[i];
      if (chosen.length === 0 || cand.saliency >= 0.03 || cand.obj.confidence >= 0.45) {
        chosen.push(cand.obj);
      }
    }
    return chosen;
  }

  function getDisplayedObjects() {
    if (!lastResultData || !Array.isArray(lastResultData.objects)) return [];
    let pool = lastResultData.objects;
    if (activeKeyframeFilter !== "all") {
      const prefix = `${activeKeyframeFilter}_`;
      pool = pool.filter((o) => String(o.detection_id || "").toLowerCase().startsWith(prefix));
    }
    if (overlayMode === "clean") return [];
    if (overlayMode === "key") return selectKeySubjects(pool);
    return pool;
  }

  function drawBoundingBoxes() {
    const mediaEl = document.getElementById("activeMediaElem");
    const canvas = document.getElementById("canvasOverlay");
    if (!mediaEl || !canvas) return;

    const rect = mediaEl.getBoundingClientRect();
    const w = Math.round(rect.width);
    const h = Math.round(rect.height);
    if (w <= 0 || h <= 0) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const objects = getDisplayedObjects();
    if (!objects.length) return;

    objects.forEach((obj, idx) => {
      const b = obj.box;
      if (!b) return;
      const x = Math.round(b.x1 * w) + 0.5;
      const y = Math.round(b.y1 * h) + 0.5;
      const bw = Math.max(2, Math.round((b.x2 - b.x1) * w));
      const bh = Math.max(2, Math.round((b.y2 - b.y1) * h));

      const isPrimary = idx === 0;
      ctx.strokeStyle = isPrimary ? "#14348F" : "rgba(20, 52, 143, 0.78)";
      ctx.lineWidth = isPrimary ? 2 : 1.5;
      ctx.strokeRect(x, y, bw, bh);

      // Subtle corner ticks on primary subject
      const labelText = `${String(obj.label || "object").toUpperCase()} ${Math.round((obj.confidence || 0) * 100)}%`;
      ctx.font = '600 11px "Cascadia Mono", Consolas, monospace';
      const tw = ctx.measureText(labelText).width;
      const tagH = 18;
      const tagW = Math.ceil(tw + 10);
      const tagX = Math.max(0, Math.min(w - tagW, Math.round(x)));
      const tagY = y >= tagH + 2 ? Math.round(y - tagH - 1) : Math.round(y + 1);

      ctx.fillStyle = isPrimary ? "#14348F" : "rgba(20, 52, 143, 0.88)";
      ctx.fillRect(tagX, tagY, tagW, tagH);

      ctx.fillStyle = "#F6F3EC";
      ctx.fillText(labelText, tagX + 5, tagY + 13);
    });
  }

  overlayBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      overlayMode = btn.dataset.overlay || "key";
      overlayBtns.forEach((b) => b.classList.toggle("is-active", b === btn));
      drawBoundingBoxes();
    });
  });

  function renderKeyframeStrip(data) {
    keyframeStrip.replaceChildren();
    const kfs = extractKeyframes(data.objects || []);

    if (data.modality !== "video" && kfs.length === 0) {
      keyframeStrip.classList.add("is-hidden");
      activeKeyframeFilter = "all";
      return;
    }

    keyframeStrip.classList.remove("is-hidden");

    const buildChip = (key, label, sub, seekIdx) => {
      const chip = createEl("button", `kf-chip${activeKeyframeFilter === key ? " is-active" : ""}`);
      chip.type = "button";
      chip.appendChild(createEl("span", "kf-chip-id", label));
      chip.appendChild(createEl("span", "kf-chip-meta", sub));
      chip.addEventListener("click", () => {
        activeKeyframeFilter = key;
        Array.from(keyframeStrip.querySelectorAll(".kf-chip")).forEach((c) => {
          c.classList.toggle("is-active", c === chip);
        });
        if (seekIdx !== null) {
          const vid = document.getElementById("activeMediaElem");
          if (vid && vid.tagName === "VIDEO" && Number.isFinite(vid.duration) && vid.duration > 0) {
            const ratio = PANNING_KEYFRAME_RATIOS[seekIdx] ?? (seekIdx / Math.max(1, kfs.length));
            try { vid.currentTime = Math.min(vid.duration - 0.05, Math.max(0, vid.duration * ratio)); } catch (_) {}
          }
        }
        drawBoundingBoxes();
      });
      return chip;
    };

    keyframeStrip.appendChild(
      buildChip("all", "ALL KFs", `${(data.objects || []).length} boxes`, null)
    );

    if (kfs.length > 0) {
      kfs.forEach(([kfKey, dets]) => {
        const idx = parseInt(kfKey.slice(2), 10) || 0;
        const label = `KF-${String(idx).padStart(2, "0")}`;
        const topLbl = dets[0] ? dets[0].label : "frame";
        keyframeStrip.appendChild(buildChip(kfKey, label, `${dets.length} · ${topLbl}`, idx));
      });
    } else {
      PANNING_KEYFRAME_RATIOS.forEach((_, idx) => {
        keyframeStrip.appendChild(buildChip(`kf${idx}`, `KF-${String(idx).padStart(2, "0")}`, "sampled", idx));
      });
    }
  }

  function buildQidNode(rawQid) {
    const clean = String(rawQid || "").trim();
    if (clean && STRICT_QID_RE.test(clean)) {
      const link = createEl("a", "qid-link", clean);
      link.href = `https://www.wikidata.org/wiki/${encodeURIComponent(clean)}`;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      return link;
    }
    if (clean) return createEl("span", "mono", clean);
    return createEl("span", "mono", "—");
  }

  function renderKnowledgeShelf(data) {
    knowledgeShelfContent.replaceChildren();
    const dec = (data.vkos_decision && data.vkos_decision.decision) || "UNKNOWN";
    const enrich = data.enrichment;

    if (dec === "ENRICH" && enrich && enrich.status === "ENRICHED") {
      const grid = createEl("div", "knowledge-grid");
      const seenQids = new Set();

      // Primary enriched entity card
      const primaryCard = createEl("div", "entity-card");
      const head = createEl("div", "entity-card-head");
      head.appendChild(createEl("div", "entity-card-name", enrich.entity_label || "Verified Entity"));
      const badgeWrap = createEl("div", "script-meta-group");
      badgeWrap.appendChild(createEl("span", "stamp stamp--ENRICH", "ENRICH"));
      if (enrich.qid) {
        seenQids.add(String(enrich.qid).toUpperCase());
        badgeWrap.appendChild(buildQidNode(enrich.qid));
      }
      head.appendChild(badgeWrap);
      primaryCard.appendChild(head);

      if (enrich.summary) {
        primaryCard.appendChild(createEl("p", "entity-card-summary", enrich.summary));
      }

      const facts = enrich.facts || [];
      if (facts.length > 0) {
        const factsGrid = createEl("div", "facts-list");
        facts.forEach((f) => {
          const cell = createEl("div", "fact-cell");
          cell.appendChild(createEl("div", "fact-key", f.property_label || "Fact"));
          cell.appendChild(createEl("div", "fact-val", f.value_label || ""));
          factsGrid.appendChild(cell);
        });
        primaryCard.appendChild(factsGrid);
      }
      grid.appendChild(primaryCard);

      // Distinct verified secondary entities from ranked_entities (e.g., panning multi-subject scenes)
      (data.ranked_entities || []).forEach((r) => {
        const cand = r.selected_candidate;
        if (!cand || !cand.qid) return;
        const qKey = String(cand.qid).toUpperCase();
        if (seenQids.has(qKey)) return;
        if ((r.resolution_score_best || 0) < 0.50) return;
        seenQids.add(qKey);

        const secCard = createEl("div", "entity-card");
        const secHead = createEl("div", "entity-card-head");
        secHead.appendChild(createEl("div", "entity-card-name", cand.label || qKey));
        const secBadges = createEl("div", "script-meta-group");
        secBadges.appendChild(createEl("span", "stamp stamp--ENRICH", `${Math.round((r.resolution_score_best || 0) * 100)}%`));
        secBadges.appendChild(buildQidNode(cand.qid));
        secHead.appendChild(secBadges);
        secCard.appendChild(secHead);
        if (cand.description) {
          secCard.appendChild(createEl("p", "entity-card-summary", cand.description));
        }
        grid.appendChild(secCard);
      });

      knowledgeCountNote.textContent = `${seenQids.size} VERIFIED`;
      knowledgeShelfContent.appendChild(grid);
    } else {
      const safeVariant = dec === "SKIP" ? "SKIP" : "UNKNOWN";
      const box = createEl("div", `abstention-box abstention-box--${safeVariant}`);
      const left = createEl("div");
      left.appendChild(
        createEl(
          "div",
          "entity-card-name",
          safeVariant === "SKIP"
            ? "Selective Enrichment Withheld (SKIP)"
            : "No Verified Identity Grounded (UNKNOWN)"
        )
      );
      left.appendChild(
        createEl(
          "p",
          "entity-card-summary",
          (data.vkos_decision && data.vkos_decision.reason)
            || "External knowledge was strictly withheld by the VKOS gate; narration remains grounded in visible evidence only."
        )
      );
      box.appendChild(left);
      box.appendChild(createEl("span", `stamp stamp--${safeVariant}`, safeVariant));

      knowledgeCountNote.textContent = `WITHHELD (${safeVariant})`;
      knowledgeShelfContent.appendChild(box);
    }
  }

  function classifyCandidateRowAction(r, data) {
    const cand = r.selected_candidate;
    const dec = (data.vkos_decision && data.vkos_decision.decision) || "UNKNOWN";
    if (cand && (r.resolution_score_best || 0) >= 0.50 && dec === "ENRICH") {
      return "ENRICH";
    }
    if (r.status === "RESOLVED_CANDIDATE" || r.status === "RESOLVED_EXACT") {
      return "SKIP";
    }
    return "UNKNOWN";
  }

  function renderEntitiesLedger(data) {
    entitiesTableBody.replaceChildren();
    const ranked = data.ranked_entities || [];
    const hideUnknown = Boolean(hideUnknownToggle && hideUnknownToggle.checked);

    if (ranked.length === 0) {
      const tr = document.createElement("tr");
      const td = createEl("td", "script-placeholder", "No entity candidates were proposed for this specimen.");
      td.colSpan = 6;
      tr.appendChild(td);
      entitiesTableBody.appendChild(tr);
      return;
    }

    const rows = ranked.map((r) => ({ r, action: classifyCandidateRowAction(r, data) }));
    const visible = hideUnknown ? rows.filter((x) => x.action !== "UNKNOWN") : rows;

    if (visible.length === 0) {
      const tr = document.createElement("tr");
      const td = createEl(
        "td",
        "script-placeholder",
        `All ${rows.length} evaluated candidate(s) are UNKNOWN background detections. Uncheck "Hide UNKNOWN background boxes" to inspect.`
      );
      td.colSpan = 6;
      tr.appendChild(td);
      entitiesTableBody.appendChild(tr);
      return;
    }

    visible.forEach(({ r, action }) => {
      const tr = document.createElement("tr");
      const cand = r.selected_candidate;
      const name = cand ? cand.label : (r.candidate_name || "Visual Detection");
      const type = cand ? (cand.description || "notable entity") : (r.object_label || "category");
      const statusText = r.status || "UNRESOLVED";
      const score = r.resolution_score_best !== null && r.resolution_score_best !== undefined
        ? `${(r.resolution_score_best * 100).toFixed(1)}%`
        : "N/A";

      const nameTd = document.createElement("td");
      nameTd.appendChild(createEl("strong", null, name));
      tr.appendChild(nameTd);

      const typeTd = createEl("td", null, type);
      tr.appendChild(typeTd);

      tr.appendChild(createEl("td", "mono", statusText));

      const qidTd = document.createElement("td");
      qidTd.appendChild(buildQidNode(cand ? cand.qid : ""));
      tr.appendChild(qidTd);

      const scoreTd = document.createElement("td");
      scoreTd.appendChild(createEl("span", "mono", score));
      tr.appendChild(scoreTd);

      const actionTd = document.createElement("td");
      actionTd.appendChild(createEl("span", `stamp stamp--${action}`, action));
      tr.appendChild(actionTd);

      entitiesTableBody.appendChild(tr);
    });
  }

  function renderPredictionsPage(data) {
    const detCount = (data.objects || []).length;
    const candCount = (data.ranked_entities || []).length;
    setStamp(predSummaryStamp, `${detCount} BOXES · ${candCount} EVALUATED`, "cobalt");

    renderKeyframeStrip(data);
    renderKnowledgeShelf(data);
    renderEntitiesLedger(data);
    requestAnimationFrame(() => drawBoundingBoxes());
  }

  if (hideUnknownToggle) {
    hideUnknownToggle.addEventListener("change", () => {
      if (lastResultData) renderEntitiesLedger(lastResultData);
    });
  }

  // =========================================================================
  // Page 04: VKOS Decision Ruler, 13 CORE Features & Provenance Audit
  // =========================================================================
  function normalizeFeatureSignal(key, val) {
    if (val === null || val === undefined) return 0;
    if (typeof val === "string") return val && val !== "none" ? 6 : 0;
    const n = Number(val);
    if (!Number.isFinite(n)) return 0;
    if (key === "has_wikidata_match" || key === "ocr_evidence_present" || key === "modality") {
      return n > 0 ? 10 : 0;
    }
    if (key === "knowledge_candidate_count" || key === "ocr_evidence_count" || key === "num_objects_in_scene") {
      return Math.min(10, Math.max(0, Math.round(Math.min(n, 10))));
    }
    if (key === "description_length") {
      return Math.min(10, Math.max(0, Math.round((Math.min(n, 100) / 100) * 10)));
    }
    return Math.min(10, Math.max(0, Math.round(n * 10)));
  }

  function renderVkosAuditPage(data) {
    const decObj = data.vkos_decision || {};
    const prov = data.provenance || {};
    const scriptObj = data.script || {};

    const rawDec = String(decObj.decision || "UNKNOWN");
    const safeDec = ["ENRICH", "SKIP", "UNKNOWN"].includes(rawDec) ? rawDec : "UNKNOWN";

    vkosCard.className = `vkos-card decision-${safeDec}`;
    vkosDecisionText.textContent = `VKOS: ${safeDec}`;
    setStamp(vkosDecisionStamp, safeDec, safeDec);
    vkosCalibrationBadge.textContent = decObj.model_calibration_status || "UNCALIBRATED_PILOT_ESTIMATE";

    const thresh = decObj.threshold_used != null ? Number(decObj.threshold_used) : 0.50;
    const prob = decObj.enrich_probability !== null && decObj.enrich_probability !== undefined
      ? Number(decObj.enrich_probability)
      : null;

    if (prob !== null && Number.isFinite(prob)) {
      const clampedPct = Math.max(0, Math.min(100, prob * 100));
      vkosProbText.textContent = `Score: ${prob.toFixed(3)} (${clampedPct.toFixed(1)}%) | Threshold: ${thresh.toFixed(2)}`;
      vkosRulerFill.style.width = `${clampedPct}%`;
    } else {
      vkosProbText.textContent = `Score: N/A | Threshold: ${thresh.toFixed(2)}`;
      vkosRulerFill.style.width = "0%";
    }

    vkosReasonText.textContent = decObj.reason || "Evaluated through selective knowledge enrichment gate.";

    // 13 CORE VKOS Features Grid + Geometric Dot-Matrix Signal Indicator
    const feats = prov.vkos_features || {};
    const entries = Object.entries(feats);
    vkosFeatureCountNote.textContent = `${entries.length} / 13 CORE`;
    vkosFeaturesGrid.replaceChildren();

    entries.forEach(([k, v]) => {
      const card = createEl("div", "feature-row-card");
      const top = createEl("div", "feature-row-top");
      top.appendChild(createEl("span", "feature-name", k));
      const displayVal = v === null || v === undefined ? "null" : (typeof v === "number" ? Number(v).toFixed(3).replace(/\.000$/, "") : String(v));
      top.appendChild(createEl("span", "feature-val", displayVal));
      card.appendChild(top);

      const litCount = normalizeFeatureSignal(k, v);
      const dotsRow = createEl("div", "signal-dots");
      for (let i = 0; i < 10; i += 1) {
        dotsRow.appendChild(createEl("span", i < litCount ? "signal-dot is-lit" : "signal-dot"));
      }
      card.appendChild(dotsRow);
      vkosFeaturesGrid.appendChild(card);
    });

    // Verifiable Provenance 2-Column Ledger
    provVersionNote.textContent = `v${prov.pipeline_version || "0.1.0"}`;
    const trace = scriptObj.provenance_trace || {};
    const flags = prov.missingness_flags || {};
    const flagKeys = Object.keys(flags);

    const provRows = [
      ["Sample ID", prov.sample_id || data.sample_id || "N/A"],
      ["Modality", String(prov.modality || data.modality || "N/A").toUpperCase()],
      ["Backend", prov.execution_backend || "N/A"],
      ["Pipeline Version", prov.pipeline_version || "0.1.0"],
      ["Detection Model", prov.detection_model || "N/A"],
      ["Tracking Model", prov.tracking_model || "N/A"],
      ["OCR Method", prov.ocr_method || "N/A"],
      ["Knowledge Source", prov.knowledge_source || "Wikidata"],
      ["OpenCLIP Verifier", prov.verification_model || "N/A"],
      ["VKOS Gate Model", prov.vkos_model || "N/A"],
      ["VLM Model", prov.vlm_model || "N/A"],
      ["Generation Method", prov.generation_method || scriptObj.generation_method || "N/A"],
      ["Quantization", trace.quantization || (trace.tier === "deterministic_fallback" ? "N/A (fallback)" : "N/A")],
      ["Latency", prov.execution_latency_seconds != null ? `${Number(prov.execution_latency_seconds).toFixed(2)}s` : "N/A"],
      ["Flags", flagKeys.length ? flagKeys.map((fk) => `${fk}: ${flags[fk]}`).join(" · ") : "None"],
    ];

    provDetails.replaceChildren();
    provRows.forEach(([label, val]) => {
      const row = createEl("div", "prov-row");
      row.appendChild(createEl("span", "prov-key", label));
      row.appendChild(createEl("span", "prov-val", val));
      provDetails.appendChild(row);
    });

    // Collapsible Raw JSON Viewer
    rawJsonPre.textContent = JSON.stringify(data, null, 2);
    copyJsonBtn.removeAttribute("disabled");
  }

  provToggle.addEventListener("click", () => {
    const isNowHidden = provBody.classList.toggle("is-hidden");
    provToggle.setAttribute("aria-expanded", isNowHidden ? "false" : "true");
    provToggleArrow.textContent = isNowHidden ? "▸" : "▾";
  });

  copyJsonBtn.addEventListener("click", () => {
    if (!lastResultData) return;
    navigator.clipboard.writeText(JSON.stringify(lastResultData, null, 2)).then(() => {
      copyJsonBtn.textContent = "Copied";
      setTimeout(() => { copyJsonBtn.textContent = "Copy JSON"; }, 1800);
    }).catch(() => {});
  });

  window.addEventListener("resize", () => {
    if (activeView === "predictions") drawBoundingBoxes();
  });

  // =========================================================================
  // Initial Boot
  // =========================================================================
  initPipelineGrid();
  updateEngineIndicators();
});
