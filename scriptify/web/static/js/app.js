// Scriptify Client-Side Application (Zero-Dependency Vanilla JavaScript — XSS-Hardened)
document.addEventListener("DOMContentLoaded", () => {
  const fileInput = document.getElementById("fileInput");
  const dropzone = document.getElementById("dropzone");
  const dropzoneText = document.getElementById("dropzoneText");
  const submitBtn = document.getElementById("submitBtn");
  const styleSelect = document.getElementById("styleSelect");
  const backendSelect = document.getElementById("backendSelect");
  const forceFallbackCheck = document.getElementById("forceFallbackCheck");
  const accessTokenInput = document.getElementById("accessTokenInput");

  // Output containers
  const progressContainer = document.getElementById("progressContainer");
  const progressFill = document.getElementById("progressFill");
  const progressStage = document.getElementById("progressStage");
  const progressPct = document.getElementById("progressPct");

  const resultsSection = document.getElementById("resultsSection");
  const previewMediaContainer = document.getElementById("previewMediaContainer");
  const canvasOverlay = document.getElementById("canvasOverlay");

  const enrichmentCard = document.getElementById("enrichmentCard");
  const enrichmentQidBadge = document.getElementById("enrichmentQidBadge");
  const enrichmentEntityLabel = document.getElementById("enrichmentEntityLabel");
  const enrichmentSummary = document.getElementById("enrichmentSummary");
  const enrichmentFactsGrid = document.getElementById("enrichmentFactsGrid");

  const entitiesCard = document.getElementById("entitiesCard");
  const entitiesCountBadge = document.getElementById("entitiesCountBadge");
  const entitiesTableBody = document.getElementById("entitiesTableBody");

  const vkosCard = document.getElementById("vkosCard");
  const vkosDecisionText = document.getElementById("vkosDecisionText");
  const vkosProbText = document.getElementById("vkosProbText");
  const vkosReasonText = document.getElementById("vkosReasonText");
  const vkosFeaturesGrid = document.getElementById("vkosFeaturesGrid");

  const scriptOutput = document.getElementById("scriptOutput");
  const scriptMeta = document.getElementById("scriptMeta");
  const copyScriptBtn = document.getElementById("copyScriptBtn");

  const provToggle = document.getElementById("provToggle");
  const provBody = document.getElementById("provBody");
  const provDetails = document.getElementById("provDetails");
  const rawJsonPre = document.getElementById("rawJsonPre");

  let selectedFile = null;
  let activeJobId = null;
  let pollInterval = null;

  const STRICT_QID_RE = /^Q\d+$/i;

  function buildAuthHeaders() {
    const headers = {};
    if (accessTokenInput && accessTokenInput.value.trim()) {
      headers["X-Access-Token"] = accessTokenInput.value.trim();
    }
    return headers;
  }

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  // File Drag & Drop
  dropzone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  ["dragenter", "dragover"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });

  dropzone.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  });

  // Direct Clipboard Paste (Ctrl+V) Support
  window.addEventListener("paste", (e) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.type.startsWith("image/")) {
        const file = item.getAsFile();
        if (file) {
          handleFileSelected(file);
          dropzone.classList.add("dragover");
          setTimeout(() => dropzone.classList.remove("dragover"), 500);
          break;
        }
      }
    }
  });

  function handleFileSelected(file) {
    selectedFile = file;
    dropzoneText.textContent = `Selected: ${file.name} (${(file.size / (1024 * 1024)).toFixed(2)} MB)`;
    submitBtn.removeAttribute("disabled");

    // Preview (safe DOM creation)
    previewMediaContainer.replaceChildren();
    const isVideo = file.type.startsWith("video/") || /\.(mp4|mov|avi|mkv|webm)$/i.test(file.name);

    if (isVideo) {
      const vid = document.createElement("video");
      vid.id = "activeMediaElem";
      vid.controls = true;
      vid.src = URL.createObjectURL(file);
      previewMediaContainer.appendChild(vid);
    } else {
      const img = document.createElement("img");
      img.id = "activeMediaElem";
      img.src = URL.createObjectURL(file);
      previewMediaContainer.appendChild(img);
    }
  }

  // Submission
  submitBtn.addEventListener("click", async () => {
    if (!selectedFile) return;

    submitBtn.setAttribute("disabled", "true");
    progressContainer.style.display = "block";
    resultsSection.style.display = "none";
    updateProgress("Uploading & Submitting...", 10);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("style", styleSelect.value);
    formData.append("force_fallback", forceFallbackCheck.checked);
    if (backendSelect) {
      formData.append("backend", backendSelect.value);
    }

    try {
      const resp = await fetch("/api/v1/jobs/submit", {
        method: "POST",
        headers: buildAuthHeaders(),
        body: formData,
      });

      if (!resp.ok) {
        let errDetail = `Submission failed (HTTP ${resp.status})`;
        try {
          const err = await resp.json();
          if (err && err.detail) errDetail = String(err.detail);
        } catch (_) {}
        throw new Error(errDetail);
      }

      const jobData = await resp.json();
      activeJobId = jobData.job_id;

      if (jobData.status === "EXECUTION_UNAVAILABLE") {
        renderUnavailable(jobData.error || jobData.message);
        return;
      }

      // Start Polling
      pollStatus();
    } catch (exc) {
      alert(`Submission error: ${exc.message}`);
      submitBtn.removeAttribute("disabled");
      progressContainer.style.display = "none";
    }
  });

  function pollStatus() {
    if (pollInterval) clearInterval(pollInterval);

    pollInterval = setInterval(async () => {
      if (!activeJobId) return;

      try {
        const res = await fetch(`/api/v1/jobs/${encodeURIComponent(activeJobId)}/status`, {
          headers: buildAuthHeaders(),
        });
        if (!res.ok) return;

        const data = await res.json();
        updateProgress(data.stage, data.progress_pct);

        if (data.status === "COMPLETED") {
          clearInterval(pollInterval);
          loadResults(activeJobId);
        } else if (data.status === "FAILED") {
          clearInterval(pollInterval);
          alert(`Pipeline execution failed: ${data.error || "Unknown error"}`);
          submitBtn.removeAttribute("disabled");
        } else if (data.status === "EXECUTION_UNAVAILABLE") {
          clearInterval(pollInterval);
          renderUnavailable(data.error || data.message);
        }
      } catch (err) {
        console.error("Polling error:", err);
      }
    }, 1500);
  }

  function updateProgress(stage, pct) {
    const safePct = Math.max(0, Math.min(100, Number(pct) || 0));
    progressFill.style.width = `${safePct}%`;
    progressStage.textContent = String(stage || "");
    progressPct.textContent = `${safePct}%`;
  }

  function renderUnavailable(message) {
    progressFill.style.width = "100%";
    progressFill.style.background = "var(--danger-color)";
    progressStage.textContent = "EXECUTION UNAVAILABLE";
    progressPct.textContent = "HALTED";

    resultsSection.style.display = "block";
    vkosCard.className = "decision-card";
    vkosCard.style.borderColor = "var(--danger-color)";
    vkosCard.style.backgroundColor = "rgba(239, 68, 68, 0.15)";
    vkosDecisionText.textContent = "EXECUTION UNAVAILABLE";
    vkosProbText.textContent = "No GPU Available";
    vkosReasonText.textContent =
      message ||
      "Primary GPU backend (Kaggle) is unconfigured or unreachable. Invariant enforced: No local GPU fallback allowed.";

    submitBtn.removeAttribute("disabled");
  }

  async function loadResults(jobId) {
    try {
      const res = await fetch(`/api/v1/jobs/${encodeURIComponent(jobId)}/results`, {
        headers: buildAuthHeaders(),
      });
      if (!res.ok) return;

      const data = await res.json();
      renderResults(data);
    } catch (e) {
      console.error("Error loading results:", e);
    } finally {
      submitBtn.removeAttribute("disabled");
    }
  }

  function renderResults(data) {
    resultsSection.style.display = "block";

    // 0. Verified Knowledge Enrichment Card (when ENRICH) — strict DOM construction
    if (data.enrichment && data.enrichment.status === "ENRICHED") {
      enrichmentCard.style.display = "block";
      enrichmentEntityLabel.textContent = data.enrichment.entity_label || "Verified Notable Entity";
      enrichmentQidBadge.textContent = "QID: " + (data.enrichment.qid || "N/A");
      enrichmentSummary.textContent = data.enrichment.summary || "Verified record from global knowledge archives.";
      enrichmentFactsGrid.replaceChildren();
      (data.enrichment.facts || []).forEach((f) => {
        const item = createEl("div", "fact-item");
        item.appendChild(createEl("div", "fact-label", f.property_label || ""));
        item.appendChild(createEl("div", "fact-value", f.value_label || ""));
        enrichmentFactsGrid.appendChild(item);
      });
    } else {
      enrichmentCard.style.display = "none";
    }

    // 0b. Scanned Entities & Candidates Table Card — strict DOM construction
    const ranked = data.ranked_entities || [];
    if (ranked.length > 0 || (data.objects && data.objects.length > 0)) {
      entitiesCard.style.display = "block";
      const totalDet = data.objects ? data.objects.length : 0;
      entitiesCountBadge.textContent = `${ranked.length} Evaluated / ${totalDet} Detections`;
      entitiesTableBody.replaceChildren();

      ranked.forEach((r) => {
        const row = document.createElement("tr");
        const cand = r.selected_candidate;
        const name = cand ? cand.label : (r.candidate_name || "Visual Detection");
        const type = cand ? (cand.description || "notable entity") : (r.object_label || "category");
        const statusText = r.status || "UNRESOLVED";
        const score = r.resolution_score_best !== null && r.resolution_score_best !== undefined
          ? `${(r.resolution_score_best * 100).toFixed(1)}%`
          : "N/A";

        // Col 1: Name
        const nameTd = document.createElement("td");
        nameTd.appendChild(createEl("strong", null, name));
        row.appendChild(nameTd);

        // Col 2: Type
        const typeTd = createEl("td", null, type);
        typeTd.style.color = "var(--text-muted)";
        row.appendChild(typeTd);

        // Col 3: Status
        row.appendChild(createEl("td", null, statusText));

        // Col 4: Wikidata QID (strictly validated ^Q\d+$ before linking)
        const qidTd = document.createElement("td");
        const rawQid = cand && cand.qid ? String(cand.qid).trim() : "";
        if (rawQid && STRICT_QID_RE.test(rawQid)) {
          const link = createEl("a", null, rawQid);
          link.href = `https://www.wikidata.org/wiki/${encodeURIComponent(rawQid)}`;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.style.color = "var(--accent-primary)";
          link.style.textDecoration = "underline";
          qidTd.appendChild(link);
        } else if (rawQid) {
          qidTd.appendChild(createEl("span", null, rawQid));
        } else {
          const dash = createEl("span", null, "-");
          dash.style.color = "var(--text-muted)";
          qidTd.appendChild(dash);
        }
        row.appendChild(qidTd);

        // Col 5: Score
        const scoreTd = document.createElement("td");
        scoreTd.appendChild(createEl("code", null, score));
        row.appendChild(scoreTd);

        // Col 6: Action Tag
        const actionTd = document.createElement("td");
        let tagClass = "tag-unknown";
        let tagLabel = "UNKNOWN";
        if (cand && (r.resolution_score_best || 0) >= 0.50 && data.vkos_decision.decision === "ENRICH") {
          tagClass = "tag-enrich";
          tagLabel = "ENRICH";
        } else if (r.status === "RESOLVED_CANDIDATE" || r.status === "RESOLVED_EXACT") {
          tagClass = "tag-skip";
          tagLabel = "SKIP";
        }
        actionTd.appendChild(createEl("span", tagClass, tagLabel));
        row.appendChild(actionTd);

        entitiesTableBody.appendChild(row);
      });
    } else {
      entitiesCard.style.display = "none";
    }

    // 1. VKOS Decision Card
    const rawDec = String(data.vkos_decision.decision || "UNKNOWN");
    const safeDecClass = ["ENRICH", "SKIP", "UNKNOWN"].includes(rawDec) ? rawDec : "UNKNOWN";
    vkosCard.className = `decision-card decision-${safeDecClass}`;
    vkosDecisionText.textContent = `VKOS: ${rawDec}`;
    vkosProbText.textContent =
      data.vkos_decision.enrich_probability !== null
        ? `Enrich Score: ${(data.vkos_decision.enrich_probability * 100).toFixed(1)}% (Threshold: ${data.vkos_decision.threshold_used})`
        : "Uncalibrated Pilot Baseline";
    vkosReasonText.textContent = data.vkos_decision.reason || "Evaluated through selective enrichment gate.";

    // Render 13 CORE features safely via DOM nodes
    const feats = data.provenance.vkos_features || {};
    vkosFeaturesGrid.replaceChildren();
    Object.entries(feats).forEach(([k, v]) => {
      const pill = createEl("div", "feature-pill");
      const displayVal = v === null ? "null" : typeof v === "number" ? v.toFixed(3) : String(v);
      pill.appendChild(createEl("div", "name", k));
      pill.appendChild(createEl("div", "val", displayVal));
      vkosFeaturesGrid.appendChild(pill);
    });

    // 2. Narration Script
    scriptOutput.textContent = data.script.narration_script;
    scriptMeta.textContent = `Words: ${data.script.word_count} | Style: ${data.script.script_style} | Method: ${data.script.generation_method}`;

    // 3. Provenance Drawer — strict DOM construction
    const prov = data.provenance;
    const provEntries = [
      ["Sample ID:", prov.sample_id],
      ["Backend:", prov.execution_backend],
      ["Detection:", prov.detection_model],
      ["Tracking:", prov.tracking_model || "N/A"],
      ["OCR Method:", prov.ocr_method],
      ["Knowledge Source:", prov.knowledge_source],
      ["OpenCLIP Verifier:", prov.verification_model],
      ["VKOS Model:", prov.vkos_model],
      ["VLM Model:", prov.vlm_model || "N/A"],
      ["Latency:", prov.execution_latency_seconds ? `${prov.execution_latency_seconds}s` : "N/A"],
    ];
    provDetails.replaceChildren();
    provEntries.forEach(([label, value]) => {
      const rowDiv = document.createElement("div");
      rowDiv.appendChild(createEl("strong", null, label));
      rowDiv.appendChild(document.createTextNode(` ${value ?? "N/A"}`));
      provDetails.appendChild(rowDiv);
    });

    rawJsonPre.textContent = JSON.stringify(data, null, 2);

    // 4. Draw Bounding Boxes on Canvas Overlay
    drawBoundingBoxes(data.objects);
  }

  function drawBoundingBoxes(objects) {
    const mediaElem = document.getElementById("activeMediaElem");
    if (!mediaElem) return;

    const w = mediaElem.clientWidth || 640;
    const h = mediaElem.clientHeight || 480;
    canvasOverlay.width = w;
    canvasOverlay.height = h;

    const ctx = canvasOverlay.getContext("2d");
    ctx.clearRect(0, 0, w, h);

    if (!objects || objects.length === 0) return;

    objects.forEach((obj, idx) => {
      const b = obj.box;
      const x = b.x1 * w;
      const y = b.y1 * h;
      const bw = (b.x2 - b.x1) * w;
      const bh = (b.y2 - b.y1) * h;

      ctx.strokeStyle = idx === 0 ? "#10b981" : "#3b82f6";
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, bw, bh);

      // Label background
      ctx.fillStyle = idx === 0 ? "rgba(16, 185, 129, 0.85)" : "rgba(59, 130, 246, 0.85)";
      const labelText = `${obj.label} (${(obj.confidence * 100).toFixed(0)}%)`;
      ctx.font = "12px sans-serif";
      const textWidth = ctx.measureText(labelText).width;
      ctx.fillRect(x, Math.max(0, y - 18), textWidth + 8, 18);

      // Label text
      ctx.fillStyle = "#ffffff";
      ctx.fillText(labelText, x + 4, Math.max(13, y - 4));
    });
  }

  // Provenance Accordion Toggle
  provToggle.addEventListener("click", () => {
    provBody.classList.toggle("open");
  });

  // Copy Script
  copyScriptBtn.addEventListener("click", () => {
    navigator.clipboard.writeText(scriptOutput.textContent).then(() => {
      copyScriptBtn.textContent = "Copied!";
      setTimeout(() => (copyScriptBtn.textContent = "Copy Script"), 2000);
    });
  });
});
