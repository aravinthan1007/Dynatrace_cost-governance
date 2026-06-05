const resultEl = document.getElementById("result");
const agentResultEl = document.getElementById("agent-result");

function parseForm(form) {
  const data = new FormData(form);
  const json = {};
  for (const [key, value] of data.entries()) {
    const input = form.elements[key];
    if (input?.type === "checkbox") {
      json[key] = input.checked;
    } else if (input?.type === "number") {
      json[key] = value === "" ? null : Number(value);
    } else {
      json[key] = value;
    }
  }
  return json;
}

function setLoading(el, message) {
  el.classList.remove("empty");
  el.textContent = message;
}

function renderEstimate(data) {
  const lines = [];
  lines.push(`<div class="summary">${data.summary}</div>`);
  lines.push(`<span class="pill">Monthly ${data.monthly_total_gb} GB</span>`);
  lines.push(`<span class="pill">$${data.monthly_total_cost_usd}/month</span>`);
  lines.push(`<span class="pill warn">Range $${data.low_estimate_usd} - $${data.high_estimate_usd}</span>`);
  lines.push(`<div class="finding"><h3>Cost contract</h3><div>${data.cost_contract}</div></div>`);
  for (const item of data.line_items) {
    lines.push(
      `<div class="finding"><h3>${item.label}</h3><div><span class="money">$${item.monthly_cost_usd}/month</span> across ${item.monthly_gb} GB</div><div>${item.rationale}</div></div>`
    );
  }
  lines.push(`<div class="finding"><h3>Assumptions</h3><ul>${data.assumptions.map((item) => `<li>${item}</li>`).join("")}</ul></div>`);
  resultEl.classList.remove("empty");
  resultEl.innerHTML = lines.join("");
}

function renderOptimize(data) {
  const lines = [];
  lines.push(`<div class="summary">${data.summary}</div>`);
  if (data.simulated) {
    lines.push(`<span class="pill warn">Demo-safe fallback</span>`);
  } else {
    lines.push(`<span class="pill">Live Dynatrace evidence</span>`);
  }
  for (const finding of data.findings) {
    lines.push(
      `<div class="finding">
        <h3>${finding.title}</h3>
        <div><span class="money">$${finding.annualized_savings_usd.toLocaleString()}/year</span> • ${finding.severity}</div>
        <p>${finding.impact}</p>
        <p><strong>Recommendation:</strong> ${finding.recommendation}</p>
        <ul>${finding.evidence.map((item) => `<li>${item}</li>`).join("")}</ul>
      </div>`
    );
  }

  if (data.executed_queries?.length) {
    lines.push(
      `<div class="finding"><h3>Executed queries</h3><ul>${data.executed_queries
        .map(
          (item) =>
            `<li><code>${item.name}</code> • ${item.status}${item.note ? ` — ${item.note}` : ""}</li>`
        )
        .join("")}</ul></div>`
    );
  }

  if (data.actions?.length) {
    lines.push(
      `<div class="finding"><h3>Actions</h3><ul>${data.actions
        .map((item) => `<li>${item.name}: ${item.status} — ${item.detail}</li>`)
        .join("")}</ul></div>`
    );
  }

  if (data.artifacts?.length) {
    lines.push(
      `<div class="finding"><h3>Artifacts</h3><ul>${data.artifacts
        .map((item) => `<li><code>${item}</code></li>`)
        .join("")}</ul></div>`
    );
  }

  if (data.notes?.length) {
    lines.push(
      `<div class="finding"><h3>Notes</h3><ul>${data.notes.map((item) => `<li>${item}</li>`).join("")}</ul></div>`
    );
  }

  resultEl.classList.remove("empty");
  resultEl.innerHTML = lines.join("");
}

document.getElementById("estimate-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  setLoading(resultEl, "Building a cost contract...");
  const payload = parseForm(event.target);
  payload.environments = ["prod", "staging"];

  const response = await fetch("/api/estimate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  renderEstimate(data);
});

document.getElementById("optimize-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  setLoading(resultEl, "Interrogating observability value...");
  const payload = parseForm(event.target);

  const response = await fetch("/api/optimize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  renderOptimize(data);
});

document.getElementById("agent-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  setLoading(agentResultEl, "Running ADK agent...");
  const payload = parseForm(event.target);

  const response = await fetch("/api/agent/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  agentResultEl.classList.remove("empty");
  if (response.ok) {
    agentResultEl.textContent = `${data.response}\n\nEvents seen: ${data.events_seen}`;
  } else {
    agentResultEl.textContent = data.detail || "Agent execution failed.";
  }
});
