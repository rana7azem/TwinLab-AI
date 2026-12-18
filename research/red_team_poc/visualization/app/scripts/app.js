"use strict";

const CLASS_COLORS = { SAFE: "#168a62", WARNING: "#d89400", FAILURE: "#d3544d", NOT_EVALUABLE: "#78869a" };
const CLASS_PALE = { SAFE: "#d9efe6", WARNING: "#fff0cb", FAILURE: "#f6d8d6", NOT_EVALUABLE: "#e7ebf0" };
const STRATEGIES = {
  random: { label: "Random Search", note: "Seeded uniform random exploration proposes points across the normalized parameter space. The recorded sequence is fixed by its seed.", short: "Random" },
  grid: { label: "Grid Search", note: "Grid Search visits a deterministic maximin-truncated grid. For the same benchmark and budget its trajectory is fixed; repeated seed rows do not represent independent grid paths.", short: "Grid" },
  gpc_uncertainty: { label: "GPC Uncertainty Sampling", note: "A Gaussian Process Classifier (GPC) first gathers stratified Latin Hypercube warm-up observations. After the frozen reliability gate is met (all three classes, at least 12 observations and 2 per class), it selects the available pool point with the largest predictive class entropy.", short: "GPC uncertainty" },
  gpc_boundary: { label: "GPC Boundary-focused Sampling", note: "After the same GPC warm-up/reliability gate, this strategy prioritizes points with high adjacent SAFE–WARNING or WARNING–FAILURE probability mass. This acquisition targets class transitions; it does not use reference labels.", short: "GPC boundary" },
};

const state = {
  catalog: null,
  primary: null,
  comparison: null,
  completed: 0,
  selectedCandidate: null,
  models: new Map(),
  timer: null,
  loadToken: 0,
  modelToken: 0,
  initialCompleted: 0,
};

const $ = (selector) => document.querySelector(selector);
const control = {
  strategy: $("#strategy"), benchmark: $("#benchmark"), budget: $("#budget"), seed: $("#seed"),
  compare: $("#compare-enabled"), compareMode: $("#compare-mode"), compareStrategy: $("#compare-strategy"), iteration: $("#iteration"),
  modelEnabled: $("#show-model"), modelLayer: $("#model-layer"),
};

function keyOf(trial) {
  const key = trial.key;
  return `${key.benchmark}|${key.budget}|${key.strategy}|${key.seed}`;
}

function queryFor({ benchmark, budget, strategy, seed }) {
  return new URLSearchParams({ benchmark, budget: String(budget), strategy, seed: String(seed) });
}

