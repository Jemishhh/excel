async function fetchJSON(path) {
  const res = await fetch(path);
  return res.json();
}

async function loadSheets() {
  const data = await fetchJSON("/api/sheets");
  const list = document.getElementById("sheetList");
  list.innerHTML = "";
  data.sheets.forEach((s) => {
    const btn = document.createElement("button");
    btn.textContent = s;
    btn.className = "btn";
    btn.onclick = () => showSheet(s);
    list.appendChild(btn);
    list.appendChild(document.createElement("br"));
  });
}

async function showSheet(name) {
  document.getElementById("selectedSheet").textContent = name;
  const data = await fetchJSON("/api/sheet/" + encodeURIComponent(name));
  const view = document.getElementById("sheetView");
  view.innerHTML = "";
  const cells = data.cells;
  // make a simple table of first 30 rows/15 cols
  const coords = Object.keys(cells);
  const rows = {};
  coords.forEach((c) => {
    const m = c.match(/([A-Z]+)(\d+)/);
    if (!m) return;
    const col = m[1];
    const row = parseInt(m[2], 10);
    if (row > 60) return;
    if (!rows[row]) rows[row] = {};
    rows[row][col] = cells[c];
  });
  const table = document.createElement("table");
  const header = document.createElement("tr");
  header.appendChild(document.createElement("th"));
  const cols = [];
  for (let c = 1; c <= 15; c++) {
    cols.push(colLabel(c));
    header.appendChild(th(cols[cols.length - 1]));
  }
  table.appendChild(header);
  Object.keys(rows)
    .sort((a, b) => a - b)
    .forEach((rn) => {
      const tr = document.createElement("tr");
      tr.appendChild(th(rn));
      cols.forEach((col) => {
        const td = document.createElement("td");
        const key = col + rn;
        if (rows[rn][col]) {
          const cell = rows[rn][col];
          td.textContent =
            cell.value === null ? cell.formula || "" : String(cell.value);
          if (cell.formula) td.title = cell.formula;
        }
        tr.appendChild(td);
      });
      table.appendChild(tr);
    });
  view.appendChild(table);
}

async function loadSnapshotAndDraw() {
  const snap = await fetchJSON("/api/snapshot");
  // try to draw charts for Cash Inflow, Cash Outflow, Investments
  const chartEl = document.getElementById("chartMain");
  const ctx = chartEl.getContext("2d");
  const datasets = [];
  const labels = [];
  function trySheet(name, labelPrefix) {
    const s = snap.sheets[name];
    if (!s) return;
    // find rows that look like years by scanning coordinates B* and numeric values
    const years = [];
    const series = {};
    Object.keys(s).forEach((coord) => {
      const m = coord.match(/([A-Z]+)(\d+)/);
      if (!m) return;
      const col = m[1];
      const row = parseInt(m[2], 10);
      // Year likely in column B
      if (col === "B" && typeof s[coord] === "number")
        years.push({ row, year: s[coord] });
    });
    years.sort((a, b) => a.row - b.row);
    if (years.length === 0) return;
    // use rows found to create series sums per row across columns C..Z
    const yrs = years.map((x) => x.year);
    if (labels.length === 0) labels.push(...yrs);
    const values = years.map((y) => {
      // sum numeric cells in that row across columns C..Z
      let sum = 0;
      for (let c = 3; c < 30; c++) {
        const col = colLabel(c);
        const key = col + y.row;
        const v = s[key];
        if (typeof v === "number") sum += v;
      }
      return sum;
    });
    datasets.push({ label: labelPrefix + " total", data: values, fill: false });
  }
  trySheet("Cash Inflow - Summary", "Income");
  trySheet("Cash Outflow - Summary", "Expenses");
  trySheet("Investments", "Investments");
  if (window._mainChart) window._mainChart.destroy();
  window._mainChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: labels,
      datasets: datasets.map((d, i) =>
        Object.assign(
          {
            borderColor: ["#1f77b4", "#ff7f0e", "#2ca02c"][i % 3],
            tension: 0.2,
          },
          d
        )
      ),
    },
    options: { responsive: true, plugins: { legend: { display: true } } },
  });
}

