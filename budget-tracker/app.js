const STORAGE_KEY = "budgetly.transactions";
const THEME_KEY = "budgetly.theme";

const CATEGORY_ICONS = {
  Food: "🍔",
  Transport: "🚗",
  Housing: "🏠",
  Utilities: "💡",
  Entertainment: "🎬",
  Health: "💊",
  Shopping: "🛍️",
  Salary: "💰",
  Other: "📦",
};

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

let transactions = loadTransactions();
let currentType = "expense";
let categoryFilter = "all";

const els = {
  form: document.getElementById("txForm"),
  desc: document.getElementById("txDesc"),
  amount: document.getElementById("txAmount"),
  category: document.getElementById("txCategory"),
  date: document.getElementById("txDate"),
  typeSegment: document.getElementById("typeSegment"),
  list: document.getElementById("txList"),
  emptyState: document.getElementById("emptyState"),
  breakdown: document.getElementById("breakdown"),
  breakdownEmpty: document.getElementById("breakdownEmpty"),
  statBalance: document.getElementById("statBalance"),
  statIncome: document.getElementById("statIncome"),
  statExpense: document.getElementById("statExpense"),
  filterCategory: document.getElementById("filterCategory"),
  themeToggle: document.getElementById("themeToggle"),
};

function loadTransactions() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveTransactions() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(transactions));
}

function initTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  if (saved) {
    document.documentElement.setAttribute("data-theme", saved);
  }
  updateThemeIcon();
}

function updateThemeIcon() {
  const current =
    document.documentElement.getAttribute("data-theme") ||
    (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  els.themeToggle.textContent = current === "dark" ? "☀️" : "🌙";
}

els.themeToggle.addEventListener("click", () => {
  const current =
    document.documentElement.getAttribute("data-theme") ||
    (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem(THEME_KEY, next);
  updateThemeIcon();
});

els.typeSegment.addEventListener("click", (e) => {
  const btn = e.target.closest(".seg-btn");
  if (!btn) return;
  currentType = btn.dataset.type;
  els.typeSegment.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
});

els.form.addEventListener("submit", (e) => {
  e.preventDefault();
  const desc = els.desc.value.trim();
  const amount = parseFloat(els.amount.value);
  if (!desc || !amount || amount <= 0) return;

  transactions.unshift({
    id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()),
    type: currentType,
    desc,
    amount,
    category: els.category.value,
    date: els.date.value || new Date().toISOString().slice(0, 10),
  });

  saveTransactions();
  els.form.reset();
  els.date.value = todayISO();
  render();
});

els.filterCategory.addEventListener("change", () => {
  categoryFilter = els.filterCategory.value;
  render();
});

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function deleteTransaction(id) {
  transactions = transactions.filter((t) => t.id !== id);
  saveTransactions();
  render();
}

function formatDate(iso) {
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function render() {
  renderStats();
  renderCategoryFilter();
  renderList();
  renderBreakdown();
}

function renderStats() {
  const income = transactions.filter((t) => t.type === "income").reduce((s, t) => s + t.amount, 0);
  const expense = transactions.filter((t) => t.type === "expense").reduce((s, t) => s + t.amount, 0);
  els.statIncome.textContent = currency.format(income);
  els.statExpense.textContent = currency.format(expense);
  els.statBalance.textContent = currency.format(income - expense);
}

function renderCategoryFilter() {
  const categories = [...new Set(transactions.map((t) => t.category))].sort();
  const current = els.filterCategory.value;
  els.filterCategory.innerHTML =
    '<option value="all">All categories</option>' +
    categories.map((c) => `<option value="${c}">${c}</option>`).join("");
  els.filterCategory.value = categories.includes(current) ? current : "all";
}

function renderList() {
  const filtered =
    categoryFilter === "all" ? transactions : transactions.filter((t) => t.category === categoryFilter);

  els.list.innerHTML = filtered
    .map((t) => {
      const icon = CATEGORY_ICONS[t.category] || "📦";
      const sign = t.type === "income" ? "+" : "-";
      return `
        <li class="tx-item ${t.type}">
          <div class="tx-icon">${icon}</div>
          <div class="tx-info">
            <div class="tx-desc">${escapeHtml(t.desc)}</div>
            <div class="tx-meta">${t.category} · ${formatDate(t.date)}</div>
          </div>
          <div class="tx-amount">${sign}${currency.format(t.amount)}</div>
          <button class="tx-delete" data-id="${t.id}" title="Delete" aria-label="Delete">✕</button>
        </li>
      `;
    })
    .join("");

  els.list.querySelectorAll(".tx-delete").forEach((btn) => {
    btn.addEventListener("click", () => deleteTransaction(btn.dataset.id));
  });

  els.emptyState.classList.toggle("visible", filtered.length === 0);
}

function renderBreakdown() {
  const expenses = transactions.filter((t) => t.type === "expense");
  const totals = {};
  for (const t of expenses) {
    totals[t.category] = (totals[t.category] || 0) + t.amount;
  }
  const entries = Object.entries(totals).sort((a, b) => b[1] - a[1]);
  const max = entries.length ? entries[0][1] : 0;

  els.breakdown.innerHTML = entries
    .map(([category, amount]) => {
      const pct = max ? (amount / max) * 100 : 0;
      return `
        <div class="breakdown-row">
          <span class="breakdown-label">${category}</span>
          <div class="breakdown-bar-track">
            <div class="breakdown-bar-fill" style="width:${pct}%"></div>
          </div>
          <span class="breakdown-amount">${currency.format(amount)}</span>
        </div>
      `;
    })
    .join("");

  els.breakdownEmpty.classList.toggle("visible", entries.length === 0);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

initTheme();
els.date.value = todayISO();
render();