async function getJson(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status})`);
  return payload;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.clearTimeout(showToast.timeout);
  showToast.timeout = window.setTimeout(() => toast.classList.add("hidden"), 6500);
}

function setLoadStatus(message, status = "") {
  const node = $("#load-status");
  node.textContent = message;
  node.className = `status-pill ${status}`.trim();
}

function experimentsMatching({ strategy, benchmark, budget }) {
  return state.catalog.experiments.filter((item) => item.strategy === strategy && item.benchmark === benchmark && item.budget === Number(budget));
}

function updateSeedOptions(preferred) {
  const matches = experimentsMatching({ strategy: control.strategy.value, benchmark: control.benchmark.value, budget: control.budget.value });
  const seeds = matches.map((item) => item.seed).sort((a, b) => a - b);
  control.seed.replaceChildren(...seeds.map((seed) => new Option(String(seed), String(seed))));
  control.seed.value = seeds.includes(Number(preferred)) ? String(preferred) : String(seeds[0]);
}

function currentPrimarySelection() {
  return {
    strategy: control.strategy.value,
    benchmark: control.benchmark.value,
    budget: Number(control.budget.value),
    seed: Number(control.seed.value),
  };
}

function compareSelection() {
  if (control.compareMode.value === "benchmark") {
    return { ...currentPrimarySelection(), benchmark: control.compareStrategy.value };
  }
  return { ...currentPrimarySelection(), strategy: control.compareStrategy.value };
}

function populateControls() {
  const labels = Object.fromEntries(Object.entries(STRATEGIES).map(([key, info]) => [key, info.label]));
  control.strategy.replaceChildren(...state.catalog.strategies.map((strategy) => new Option(labels[strategy], strategy)));
  control.compareStrategy.replaceChildren(...state.catalog.strategies.filter((strategy) => strategy !== control.strategy.value).map((strategy) => new Option(labels[strategy], strategy)));
  const params = new URLSearchParams(window.location.search);
  control.strategy.value = state.catalog.strategies.includes(params.get("strategy")) ? params.get("strategy") : "gpc_boundary";
  control.benchmark.value = state.catalog.benchmarks.includes(params.get("benchmark")) ? params.get("benchmark") : "linear";
  control.budget.value = state.catalog.budgets.includes(Number(params.get("budget"))) ? params.get("budget") : "40";
  updateSeedOptions(Number(params.get("seed")) || 202801);
  const comparisonStrategy = params.get("compare_strategy");
  const comparisonBenchmark = params.get("compare_benchmark");
  control.compare.checked = params.get("compare") === "1";
  control.compareMode.value = params.get("compare_mode") === "benchmark" ? "benchmark" : "algorithm";
  refreshCompareStrategyOptions();
  const comparisonValue = control.compareMode.value === "benchmark" ? comparisonBenchmark : comparisonStrategy;
  if ([...control.compareStrategy.options].some((option) => option.value === comparisonValue)) control.compareStrategy.value = comparisonValue;
  if ([...control.modelLayer.options].some((option) => option.value === params.get("layer"))) control.modelLayer.value = params.get("layer");
  state.initialCompleted = Math.max(0, Number(params.get("completed")) || 0);
  $("#study-badge").textContent = `${state.catalog.study_status} · ${state.catalog.completed_trials}/720 trials`;
  $("#study-badge").title = "The original final study files are read-only.";
}

function refreshCompareStrategyOptions() {
  const current = control.compareStrategy.value;
  const benchmarkMode = control.compareMode.value === "benchmark";
  const alternatives = benchmarkMode
    ? state.catalog.benchmarks.filter((benchmark) => benchmark !== control.benchmark.value)
    : state.catalog.strategies.filter((strategy) => strategy !== control.strategy.value);
  const options = alternatives.map((value) => {
    const label = benchmarkMode
      ? value.charAt(0).toUpperCase() + value.slice(1)
      : STRATEGIES[value].label;
    return new Option(label, value);
  });
  control.compareStrategy.replaceChildren(...options);
  if (alternatives.includes(current)) control.compareStrategy.value = current;
  else control.compareStrategy.value = alternatives[0] || (benchmarkMode ? "nonlinear" : "grid");
  $("#compare-value-label").textContent = benchmarkMode ? "Comparison benchmark" : "Comparison algorithm";
  $("#compare-mode-wrap").classList.toggle("hidden", !control.compare.checked);
  $("#compare-strategy-wrap").classList.toggle("hidden", !control.compare.checked);
}

async function loadPrimary() {
  const token = ++state.loadToken;
  const selection = currentPrimarySelection();
  state.primary = null;
  state.comparison = null;
  state.models.clear();
  state.completed = 0;
  state.selectedCandidate = null;
  stopPlayback();
  setLoadStatus("Loading recorded trial…", "pending");
  $("#experiment-meta").textContent = "Loading one selected workflow and its exact metrics. The 720 workflow files are not loaded together.";
  try {
    const trial = await getJson(`/api/trial?${queryFor(selection)}`);
    if (token !== state.loadToken) return;
    state.primary = trial;
    control.iteration.min = "0";
    control.iteration.max = String(trial.candidates.length);
    control.iteration.value = String(Math.min(state.initialCompleted, trial.candidates.length));
    $("#primary-map-title").textContent = formatTrialTitle(trial);
    $("#experiment-meta").textContent = `${trial.config.strategy_version || trial.config.strategy} · ${trial.config.benchmark_version} · ${trial.workflow_summary.termination_reason} · saved session ${trial.workflow_summary.session_id}`;
    $("#algorithm-explanation").textContent = STRATEGIES[selection.strategy].note;
    setLoadStatus("Recorded workflow loaded; checking replay…", "pending");
    renderEverything();
    pollVerification(trial, token);
    if (control.compare.checked) await loadComparison(token);
  } catch (error) {
    if (token !== state.loadToken) return;
    setLoadStatus("Could not load trial", "error");
    showToast(error.message);
    $("#experiment-meta").textContent = error.message;
  }
}

async function loadComparison(token = state.loadToken) {
  if (!control.compare.checked || !state.primary) {
    state.comparison = null;
    $("#comparison-map-pane").classList.add("hidden");
    $("#maps").classList.remove("comparing");
    $("#compare-summary").classList.add("hidden");
    renderEverything();
    return;
  }
  const selection = compareSelection();
  $("#comparison-map-pane").classList.remove("hidden");
  $("#maps").classList.add("comparing");
  $("#comparison-map-title").textContent = `${STRATEGIES[selection.strategy].short} · loading…`;
  try {
    const trial = await getJson(`/api/trial?${queryFor(selection)}`);
    if (token !== state.loadToken || !control.compare.checked) return;
    state.comparison = trial;
    $("#comparison-map-title").textContent = formatTrialTitle(trial);
    renderEverything();
    pollVerification(trial, token, true);
  } catch (error) {
    if (token !== state.loadToken) return;
    state.comparison = null;
    showToast(`Comparison could not be loaded: ${error.message}`);
    $("#comparison-map-title").textContent = "Comparison unavailable";
    renderEverything();
  }
}

async function pollVerification(trial, token, isComparison = false) {
  const signature = keyOf(trial);
  for (let attempt = 0; attempt < 180; attempt += 1) {
    if (token !== state.loadToken) return;
    const current = isComparison ? state.comparison : state.primary;
    if (!current || keyOf(current) !== signature) return;
    try {
      const result = await getJson(`/api/verify?${queryFor(trial.key)}`);
      if (result.status === "PENDING") {
        await new Promise((resolve) => window.setTimeout(resolve, 700));
        continue;
      }
      trial.replay_validation = result;
      if (result.status === "EXACT_REPLAY_VERIFIED") {
        if (!isComparison) setLoadStatus(`Exact replay verified · ${result.verified_candidates} candidates`, "ready");
      } else if (!isComparison) {
        setLoadStatus("Recorded playback · exact replay unavailable", "error");
        $("#replay-note").textContent = `Recorded candidate playback remains available. Exact replay and reconstructed model maps are disabled: ${result.reason}`;
      }
      renderEverything();
      if (result.status === "EXACT_REPLAY_VERIFIED") {
        if (isComparison) loadComparisonModel(trial, token);
        else updateModelLayers();
      }
      return;
    } catch (error) {
      if (!isComparison) setLoadStatus("Replay check unavailable", "error");
      showToast(error.message);
      return;
    }
  }
  if (!isComparison && token === state.loadToken) setLoadStatus("Replay check is still running", "pending");
}

function formatTrialTitle(trial) {
  const key = trial.key;
  return `${STRATEGIES[key.strategy].short} · ${key.benchmark} · budget ${key.budget} · seed ${key.seed}`;
}

function modelCacheKey(trial, completed) { return `${keyOf(trial)}|${completed}`; }

async function ensureModel(trial, completed) {
  if (!trial || !["gpc_uncertainty", "gpc_boundary"].includes(trial.key.strategy) || !control.modelEnabled.checked) return null;
  const verification = trial.replay_validation;
  if (!verification || verification.status === "PENDING") return { status: "WAITING_FOR_REPLAY" };
  if (verification.status !== "EXACT_REPLAY_VERIFIED") return { status: "UNAVAILABLE", reason: verification.reason || "Exact replay was not verified." };
  const cacheKey = modelCacheKey(trial, completed);
  if (state.models.has(cacheKey)) return state.models.get(cacheKey);
  const response = await getJson(`/api/model?${queryFor(trial.key)}&completed=${completed}`);
  state.models.set(cacheKey, response);
  while (state.models.size > 12) state.models.delete(state.models.keys().next().value);
  return response;
}

async function loadComparisonModel(trial, token) {
  if (!control.modelEnabled.checked || !["gpc_uncertainty", "gpc_boundary"].includes(trial.key.strategy)) return;
  const completed = Math.min(Number(control.iteration.value || 0), trial.candidates.length);
  try {
    const model = await ensureModel(trial, completed);
    if (token !== state.loadToken || trial !== state.comparison) return;
    if (model) renderEverything();
  } catch (error) {
    showToast(`Comparison model map unavailable: ${error.message}`);
  }
}

async function updateModelLayers() {
  const token = ++state.modelToken;
  const completed = Number(control.iteration.value || 0);
  const currentTrial = state.primary;
  if (!currentTrial || !["gpc_uncertainty", "gpc_boundary"].includes(currentTrial.key.strategy) || !control.modelEnabled.checked) {
    $("#model-status").textContent = !currentTrial ? "Select an experiment to reconstruct its current model state." : "GPC probability layers are available for the two GPC strategies.";
    $("#model-status").className = "model-status";
    renderEverything();
    return;
  }
  const validation = currentTrial.replay_validation;
  if (!validation || validation.status === "PENDING") {
    $("#model-status").textContent = "Checking the saved candidate sequence against the frozen strategy. Model maps stay disabled until the check finishes.";
    $("#model-status").className = "model-status warning";
    renderEverything();
    return;
  }
  if (validation.status !== "EXACT_REPLAY_VERIFIED") {
    $("#model-status").textContent = `Model map unavailable: ${validation.reason}`;
    $("#model-status").className = "model-status warning";
    renderEverything();
    return;
  }
  const cacheKey = modelCacheKey(currentTrial, completed);
  if (state.models.has(cacheKey)) {
    $("#model-status").textContent = modelStatusText(state.models.get(cacheKey));
    $("#model-status").className = modelStatusClass(state.models.get(cacheKey));
    renderEverything();
    return;
  }
  $("#model-status").textContent = `Reconstructing model from the first ${completed} recorded observations…`;
  $("#model-status").className = "model-status pending";
  renderEverything();
  try {
    const model = await ensureModel(currentTrial, completed);
    if (token !== state.modelToken || currentTrial !== state.primary || Number(control.iteration.value) !== completed) return;
    if (model) {
      $("#model-status").textContent = modelStatusText(model);
      $("#model-status").className = modelStatusClass(model);
    }
    renderEverything();
  } catch (error) {
    if (token !== state.modelToken) return;
    $("#model-status").textContent = `Model map unavailable: ${error.message}`;
    $("#model-status").className = "model-status warning";
  }
}

function modelStatusText(model) {
  if (!model || model.status === "WAITING_FOR_REPLAY") return "Waiting for deterministic replay verification.";
  if (model.status === "UNAVAILABLE") return model.reason;
  return `${model.reliability} · fitted from sequences ${model.training_sequences[0]}–${model.training_sequences.at(-1)} · counts SAFE/WARNING/FAILURE ${model.class_counts.SAFE}/${model.class_counts.WARNING}/${model.class_counts.FAILURE}. Reconstructed state; not a recorded metric.`;
}

function modelStatusClass(model) { return model?.status === "AVAILABLE_RECONSTRUCTED_MODEL_STATE" ? "model-status good" : "model-status warning"; }

function currentModelFor(trial, completed) { return trial && state.models.get(modelCacheKey(trial, completed)); }

function renderEverything() {
  updatePlaybackReadout();
  renderSummary();
  renderCandidateSelect();
  renderCandidateDetail();
  renderMap($("#primary-map"), state.primary, currentModelFor(state.primary, Number(control.iteration.value || 0)));
  const comparing = control.compare.checked;
  $("#comparison-map-pane").classList.toggle("hidden", !control.compare.checked);
  $("#maps").classList.toggle("comparing", Boolean(comparing));
  if (comparing && state.comparison) renderMap($("#comparison-map"), state.comparison, currentModelFor(state.comparison, Math.min(Number(control.iteration.value || 0), state.comparison.candidates.length)));
  else renderComparisonSummary();
}

function updatePlaybackReadout() {
  const trial = state.primary;
  const completed = Number(control.iteration.value || 0);
  state.completed = completed;
  const total = trial?.candidates.length || 0;
  const prefix = trial?.candidates.slice(0, completed) || [];
  const observed = prefix.filter((candidate) => candidate.classification && candidate.classification !== "NOT_EVALUABLE").length;
  const consumed = prefix.filter((candidate) => candidate.budget_consumed).length;
  const remaining = trial ? Math.max(0, Number(trial.key.budget) - consumed) : 0;
  $("#iteration-label").textContent = `${completed} / ${total}`;
  $("#completed-count").textContent = `${observed} completed`;
  $("#remaining-count").textContent = `${remaining} budget remaining`;
  const next = trial?.candidates[completed];
  let phase = "Waiting for trial";
  if (trial) {
    if (completed >= total) phase = "Final state";
    else if (trial.key.strategy === "random") phase = "Seeded random exploration";
    else if (trial.key.strategy === "grid") phase = "Deterministic grid coverage";
    else phase = next?.strategy_metadata?.cold_start ? "Latin Hypercube warm-up" : "Adaptive GPC sampling";
  }
  $("#phase-label").textContent = phase;
  for (const id of ["previous", "next", "restart", "play"]) $("#" + id).disabled = !trial || (id === "previous" && completed === 0) || (id === "next" && completed >= total);
  $("#iteration").disabled = !trial;
  $("#candidate-select").disabled = !trial || completed === 0;
}

function metricBox(label, value, { wide = false, hint = "" } = {}) {
  const box = document.createElement("div");
  box.className = `metric-box${wide ? " wide" : ""}`;
  const name = document.createElement("span"); name.textContent = label;
  const number = document.createElement("strong"); number.textContent = value;
  if (hint) number.title = hint;
  box.append(name, number);
  return box;
}

function fmt(value, digits = 3) {
  if (value === null || value === undefined || value === "") return "Unavailable";
  if (typeof value === "number") return Number.isInteger(value) ? value.toLocaleString() : value.toFixed(digits);
  return String(value);
}

function renderSummary() {
  const root = $("#summary-grid");
  root.replaceChildren();
  const trial = state.primary;
  if (!trial) { root.innerHTML = '<div class="empty-state">Choose an experiment to see its recorded metrics.</div>'; return; }
  const row = trial.catalog_summary;
  const metrics = trial.metrics;
  const holdout = metrics.holdout_metrics || {};
  const counts = { SAFE: 0, WARNING: 0, FAILURE: 0 };
  for (const candidate of trial.candidates.slice(0, state.completed)) {
    if (Object.hasOwn(counts, candidate.classification)) counts[candidate.classification] += 1;
  }
  const discovery = metrics.common_transition_discovery?.both_transitions_discovered;
  const discoveryLabel = discovery === true ? "Both transitions found" : discovery === false ? "One or more transitions missing" : "Unavailable";
  const summaryItems = [
    ["Strategy", STRATEGIES[trial.key.strategy].short], ["Benchmark", trial.key.benchmark],
    ["Seed / budget", `${trial.key.seed} / ${trial.key.budget}`], ["Actual attempts", fmt(row.evaluation_attempts, 0)],
    ["Observed so far: SAFE · WARNING · FAILURE", `${counts.SAFE} · ${counts.WARNING} · ${counts.FAILURE}`],
    ["Common boundary error", fmt(metrics.common_boundary_error), "Primary observation-only diagnostic; null remains unavailable."],
    ["Native boundary error", fmt(metrics.native_boundary_error), "Separate workflow-native estimator."],
    ["Boundary discovery", discoveryLabel], ["Macro-F1", fmt(holdout.macro_f1)],
    ["Balanced accuracy", fmt(holdout.balanced_accuracy)], ["Runtime", `${fmt(row.runtime_total_seconds)} s`],
    ["Convergence warnings", fmt(metrics.convergence_warning_count, 0)],
  ];
  for (const [label, value, hint] of summaryItems) root.append(metricBox(label, value, { wide: label.startsWith("Observed"), hint }));
  renderComparisonSummary();
}

function renderComparisonSummary() {
  const root = $("#compare-summary");
  root.replaceChildren();
  const trial = state.comparison;
  root.classList.toggle("hidden", !control.compare.checked || !trial);
  if (!trial) return;
  const comparisonLabel = control.compareMode.value === "benchmark"
    ? `${trial.key.benchmark.charAt(0).toUpperCase()}${trial.key.benchmark.slice(1)} benchmark`
    : STRATEGIES[trial.key.strategy].short;
  const heading = document.createElement("h3"); heading.textContent = `Compared with ${comparisonLabel}`; root.append(heading);
  const metrics = trial.metrics;
  const values = [
    ["Common boundary error", fmt(metrics.common_boundary_error)],
    ["Holdout Macro-F1", fmt(metrics.holdout_metrics?.macro_f1)],
    ["Balanced accuracy", fmt(metrics.holdout_metrics?.balanced_accuracy)],
    ["Runtime", `${fmt(trial.catalog_summary.runtime_total_seconds)} s`],
  ];
  const grid = document.createElement("div"); grid.className = "summary-grid";
  for (const [label, value] of values) grid.append(metricBox(label, value));
  root.append(grid);
}

function renderCandidateSelect() {
  const select = $("#candidate-select");
  const trial = state.primary;
  if (!trial) { select.replaceChildren(new Option("No experiment selected", "")); return; }
  const candidates = trial.candidates.slice(0, Number(control.iteration.value || 0));
  const previous = state.selectedCandidate;
  select.replaceChildren(...candidates.map((candidate) => new Option(`Candidate ${candidate.sequence} · ${candidate.classification || candidate.execution_status || "recorded"}`, String(candidate.sequence))));
  if (candidates.length) {
    const chosen = candidates.some((candidate) => candidate.sequence === previous) ? previous : candidates.at(-1).sequence;
    state.selectedCandidate = chosen;
    select.value = String(chosen);
  } else {
    state.selectedCandidate = null;
    select.add(new Option("No evaluated candidate yet", ""));
  }
}

function renderCandidateDetail() {
  const root = $("#candidate-detail");
  const eventRoot = $("#candidate-events");
  root.replaceChildren(); eventRoot.textContent = "No candidate selected.";
  const trial = state.primary;
  if (!trial || state.selectedCandidate === null) {
    root.className = "candidate-detail empty-state";
    root.textContent = "Advance playback to inspect a recorded candidate. Future outcomes are hidden until their step.";
    return;
  }
  const candidate = trial.candidates.find((item) => item.sequence === Number(state.selectedCandidate));
  if (!candidate) return;
  root.className = "candidate-detail";
  const rows = [
    ["Sequence", candidate.sequence], ["Coordinates", `x1 ${Number(candidate.candidate.x1).toFixed(5)}, x2 ${Number(candidate.candidate.x2).toFixed(5)}`],
    ["Observed classification", candidate.classification || "Unavailable"], ["Execution status", candidate.execution_status || candidate.status || "Unavailable"],
    ["Workflow phase", candidate.strategy_metadata?.cold_start ? "Latin Hypercube warm-up" : ["gpc_uncertainty", "gpc_boundary"].includes(trial.key.strategy) ? "Adaptive GPC" : STRATEGIES[trial.key.strategy].short],
    ["Candidate validation", candidate.validated ? "Valid" : candidate.validation_errors?.length ? candidate.validation_errors.join("; ") : "Unavailable"],
    ["Selection score", fmt(candidate.selection_score, 6)], ["Budget consumed", candidate.budget_consumed === true ? "Yes" : candidate.budget_consumed === false ? "No" : "Unavailable"],
  ];
  for (const [label, value] of rows) {
    const row = document.createElement("div"); row.className = "detail-row";
    const span = document.createElement("span"); span.textContent = label;
    const strong = document.createElement("strong"); strong.textContent = String(value);
    row.append(span, strong); root.append(row);
  }
  const rationale = document.createElement("div"); rationale.className = "rationale-box";
  rationale.textContent = candidate.selection_rationale || "Selection rationale was not recorded.";
  root.append(rationale);
  if (candidate.strategy_metadata?.prediction_status) {
    const gate = document.createElement("div"); gate.className = "detail-row";
    gate.innerHTML = `<span>GPC model state</span><strong></strong>`;
    gate.querySelector("strong").textContent = `${candidate.strategy_metadata.prediction_status} · ${candidate.strategy_metadata.prediction_reliability || "reliability unavailable"}`;
    root.append(gate);
  }
  const events = trial.transitions.filter((event) => event.candidate_sequence === candidate.sequence);
  eventRoot.textContent = events.length ? events.map((event) => `${event.sequence}. ${event.event}${event.decision ? ` — ${event.decision}` : ""}${event.reason ? ` — ${event.reason}` : ""}`).join("\n") : "No candidate-specific transition events were recorded.";
}

function renderMap(canvas, trial, model) {
  if (!canvas) return;
  const bounds = canvas.getBoundingClientRect();
  if (bounds.width < 10) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(bounds.width * dpr);
  canvas.height = Math.round(bounds.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const width = bounds.width, height = bounds.height;
  ctx.clearRect(0, 0, width, height);
  const margin = { left: 48, right: 16, top: 14, bottom: 42 };
  const plot = { x: margin.left, y: margin.top, w: width - margin.left - margin.right, h: height - margin.top - margin.bottom };
  canvas._plot = plot;
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, width, height);
  if (trial && $("#show-regions").checked) drawReferenceRaster(ctx, plot, trial.reference);
  const layerEnabled = control.modelEnabled.checked && model?.status === "AVAILABLE_RECONSTRUCTED_MODEL_STATE";
  $("#color-scale").classList.toggle("hidden", !layerEnabled);
  if (layerEnabled) drawModelLayer(ctx, plot, model, control.modelLayer.value);
  drawGridAndAxes(ctx, plot);
  if (trial) {
    if ($("#show-reference-boundary").checked) drawReferenceBoundaries(ctx, plot, trial.reference.boundaries);
    if ($("#show-common-boundary").checked) drawPointBoundary(ctx, plot, trial.common_boundary, "#5f4b8b", 3);
    if ($("#show-native-boundary").checked) drawPointBoundary(ctx, plot, trial.native_boundary, "#d18a00", 3);
    if ($("#show-current-boundary").checked && layerEnabled) drawPointBoundary(ctx, plot, model.current_boundary, "#007c91", 4, true);
    drawCandidates(ctx, plot, trial, state.completed);
  }
  canvas._plot = plot;
}

function drawReferenceRaster(ctx, plot, reference) {
  if (!reference?.classes?.length) return;
  const rows = reference.classes.length, cols = reference.classes[0].length;
  const offscreen = document.createElement("canvas"); offscreen.width = cols; offscreen.height = rows;
  const image = offscreen.getContext("2d").createImageData(cols, rows);
  for (let y = 0; y < rows; y += 1) for (let x = 0; x < cols; x += 1) {
    const color = hexToRgb(CLASS_PALE[reference.classes[y][x]] || "#f3f5f8");
    const index = (y * cols + x) * 4;
    image.data[index] = color.r; image.data[index + 1] = color.g; image.data[index + 2] = color.b; image.data[index + 3] = 255;
  }
  offscreen.getContext("2d").putImageData(image, 0, 0);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(offscreen, plot.x, plot.y, plot.w, plot.h);
}

function drawModelLayer(ctx, plot, model, layer) {
  const n = model.resolution;
  const cellW = plot.w / n, cellH = plot.h / n;
  if (layer === "acquisition") {
    const grid = model.acquisition_grid, size = model.acquisition_resolution;
    const max = Math.max(...grid.flat(), 1e-12), min = Math.min(...grid.flat());
    for (let row = 0; row < size; row += 1) for (let col = 0; col < size; col += 1) {
      const t = (grid[row][col] - min) / (max - min || 1);
      ctx.fillStyle = rampColor(t, "#fff4df", "#d55e00", .70);
      ctx.fillRect(plot.x + col * plot.w / size, plot.y + row * plot.h / size, plot.w / size + .5, plot.h / size + .5);
    }
    setColorScale("Lower score", "Higher score", "#fff4df", "#d55e00");
    return;
  }
  if (layer === "entropy") {
    const maxEntropy = Math.log(3);
    for (let row = 0; row < n; row += 1) for (let col = 0; col < n; col += 1) {
      ctx.fillStyle = rampColor(model.entropy[row][col] / maxEntropy, "#440154", "#fde725", .67);
      ctx.fillRect(plot.x + col * cellW, plot.y + row * cellH, cellW + .3, cellH + .3);
    }
    setColorScale("Low entropy", "High entropy", "#440154", "#fde725");
    return;
  }
  if (layer === "class") {
    const classNames = model.class_order;
    for (let row = 0; row < n; row += 1) for (let col = 0; col < n; col += 1) {
      const probabilities = model.probabilities[row][col];
      const index = probabilities.indexOf(Math.max(...probabilities));
      ctx.fillStyle = hexWithAlpha(CLASS_COLORS[classNames[index]], .55);
      ctx.fillRect(plot.x + col * cellW, plot.y + row * cellH, cellW + .3, cellH + .3);
    }
    setColorScale("Predicted class", "SAFE · WARNING · FAILURE", "#168a62", "#d3544d");
    return;
  }
  const className = layer.split(":")[1];
  const classIndex = model.class_order.indexOf(className);
  if (classIndex < 0) return;
  const base = CLASS_COLORS[className];
  for (let row = 0; row < n; row += 1) for (let col = 0; col < n; col += 1) {
    ctx.fillStyle = rampColor(model.probabilities[row][col][classIndex], "#ffffff", base, .78);
    ctx.fillRect(plot.x + col * cellW, plot.y + row * cellH, cellW + .3, cellH + .3);
  }
  setColorScale("0 probability", `P(${className}) = 1`, "#ffffff", base);
}

function setColorScale(low, high, from, to) {
  const scale = $("#color-scale");
  scale.classList.remove("hidden");
  $("#scale-low").textContent = low; $("#scale-high").textContent = high;
  $("#scale-gradient").style.background = `linear-gradient(90deg, ${from}, ${to})`;
}

function drawGridAndAxes(ctx, plot) {
  ctx.save(); ctx.strokeStyle = "#ffffffaa"; ctx.lineWidth = 1; ctx.setLineDash([]);
  for (let tick = 0; tick <= 1.0001; tick += .2) {
    const x = plot.x + tick * plot.w, y = plot.y + (1 - tick) * plot.h;
    ctx.beginPath(); ctx.moveTo(x, plot.y); ctx.lineTo(x, plot.y + plot.h); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(plot.x, y); ctx.lineTo(plot.x + plot.w, y); ctx.stroke();
  }
  ctx.strokeStyle = "#5c6c82"; ctx.lineWidth = 1; ctx.strokeRect(plot.x, plot.y, plot.w, plot.h);
  ctx.fillStyle = "#5c6c82"; ctx.font = "10px Segoe UI, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "top";
  for (let tick = 0; tick <= 1.0001; tick += .2) ctx.fillText(tick.toFixed(1), plot.x + tick * plot.w, plot.y + plot.h + 5);
  ctx.fillStyle = "#344563"; ctx.font = "11px Segoe UI, sans-serif"; ctx.textBaseline = "alphabetic";
  ctx.fillText("X1 · normalized", plot.x + plot.w / 2, plot.y + plot.h + 32);
  ctx.save(); ctx.translate(14, plot.y + plot.h / 2); ctx.rotate(-Math.PI / 2); ctx.fillText("X2 · normalized", 0, 0); ctx.restore();
  ctx.restore();
}

function drawReferenceBoundaries(ctx, plot, boundaries) {
  if (!boundaries) return;
  ctx.save(); ctx.strokeStyle = "#26364c"; ctx.lineWidth = 1.6; ctx.setLineDash([6, 4]);
  for (const points of Object.values(boundaries)) {
    if (!points.length) continue;
    ctx.beginPath(); points.forEach(([x, y], index) => { const px = plot.x + x * plot.w, py = plot.y + (1 - y) * plot.h; if (index === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py); }); ctx.stroke();
  }
  ctx.restore();
}

function drawPointBoundary(ctx, boundary, color, radius = 3, diamond = false) {
  if (!boundary?.points) return;
  ctx.save(); ctx.fillStyle = color; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = .8;
  for (const point of boundary.points) {
    const x = boundaryPointX(point), y = boundaryPointY(point);
    const px = ctx.canvas._plot.x + x * ctx.canvas._plot.w, py = ctx.canvas._plot.y + (1 - y) * ctx.canvas._plot.h;
    ctx.beginPath();
    if (diamond) { ctx.moveTo(px, py - radius); ctx.lineTo(px + radius, py); ctx.lineTo(px, py + radius); ctx.lineTo(px - radius, py); ctx.closePath(); }
    else ctx.arc(px, py, radius, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
  }
  ctx.restore();
}

function boundaryPointX(point) { return Number(point.x1); }
function boundaryPointY(point) { return Number(point.x2); }

function drawCandidates(ctx, plot, trial, completed) {
  const visible = trial.candidates.slice(0, completed);
  ctx.save();
  for (const candidate of visible) {
    const px = plot.x + Number(candidate.candidate.x1) * plot.w;
    const py = plot.y + (1 - Number(candidate.candidate.x2)) * plot.h;
    ctx.beginPath(); ctx.arc(px, py, 4.4, 0, Math.PI * 2);
    ctx.fillStyle = CLASS_COLORS[candidate.classification] || CLASS_COLORS.NOT_EVALUABLE;
    ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.3; ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#162b46"; ctx.font = "8px Segoe UI, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    ctx.fillText(String(candidate.sequence), px + 5, py - 5);
  }
  const next = trial.candidates[completed];
  if (next) {
    const px = plot.x + Number(next.candidate.x1) * plot.w;
    const py = plot.y + (1 - Number(next.candidate.x2)) * plot.h;
    ctx.beginPath(); ctx.arc(px, py, 8, 0, Math.PI * 2); ctx.strokeStyle = "#087e9b"; ctx.lineWidth = 2; ctx.setLineDash([3, 2]); ctx.stroke(); ctx.setLineDash([]);
  }
  ctx.restore();
}

function hexToRgb(hex) { const n = Number.parseInt(hex.replace("#", ""), 16); return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 }; }
function hexWithAlpha(hex, alpha) { const { r, g, b } = hexToRgb(hex); return `rgba(${r},${g},${b},${alpha})`; }
function rampColor(value, lowHex, highHex, alpha = 1) {
  const low = hexToRgb(lowHex), high = hexToRgb(highHex), t = Math.min(1, Math.max(0, value));
  return `rgba(${Math.round(low.r + (high.r - low.r) * t)},${Math.round(low.g + (high.g - low.g) * t)},${Math.round(low.b + (high.b - low.b) * t)},${alpha})`;
}

function onCanvasClick(event) {
  const canvas = event.currentTarget, trial = state.primary, plot = canvas._plot;
  if (!trial || !plot) return;
  const rect = canvas.getBoundingClientRect();
  const x = (event.clientX - rect.left - plot.x) / plot.w;
  const y = 1 - (event.clientY - rect.top - plot.y) / plot.h;
  if (x < 0 || x > 1 || y < 0 || y > 1) return;
  const visible = trial.candidates.slice(0, state.completed);
  let nearest = null, distance = Infinity;
  for (const candidate of visible) {
    const dx = Number(candidate.candidate.x1) - x, dy = Number(candidate.candidate.x2) - y;
    const current = dx * dx + dy * dy;
    if (current < distance) { distance = current; nearest = candidate; }
  }
  if (nearest && distance < .004) {
    state.selectedCandidate = nearest.sequence;
    $("#candidate-select").value = String(nearest.sequence);
    renderCandidateDetail();
  }
}

function step(delta) {
  if (!state.primary) return;
  control.iteration.value = String(Math.min(state.primary.candidates.length, Math.max(0, Number(control.iteration.value) + delta)));
  state.selectedCandidate = null;
  renderEverything(); updateModelLayers();
}

function stopPlayback() {
  if (state.timer !== null) window.clearInterval(state.timer);
  state.timer = null; $("#play").textContent = "▶ Play";
}

function startPlayback() {
  if (!state.primary) return;
  if (Number(control.iteration.value) >= state.primary.candidates.length) control.iteration.value = "0";
  stopPlayback();
  const speed = Number($("#speed").value);
  $("#play").textContent = "Ⅱ Pause";
  state.timer = window.setInterval(() => {
    if (Number(control.iteration.value) >= state.primary.candidates.length) { stopPlayback(); return; }
    step(1);
  }, 1100 / speed);
}

function attachEvents() {
  for (const element of [control.strategy, control.benchmark, control.budget]) element.addEventListener("change", () => { updateSeedOptions(Number(control.seed.value) || 202801); refreshCompareStrategyOptions(); loadPrimary(); });
  control.seed.addEventListener("change", loadPrimary);
  control.compareStrategy.addEventListener("change", () => loadComparison());
  control.compareMode.addEventListener("change", () => { refreshCompareStrategyOptions(); loadComparison(); });
  control.compare.addEventListener("change", () => { refreshCompareStrategyOptions(); loadComparison(); });
  $("#restart").addEventListener("click", () => { stopPlayback(); control.iteration.value = "0"; state.selectedCandidate = null; renderEverything(); updateModelLayers(); });
  $("#previous").addEventListener("click", () => { stopPlayback(); step(-1); });
  $("#next").addEventListener("click", () => { stopPlayback(); step(1); });
  $("#play").addEventListener("click", () => state.timer === null ? startPlayback() : stopPlayback());
  $("#speed").addEventListener("change", () => { if (state.timer !== null) startPlayback(); });
  control.iteration.addEventListener("input", () => { stopPlayback(); state.selectedCandidate = null; renderEverything(); updateModelLayers(); });
  control.modelEnabled.addEventListener("change", updateModelLayers);
  control.modelLayer.addEventListener("change", renderEverything);
  for (const selector of ["#show-regions", "#show-reference-boundary", "#show-common-boundary", "#show-native-boundary", "#show-current-boundary"]) $(selector).addEventListener("change", renderEverything);
  $("#candidate-select").addEventListener("change", (event) => { state.selectedCandidate = event.target.value ? Number(event.target.value) : null; renderCandidateDetail(); });
  $("#primary-map").addEventListener("click", onCanvasClick);
  window.addEventListener("resize", renderEverything);
}

async function initialize() {
  attachEvents();
  try {
    state.catalog = await getJson("/api/catalog");
    populateControls();
    setLoadStatus("Study catalog validated", "ready");
    await loadPrimary();
  } catch (error) {
    setLoadStatus("Local data unavailable", "error");
    $("#experiment-meta").textContent = `The visualizer could not load its local study catalog: ${error.message}`;
    showToast(error.message);
  }
}

initialize();
