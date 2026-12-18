"use strict";

const state = {
  runs: [],
  selectedRunId: null,
  selectedStep: null,
  steps: [],
};

const runList = document.querySelector("#run-list");
const title = document.querySelector("#run-title");
const statusBadge = document.querySelector("#run-status");
const timeline = document.querySelector("#timeline");
const stepDetail = document.querySelector("#step-detail");
const stepCount = document.querySelector("#step-count");
const selectedStepLabel = document.querySelector("#selected-step-label");
const patchEditor = document.querySelector("#patch-json");
const forkButton = document.querySelector("#fork-button");
const diffView = document.querySelector("#diff-view");
const compareBase = document.querySelector("#compare-base");
const compareFork = document.querySelector("#compare-fork");
const message = document.querySelector("#message");

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (body.detail) detail = body.detail;
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
    throw new Error(detail);
  }
  return response.json();
}

function showMessage(text, isError) {
  message.textContent = text;
  message.className = isError ? "message error" : "message";
}

function runLabel(run) {
  return run.name || run.run_id;
}

function buildRunTree() {
  const children = new Map();
  for (const run of state.runs) {
    const parentId = run.parent_run_id || "";
    if (!children.has(parentId)) children.set(parentId, []);
    children.get(parentId).push(run);
  }

  const ordered = [];
  const visited = new Set();
  function visit(parentId, depth) {
    for (const run of children.get(parentId) || []) {
      if (visited.has(run.run_id)) continue;
      visited.add(run.run_id);
      ordered.push({ run, depth });
      visit(run.run_id, depth + 1);
    }
  }
  visit("", 0);
  for (const run of state.runs) {
    if (!visited.has(run.run_id)) ordered.push({ run, depth: 0 });
  }
  return ordered;
}

function renderRuns() {
  const buttons = buildRunTree().map(({ run, depth }) => {
    const button = element(
      "button",
      `run-item${run.parent_run_id ? " fork" : ""}${run.run_id === state.selectedRunId ? " selected" : ""}`,
    );
    button.type = "button";
    button.style.paddingLeft = `${9 + Math.min(depth, 5) * 16}px`;
    const name = element("span", "run-name", runLabel(run));
    const meta = element("span", "run-meta", `${run.status} · ${run.run_id}`);
    button.append(name, meta);
    button.addEventListener("click", () => loadRun(run.run_id));
    return button;
  });
  runList.replaceChildren(...buttons);
  renderCompareOptions();
}

function renderCompareOptions() {
  function optionsFor(select, emptyLabel) {
    const placeholder = element("option", "", emptyLabel);
    placeholder.value = "";
    const options = state.runs.map((run) => {
      const option = element("option", "", `${runLabel(run)} (${run.run_id})`);
      option.value = run.run_id;
      return option;
    });
    const currentValue = select.value;
    select.replaceChildren(placeholder, ...options);
    if (state.runs.some((run) => run.run_id === currentValue)) select.value = currentValue;
  }
  optionsFor(compareBase, "Base run");
  optionsFor(compareFork, "Fork run");
}

function valueText(value) {
  if (value === undefined) return "null";
  return JSON.stringify(value, null, 2);
}

function selectStep(step) {
  state.selectedStep = step.step_index;
  for (const node of timeline.querySelectorAll(".timeline-node")) {
    node.classList.toggle("selected", Number(node.dataset.stepIndex) === step.step_index);
  }
  selectedStepLabel.textContent = `Step ${step.step_index}: ${step.name}`;
  patchEditor.value = valueText(step.output_data);
  forkButton.disabled = false;
  const cells = [
    ["Kind", step.kind],
    ["Latency", `${step.latency_ms} ms`],
    ["Tokens", `${step.tokens_in} in / ${step.tokens_out} out`],
    ["Error", step.error || "None"],
  ].map(([label, value]) => {
    const cell = element("div", `detail-cell${label === "Error" && step.error ? " error" : ""}`);
    cell.append(element("span", "", label), element("strong", "", String(value)));
    return cell;
  });
  stepDetail.replaceChildren(...cells);
}

