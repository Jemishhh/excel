let currentCase = 1;
let mainChart = null;

async function fetchJSON(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function formatCurrency(val) {
  if (val === null || val === undefined) return "₹0";
  return "₹" + (typeof val === "number" ? val.toLocaleString("en-IN") : val);
}

async function loadDashboard(caseNum = 1) {
  try {
    const data = await fetchJSON(`/api/dashboard?case=${caseNum}`);
    currentCase = caseNum;

    // Update biography
    const bio = data.biography;
    document.getElementById("bio-name").textContent = bio.name || "-";
    document.getElementById("bio-age").textContent = bio.age || "-";
    document.getElementById("bio-dep").textContent = bio.dependent || "-";
    document.getElementById("bio-ctc").textContent = formatCurrency(
      bio.annual_ctc
    );
    document.getElementById("bio-cash").textContent = formatCurrency(
      bio.cash_in_hand
    );

    // Update goals
    const goalsContainer = document.getElementById("goals-container");
    goalsContainer.innerHTML = "";
    data.goals.forEach((goal) => {
      const goalDiv = document.createElement("div");
      goalDiv.className = "goal-item";
      goalDiv.innerHTML = `
        <div class="goal-title">${goal.particular}</div>
        <div class="goal-value">Value: ${formatCurrency(
          goal.value
        )} | Target Age: ${goal.age}</div>
      `;
      goalsContainer.appendChild(goalDiv);
    });

    // Update income/expense tables
    const incomeBody = document.getElementById("income-body");
    incomeBody.innerHTML = "";
    data.income_expense.income.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${row.year}</td><td>${formatCurrency(
        row.total
      )}</td>`;
      incomeBody.appendChild(tr);
    });

    const expenseBody = document.getElementById("expense-body");
    expenseBody.innerHTML = "";
    data.income_expense.expense.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${row.year}</td><td>${formatCurrency(
        row.total
      )}</td>`;
      expenseBody.appendChild(tr);
    });

    // Draw chart
    drawChart(data.income_expense);

    // Update commute metrics
    const commute = data.commute;
    const commGr = document.getElementById("commute-grid");
    commGr.innerHTML = `
      <div class="metric-card">
        <div class="metric-label">Inflation Rate</div>
        <div class="metric-value">${(commute.inflation_rate * 100).toFixed(
          1
        )}%</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Fuel Inflation</div>
        <div class="metric-value">${(commute.fuel_inflation * 100).toFixed(
          1
        )}%</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Discount Rate</div>
        <div class="metric-value">${(commute.discount_rate * 100).toFixed(
          1
        )}%</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Working Days/Year</div>
        <div class="metric-value">${commute.working_days}</div>
      </div>
    `;
  } catch (err) {
    console.error("Error loading dashboard:", err);
    alert("Failed to load dashboard: " + err.message);
  }
}

function drawChart(ied) {
  const ctx = document.getElementById("ieChart").getContext("2d");

  const incomeYears = ied.income.map((x) => x.year);
  const incomeTotals = ied.income.map((x) => x.total || 0);
  const expenseTotals = ied.expense.map((x) => x.total || 0);

  if (mainChart) mainChart.destroy();

  mainChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: incomeYears,
      datasets: [
        {
          label: "Income",
          data: incomeTotals,
          backgroundColor: "#667eea",
          borderRadius: 6,
        },
        {
          label: "Expense",
          data: expenseTotals,
          backgroundColor: "#f093fb",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          beginAtZero: true,
          ticks: {
            callback: (val) => "₹" + (val / 100000).toFixed(0) + "L",
          },
        },
      },
      plugins: {
        legend: {
          display: true,
          position: "top",
        },
      },
    },
  });
}

// Event listeners for case toggle
document.querySelectorAll(".case-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document
      .querySelectorAll(".case-btn")
      .forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const caseNum = parseInt(btn.dataset.case);
    loadDashboard(caseNum);
  });
});

// Chat functionality
document.getElementById("saveKey").addEventListener("click", async () => {
  const key = document.getElementById("apiKey").value.trim();
  if (!key) {
    alert("Please enter your OpenAI API key");
    return;
  }
  try {
    await fetch("/api/store-key", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key }),
    });
    alert("API key saved for this session");
  } catch (err) {
    alert("Error saving key: " + err.message);
  }
});

document.getElementById("sendChat").addEventListener("click", async () => {
  const prompt = document.getElementById("chatPrompt").value.trim();
  const errDiv = document.getElementById("chatError");
  const respDiv = document.getElementById("chatResponse");
  const respText = document.getElementById("responseText");

  if (!prompt) {
    errDiv.textContent = "Please enter a question";
    errDiv.style.display = "block";
    return;
  }

  errDiv.style.display = "none";
  respDiv.style.display = "block";
  respText.textContent = "Thinking...";

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    const data = await res.json();

    if (data.error) {
      errDiv.textContent = data.error;
      errDiv.style.display = "block";
      respDiv.style.display = "none";
      return;
    }

    let text = data.answer;
    if (!data.ok) text = "⚠️ " + text + "\n(Model indicated low confidence)";
    if (data.search_context && data.search_context.length > 0) {
      text += "\n\n📌 Related data:\n";
      data.search_context.forEach((r) => {
        text += `- ${r.sheet} ${r.cell}: ${r.value}\n`;
      });
    }
    respText.textContent = text;
    respDiv.style.display = "block";
  } catch (err) {
    errDiv.textContent = "Error: " + err.message;
    errDiv.style.display = "block";
    respDiv.style.display = "none";
  }
});

// Initial load
document.addEventListener("DOMContentLoaded", () => {
  loadDashboard(1);
});
