const STORAGE_KEY = "household-expenses-v1";

const form = document.getElementById("expense-form");
const dateInput = document.getElementById("date");
const amountInput = document.getElementById("amount");
const categoryInput = document.getElementById("category");
const payerInput = document.getElementById("payer");
const descriptionInput = document.getElementById("description");

const monthFilter = document.getElementById("month-filter");
const totalAmountEl = document.getElementById("total-amount");
const totalCountEl = document.getElementById("total-count");
const byCategoryEl = document.getElementById("by-category");
const byPayerEl = document.getElementById("by-payer");

const tableBody = document.getElementById("expense-body");
const emptyState = document.getElementById("empty-state");
const exportBtn = document.getElementById("export-btn");
const clearBtn = document.getElementById("clear-btn");

let expenses = loadExpenses();

function loadExpenses() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveExpenses() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(expenses));
}

function formatCurrency(value) {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function todayIso() {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  return new Date(d.getTime() - offset * 60000).toISOString().slice(0, 10);
}

function currentMonthIso() {
  return todayIso().slice(0, 7);
}

function filteredExpenses() {
  const month = monthFilter.value;
  if (!month) return expenses.slice();
  return expenses.filter((e) => e.date.startsWith(month));
}

function renderTable() {
  const rows = filteredExpenses().sort((a, b) => b.date.localeCompare(a.date));
  tableBody.innerHTML = "";

  if (rows.length === 0) {
    emptyState.style.display = "block";
    return;
  }
  emptyState.style.display = "none";

  for (const e of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${escapeHtml(e.date)}</td>
      <td>${escapeHtml(e.category)}</td>
      <td>${escapeHtml(e.description || "")}</td>
      <td>${escapeHtml(e.payer)}</td>
      <td class="num">${formatCurrency(e.amount)}</td>
      <td class="num"><button class="delete-btn" data-id="${e.id}" title="Delete">✕</button></td>
    `;
    tableBody.appendChild(tr);
  }
}

function renderSummary() {
  const rows = filteredExpenses();
  const total = rows.reduce((sum, e) => sum + e.amount, 0);
  totalAmountEl.textContent = formatCurrency(total);
  totalCountEl.textContent = rows.length.toString();

  const byCat = aggregate(rows, "category");
  const byPay = aggregate(rows, "payer");

  renderBreakdown(byCategoryEl, byCat, total);
  renderBreakdown(byPayerEl, byPay, total);
}

function aggregate(rows, key) {
  const map = new Map();
  for (const r of rows) {
    map.set(r[key], (map.get(r[key]) || 0) + r.amount);
  }
  return [...map.entries()].sort((a, b) => b[1] - a[1]);
}

function renderBreakdown(el, entries, total) {
  el.innerHTML = "";
  if (entries.length === 0) {
    const li = document.createElement("li");
    li.className = "empty";
    li.textContent = "Nothing here yet.";
    el.appendChild(li);
    return;
  }
  for (const [label, value] of entries) {
    const pct = total > 0 ? ((value / total) * 100).toFixed(0) : 0;
    const li = document.createElement("li");
    li.innerHTML = `
      <span>${escapeHtml(label)} <small style="color:var(--muted)">(${pct}%)</small></span>
      <strong>${formatCurrency(value)}</strong>
    `;
    el.appendChild(li);
  }
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function render() {
  renderTable();
  renderSummary();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const amount = parseFloat(amountInput.value);
  if (!Number.isFinite(amount) || amount <= 0) return;

  const expense = {
    id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()),
    date: dateInput.value,
    amount,
    category: categoryInput.value,
    payer: payerInput.value.trim(),
    description: descriptionInput.value.trim(),
  };

  expenses.push(expense);
  saveExpenses();
  render();

  amountInput.value = "";
  descriptionInput.value = "";
  amountInput.focus();
});

tableBody.addEventListener("click", (event) => {
  const btn = event.target.closest(".delete-btn");
  if (!btn) return;
  const id = btn.dataset.id;
  expenses = expenses.filter((e) => e.id !== id);
  saveExpenses();
  render();
});

monthFilter.addEventListener("change", render);

clearBtn.addEventListener("click", () => {
  if (expenses.length === 0) return;
  if (!confirm("Delete all expenses? This cannot be undone.")) return;
  expenses = [];
  saveExpenses();
  render();
});

exportBtn.addEventListener("click", () => {
  const rows = filteredExpenses().sort((a, b) => a.date.localeCompare(b.date));
  if (rows.length === 0) {
    alert("No expenses to export.");
    return;
  }
  const header = ["Date", "Category", "Description", "Paid by", "Amount"];
  const csv = [header, ...rows.map((e) => [e.date, e.category, e.description || "", e.payer, e.amount.toFixed(2)])]
    .map((row) => row.map(csvCell).join(","))
    .join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const suffix = monthFilter.value || "all";
  a.href = url;
  a.download = `expenses-${suffix}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
});

function csvCell(value) {
  const s = String(value);
  if (/[",\n]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

dateInput.value = todayIso();
monthFilter.value = currentMonthIso();
render();
