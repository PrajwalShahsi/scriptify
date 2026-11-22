// Scriptify Client-Side Application (Zero-Dependency Vanilla JavaScript)
document.addEventListener("DOMContentLoaded", () => {
  const fileInput = document.getElementById("fileInput");
  const dropzone = document.getElementById("dropzone");
  const dropzoneText = document.getElementById("dropzoneText");
  const submitBtn = document.getElementById("submitBtn");
  const styleSelect = document.getElementById("styleSelect");
  const backendSelect = document.getElementById("backendSelect");
  const forceFallbackCheck = document.getElementById("forceFallbackCheck");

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

    // Preview
    previewMediaContainer.innerHTML = "";
    const isVideo = file.type.startsWith("video/") || file.name.endsWith(".mp4");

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
        body: formData,
      });

      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Submission failed");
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
        const res = await fetch(`/api/v1/jobs/${activeJobId}/status`);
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
    progressFill.style.width = `${pct}%`;
    progressStage.textContent = stage;
    progressPct.textContent = `${pct}%`;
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
      const res = await fetch(`/api/v1/jobs/${jobId}/results`);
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

    // 0. Verified Knowledge Enrichment Card (when ENRICH)
    if (data.enrichment && data.enrichment.status === "ENRICHED") {
      enrichmentCard.style.display = "block";
      enrichmentEntityLabel.textContent = data.enrichment.entity_label || "Verified Notable Entity";
      enrichmentQidBadge.textContent = "QID: " + (data.enrichment.qid || "N/A");
      enrichmentSummary.textContent = data.enrichment.summary || "Verified record from global knowledge archives.";
      enrichmentFactsGrid.innerHTML = "";
      (data.enrichment.facts || []).forEach((f) => {
        const item = document.createElement("div");
        item.className = "fact-item";
        item.innerHTML = `<div class="fact-label">${f.property_label}</div><div class="fact-value">${f.value_label}</div>`;
        enrichmentFactsGrid.appendChild(item);
      });
    } else {
      enrichmentCard.style.display = "none";
    }

    // 0b. Scanned Entities & Candidates Table Card
    const ranked = data.ranked_entities || [];
    if (ranked.length > 0 || (data.objects && data.objects.length > 0)) {
      entitiesCard.style.display = "block";
      const totalDet = data.objects ? data.objects.length : 0;
      entitiesCountBadge.textContent = `${ranked.length} Evaluated / ${totalDet} Detections`;
      entitiesTableBody.innerHTML = "";

      ranked.forEach((r) => {
        const row = document.createElement("tr");
        const cand = r.selected_candidate;
        const name = cand ? cand.label : (r.candidate_name || "Visual Detection");
        const type = cand ? (cand.description || "notable entity") : (r.object_label || "category");
        const status = r.status || "UNRESOLVED";
        const qidHtml = cand && cand.qid 
          ? `<a href="https://www.wikidata.org/wiki/${cand.qid}" target="_blank" style="color: var(--accent-primary); text-decoration: underline;">${cand.qid}</a>`
          : '<span style="color: var(--text-muted);">-</span>';
        const score = r.resolution_score_best !== null && r.resolution_score_best !== undefined 
          ? `${(r.resolution_score_best * 100).toFixed(1)}%` 
          : "N/A";
        
        let actionTag = '<span class="tag-unknown">UNKNOWN</span>';
        if (cand && (r.resolution_score_best || 0) >= 0.50 && data.vkos_decision.decision === "ENRICH") {
          actionTag = '<span class="tag-enrich">ENRICH</span>';
        } else if (r.status === "RESOLVED_CANDIDATE" || r.status === "RESOLVED_EXACT") {
          actionTag = '<span class="tag-skip">SKIP</span>';
        }

        row.innerHTML = `
          <td><strong>${name}</strong></td>
          <td style="color: var(--text-muted);">${type}</td>
          <td>${status}</td>
          <td>${qidHtml}</td>
          <td><code>${score}</code></td>
          <td>${actionTag}</td>
        `;
        entitiesTableBody.appendChild(row);
      });
    } else {
      entitiesCard.style.display = "none";
    }

    // 1. VKOS Decision Card
    const dec = data.vkos_decision.decision;
    vkosCard.className = `decision-card decision-${dec}`;
    vkosDecisionText.textContent = `VKOS: ${dec}`;
    vkosProbText.textContent =
      data.vkos_decision.enrich_probability !== null
        ? `Enrich Score: ${(data.vkos_decision.enrich_probability * 100).toFixed(1)}% (Threshold: ${data.vkos_decision.threshold_used})`
        : "Uncalibrated Pilot Baseline";
    vkosReasonText.textContent = data.vkos_decision.reason || "Evaluated through selective enrichment gate.";

    // Render 13 CORE features
    const feats = data.provenance.vkos_features || {};
    vkosFeaturesGrid.innerHTML = "";
    Object.entries(feats).forEach(([k, v]) => {
      const pill = document.createElement("div");
      pill.className = "feature-pill";
      const displayVal = v === null ? "null" : typeof v === "number" ? v.toFixed(3) : v;
      pill.innerHTML = `<div class="name">${k}</div><div class="val">${displayVal}</div>`;
      vkosFeaturesGrid.appendChild(pill);
    });

    // 2. Narration Script
    scriptOutput.textContent = data.script.narration_script;
    scriptMeta.textContent = `Words: ${data.script.word_count} | Style: ${data.script.script_style} | Method: ${data.script.generation_method}`;

    // 3. Provenance Drawer
    const prov = data.provenance;
    provDetails.innerHTML = `
      <div><strong>Sample ID:</strong> ${prov.sample_id}</div>
      <div><strong>Backend:</strong> ${prov.execution_backend}</div>
      <div><strong>Detection:</strong> ${prov.detection_model}</div>
      <div><strong>Tracking:</strong> ${prov.tracking_model || "N/A"}</div>
      <div><strong>OCR Method:</strong> ${prov.ocr_method}</div>
      <div><strong>Knowledge Source:</strong> ${prov.knowledge_source}</div>
      <div><strong>OpenCLIP Verifier:</strong> ${prov.verification_model}</div>
      <div><strong>VKOS Model:</strong> ${prov.vkos_model}</div>
      <div><strong>Latency:</strong> ${prov.execution_latency_seconds ? prov.execution_latency_seconds + "s" : "N/A"}</div>
    `;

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
