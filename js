/* ============================= */
/* 🌙 THEME & INITIALIZATION */
/* ============================= */
window.addEventListener("load", () => {
    // 1. Theme Load
    const savedTheme = localStorage.getItem("theme");
    if (savedTheme === "dark") {
        document.body.classList.add("dark-mode");
    }
db
    // 2. Load User Data
    // We use a prefix to ensure data is unique to the current user sessions
    loadFinancialData();
    syncGlobalProfile();
});

/* ============================= */
/* 🌙 TOGGLE DARK MODE */
/* ============================= */
function toggleTheme() {
    document.body.classList.toggle("dark-mode");
    const isDark = document.body.classList.contains("dark-mode");
    localStorage.setItem("theme", isDark ? "dark" : "light");
    showToast(isDark ? "🌙 Dark mode enabled" : "☀️ Light mode enabled", "info");
}

/* ============================= */
/* 🔔 UPDATED TOAST SYSTEM */
/* ============================= */
function showToast(message, type = "success") {
    let toast = document.getElementById("toast");
    if (!toast) {
        toast = document.createElement("div");
        toast.id = "toast";
        toast.className = "toast"; // Uses the CSS animation from your snippet
        document.body.appendChild(toast);
    }

    toast.innerText = message;
    toast.style.display = "block";

    // Matching your CSS colors
    const colors = {
        success: "var(--secondary)",
        error: "var(--danger)",
        info: "var(--primary)"
    };
    toast.style.background = colors[type] || colors.success;

    setTimeout(() => {
        toast.style.display = "none";
    }, 3000);
}

/* ============================= */
/* 📊 DATA CORE & STORAGE */
/* ============================= */
let incomeList = [];
let expenseList = [];
let budget = 0;

// Keys based on FinanceFlow naming convention
const keys = {
    income: "financeflow_income",
    expense: "financeflow_expense",
    budget: "financeflow_budget",
    settings: "financeflow_settings"
};

function loadFinancialData() {
    incomeList = JSON.parse(localStorage.getItem(keys.income)) || [];
    expenseList = JSON.parse(localStorage.getItem(keys.expense)) || [];
    budget = parseFloat(localStorage.getItem(keys.budget)) || 0;
    updateAll();
}

function save() {
    localStorage.setItem(keys.income, JSON.stringify(incomeList));
    localStorage.setItem(keys.expense, JSON.stringify(expenseList));
    localStorage.setItem(keys.budget, budget);
}

/* ============================= */
/* 📈 UPDATED UI & LOGIC */
/* ============================= */
function updateAll(inc = incomeList, exp = expenseList) {
    const i = inc.reduce((a, b) => a + b.amount, 0);
    const e = exp.reduce((a, b) => a + b.amount, 0);

    // DOM check for pages that might not have all elements
    if (document.getElementById("incomeVal")) incomeVal.innerText = "₹ " + i.toLocaleString('en-IN');
    if (document.getElementById("expenseVal")) expenseVal.innerText = "₹ " + e.toLocaleString('en-IN');
    if (document.getElementById("budgetVal")) budgetVal.innerText = "₹ " + budget.toLocaleString('en-IN');

    // Progress Bar (Glassmorphism style)
    const progressBar = document.querySelector(".progress-bar");
    if (progressBar) {
        let p = budget > 0 ? (e / budget) * 100 : 0;
        progressBar.style.width = Math.min(p, 100) + "%";
        // Change color if over budget
        progressBar.style.background = p > 100 ? "var(--danger)" : "linear-gradient(90deg, var(--primary), var(--secondary))";
    }

    // Chart Update
    if (window.chart) {
        window.chart.data.datasets[0].data = [i, e];
        window.chart.update();
    }

    // AI Tip Logic
    const aiTip = document.getElementById("aiTip");
    if (aiTip) {
        aiTip.innerText = e > i ? "⚠️ You are spending more than you earn!" :
                          (e > i * 0.7 ? "⚡ You've used 70%+ of your income." : "✅ Financial health is stable.");
    }

    updateHistoryTable(inc, exp);
}

function updateHistoryTable(inc, exp) {
    const historyTable = document.getElementById("historyTable");
    if (!historyTable) return;

    let html = "";
    // Combined list sorted by date (newest first)
    const combined = [
        ...inc.map(item => ({ ...item, type: 'Income', class: 'income' })),
        ...exp.map(item => ({ ...item, type: 'Expense', class: 'expense' }))
    ].sort((a, b) => new Date(b.date) - new Date(a.date));

    combined.forEach(x => {
        html += `
            <tr class="glass-row">
                <td class="${x.class}">${x.type}</td>
                <td class="font-bold">₹ ${x.amount.toLocaleString('en-IN')}</td>
                <td>${new Date(x.date).toLocaleDateString()}</td>
                <td><button class="small-btn delete-danger" onclick="deleteEntry('${x.id}')">Delete</button></td>
            </tr>`;
    });
    historyTable.innerHTML = html;
}

/* ============================= */
/* 🔄 SYNCING WITH FILE STRUCTURE */
/* ============================= */
function syncGlobalProfile() {
    // Matches the profile logic in settings.html and goals.html
    const user = localStorage.getItem("currentUser") || "User";
    const userKey = `financeflow_settings_${user.toLowerCase().replace(/\s/g, '_')}`;
    const savedData = JSON.parse(localStorage.getItem(userKey));

    if (savedData && savedData.fullName) {
        const welcomeMsg = document.getElementById('welcomeMsg');
        if (welcomeMsg) welcomeMsg.innerText = "Hello, " + savedData.fullName + "!";
        
        const avatarUrl = `https://ui-avatars.com/api/?name=${encodeURIComponent(savedData.fullName)}&background=random`;
        document.querySelectorAll('.profile-img, .user-avatar').forEach(img => img.src = avatarUrl);
    }
}

/* ============================= */
/* 🗑️ DATA MANAGEMENT */
/* ============================= */
function clearIncome() {
    if (confirm("Permanently delete all income records?")) {
        incomeList = [];
        save();
        updateAll();
        showToast("Income history cleared", "info");
    }
}

function clearExpense() {
    if (confirm("Permanently delete all expense records?")) {
        expenseList = [];
        save();
        updateAll();
        showToast("Expense history cleared", "info");
    }
}

function goBack() {
    window.history.back();
}