function th(text) {
  const e = document.createElement("th");
  e.textContent = text;
  return e;
}
function colLabel(n) {
  let s = "";
  while (n > 0) {
    let m = (n - 1) % 26;
    s = String.fromCharCode(65 + m) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

document.getElementById("detectCases").addEventListener("click", async () => {
  const out = document.getElementById("cases");
  out.textContent = "Detecting...";
  const data = await fetchJSON("/api/detect_cases");
  out.innerHTML = "";
  if (data.if_patterns && data.if_patterns.length) {
    data.if_patterns.forEach((p) => {
      const div = document.createElement("div");
      div.innerHTML = `<div><strong>${
        p.source
      }</strong> -> case cells: ${p.case_cells.join(", ")}</div>`;
      const btnGroup = document.createElement("div");
      p.case_cells.forEach((c, i) => {
        const b = document.createElement("button");
        b.textContent = "Show case " + (i + 1);
        b.onclick = async () => {
          // p.source is like Sheet!A1
          const [s, coord] = p.source.split("!");
          const cell = await fetchJSON(
            `/api/cell?sheet=${encodeURIComponent(s)}&cell=${encodeURIComponent(
              c
            )}`
          );
          alert(`Cell ${c} value: ${cell.value}\nformula: ${cell.formula}`);
        };
        btnGroup.appendChild(b);
      });
      div.appendChild(btnGroup);
      out.appendChild(div);
    });
  } else {
    out.textContent = "No IF-case patterns detected automatically.";
  }
  // also populate toggle controls for simulation
  const tc = document.getElementById("toggleControls");
  tc.innerHTML = "";
  if (data.if_patterns && data.if_patterns.length) {
    data.if_patterns.forEach((p, idx) => {
      const root = document.createElement("div");
      root.className = "small";
      root.innerHTML = `<div><strong>${p.source}</strong></div>`;
      p.case_cells.forEach((c, i) => {
        const btn = document.createElement("button");
        btn.textContent = `Toggle ${idx + 1}: Case ${i + 1}`;
        btn.onclick = async () => {
          // fetch snapshot baseline and show differences for referenced cells
          const snap = await fetchJSON("/api/snapshot");
          const sname = p.source.split("!")[0];
          const caseCell = c.replace(/\$/g, "");
          const resp = await fetchJSON(
            `/api/cell?sheet=${encodeURIComponent(
              sname
            )}&cell=${encodeURIComponent(caseCell)}`
          );
          alert(
            `Case ${i + 1} value: ${resp.value} (formula: ${resp.formula})`
          );
        };
        root.appendChild(btn);
      });
      tc.appendChild(root);
    });
  } else {
    tc.textContent = "No case toggles detected.";
  }
});

document.getElementById("recompute").addEventListener("click", async () => {
  const btn = document.getElementById("recompute");
  btn.disabled = true;
  btn.textContent = "Computing...";
  const res = await fetch("/api/recompute", { method: "POST" }).then((r) =>
    r.json()
  );
  alert("Snapshot saved. " + (res.saved_to || ""));
  btn.disabled = false;
  btn.textContent = "Compute & Save Snapshot";
  await loadSnapshotAndDraw();
});

document.getElementById("sendChat").addEventListener("click", async () => {
  const key = document.getElementById("apiKey").value.trim();
  const prompt = document.getElementById("chatPrompt").value.trim();
  const out = document.getElementById("chatResponse");
  out.textContent = "Asking...";
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key, prompt }),
  }).then((r) => r.json());
  if (resp.error) out.textContent = "Error: " + resp.error;
  else if (!resp.ok)
    out.textContent =
      "Model: " + resp.answer + "\n(Reply may be low confidence)";
  else out.textContent = resp.answer;
});

// initial snapshot draw
loadSnapshotAndDraw();

async function loadGraphPreview() {
  const g = await fetchJSON("/api/formula_graph");
  const keys = Object.keys(g).slice(0, 30);
  const el = document.getElementById("graphPreview");
  el.innerHTML = "";
  keys.forEach((k) => {
    const d = g[k];
    const div = document.createElement("div");
    div.textContent = `${k} => refs: ${d.refs.slice(0, 5).join(", ")}`;
    el.appendChild(div);
  });
}

loadSheets();
loadGraphPreview();