function renderTimeline() {
  if (!state.steps.length) {
    timeline.className = "timeline empty-state";
    timeline.textContent = "This run has no recorded steps.";
    stepCount.textContent = "0 steps";
    stepDetail.replaceChildren();
    return;
  }

  timeline.className = "timeline";
  stepCount.textContent = `${state.steps.length} step${state.steps.length === 1 ? "" : "s"}`;
  const nodes = state.steps.map((step) => {
    const button = element(
      "button",
      `timeline-node${step.error ? " error" : ""}${step.step_index === state.selectedStep ? " selected" : ""}`,
    );
    button.type = "button";
    button.dataset.stepIndex = String(step.step_index);
    button.setAttribute("aria-label", `Step ${step.step_index}: ${step.name}`);
    button.append(
      element("span", "timeline-dot", step.error ? "!" : String(step.step_index + 1)),
      element("span", "timeline-label", step.name),
    );
    button.addEventListener("click", () => selectStep(step));
    return button;
  });
  timeline.replaceChildren(...nodes);
  const selected = state.steps.find((step) => step.step_index === state.selectedStep);
  if (selected) selectStep(selected);
  else {
    stepDetail.replaceChildren();
    selectedStepLabel.textContent = "Select a timeline step";
    forkButton.disabled = true;
  }
}

async function loadRun(runId) {
  showMessage("", false);
  try {
    const result = await request(`/api/runs/${encodeURIComponent(runId)}`);
    state.selectedRunId = runId;
    state.steps = result.steps;
    state.selectedStep = null;
    title.textContent = runLabel(result.run);
    statusBadge.textContent = result.run.status;
    statusBadge.className = `status-badge ${result.run.status}`;
    patchEditor.value = "";
    diffView.className = "diff-view empty-state";
    diffView.textContent = "Fork a run or choose two runs to compare.";
    renderRuns();
    renderTimeline();
  } catch (error) {
    showMessage(error.message, true);
  }
}

function renderDiff(result) {
  if (!result.diffs.length) {
    diffView.className = "diff-view empty-state";
    diffView.textContent = "No steps to compare.";
    return;
  }
  diffView.className = "diff-view";
  const rows = result.diffs.map((diff) => {
    const row = element("article", `diff-row${diff.changed ? " changed" : ""}`);
    row.append(element("div", "diff-name", `${diff.changed ? "Changed" : "Unchanged"} · ${diff.name}`));
    for (const [label, value] of [["Before", diff.before], ["After", diff.after]]) {
      const cell = element("div");
      cell.append(element("p", "diff-caption", label), element("pre", "diff-value", valueText(value)));
      row.append(cell);
    }
    return row;
  });
  diffView.replaceChildren(...rows);
}

async function forkSelectedRun() {
  if (!state.selectedRunId || state.selectedStep === null) return;
  let patchedOutput;
  try {
    patchedOutput = JSON.parse(patchEditor.value);
  } catch (error) {
    showMessage(`Patch must be valid JSON: ${error.message}`, true);
    return;
  }

  forkButton.disabled = true;
  showMessage("Creating fork and replaying downstream steps…", false);
  try {
    const result = await request(
      `/api/runs/${encodeURIComponent(state.selectedRunId)}/fork`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ step_index: state.selectedStep, patched_output: patchedOutput }),
      },
    );
    await refreshRuns();
    compareBase.value = result.base_run_id;
    compareFork.value = result.fork_run_id;
    renderDiff(result);
    showMessage(`Fork created: ${result.fork_run_id}`, false);
  } catch (error) {
    showMessage(error.message, true);
  } finally {
    forkButton.disabled = state.selectedStep === null;
  }
}

async function compareRuns() {
  if (!compareBase.value || !compareFork.value) {
    showMessage("Choose both runs before comparing.", true);
    return;
  }
  try {
    const result = await request(
      `/api/diff/${encodeURIComponent(compareBase.value)}/${encodeURIComponent(compareFork.value)}`,
    );
    renderDiff(result);
    showMessage("", false);
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function refreshRuns() {
  state.runs = await request("/api/runs");
  renderRuns();
  if (state.selectedRunId && state.runs.some((run) => run.run_id === state.selectedRunId)) {
    await loadRun(state.selectedRunId);
  } else if (state.runs.length) {
    await loadRun(state.runs[0].run_id);
  } else {
    title.textContent = "Select a run";
    statusBadge.textContent = "Waiting";
    statusBadge.className = "status-badge";
  }
}

document.querySelector("#refresh-runs").addEventListener("click", () => {
  refreshRuns().catch((error) => showMessage(error.message, true));
});
forkButton.addEventListener("click", forkSelectedRun);
document.querySelector("#compare-button").addEventListener("click", compareRuns);

refreshRuns().catch((error) => showMessage(error.message, true));
