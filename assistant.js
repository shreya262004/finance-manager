(function() {
    function getUserSlug() {
        const rawUser = window.financeFlowUser || window.currentUserName || 'guest';
        return rawUser.toString().toLowerCase().replace(/\s+/g, '_');
    }

    function getKeys() {
        const slug = getUserSlug();
        return {
            accounts: `ff_accounts_${slug}`,
            savings: `ff_savings_${slug}`,
            goals: `financeflow_goals_${slug}`,
            budget: `ff_budget_${slug}`,
            transactions: `ff_v3_trans_${slug}`,
            settings: `financeflow_settings_${slug}`
        };
    }

    function readLocalStorage(key) {
        try {
            return JSON.parse(localStorage.getItem(key)) || [];
        } catch (e) {
            return [];
        }
    }

    function getTotals() {
        const transactions = readLocalStorage(getKeys().transactions);
        const income = transactions.filter(t => t.type === 'income').reduce((sum, t) => sum + (parseFloat(t.amount) || 0), 0);
        const expense = transactions.filter(t => t.type === 'expense').reduce((sum, t) => sum + (parseFloat(t.amount) || 0), 0);
        return { income, expense, balance: income - expense, transactions };
    }

    function getStorageSummary() {
        const keys = getKeys();
        const accounts = readLocalStorage(keys.accounts);
        const savings = readLocalStorage(keys.savings);
        const goals = readLocalStorage(keys.goals);
        const budget = readLocalStorage(keys.budget);
        const settings = JSON.parse(localStorage.getItem(keys.settings) || '{}') || {};
        return { accounts, savings, goals, budget, settings };
    }

    function addAssistantMessage(role, text) {
        const container = document.getElementById('assistantChatMessages');
        if (!container) return;
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble ${role}`;
        bubble.innerHTML = text.replace(/\n/g, '<br>');
        container.appendChild(bubble);
        container.scrollTop = container.scrollHeight;
    }

    function getAssistantAnswer(query) {
        const lower = query.trim().toLowerCase();
        const totals = getTotals();
        const data = getStorageSummary();
        const hasAccounts = data.accounts.length > 0;
        const hasSavings = data.savings.length > 0;
        const hasGoals = data.goals.length > 0;
        const hasBudget = data.budget.length > 0;
        const hasTransactions = totals.transactions.length > 0;

        // Balance & Net Worth
        if (/balance|net worth|available|cash flow|left to spend|remaining|total balance|how much do i have/.test(lower)) {
            return `Your current net balance is ₹${totals.balance.toLocaleString()}. Total income: ₹${totals.income.toLocaleString()}, total expenses: ₹${totals.expense.toLocaleString()}.`;
        }

        // Account Management
        if (/account|bank|credit|loan|asset|debt|my accounts|bank account|credit card/.test(lower)) {
            if (!hasAccounts) return 'You do not have any saved accounts yet. Go to Accounts page to add a bank account, credit card, or loan.';
            const totalAssets = data.accounts.filter(a => a.type === 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            const totalDebt = data.accounts.filter(a => a.type !== 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            return `You have ${data.accounts.length} saved accounts. Total assets: ₹${totalAssets.toLocaleString()}, total debt: ₹${totalDebt.toLocaleString()}.`;
        }

        // Spending & Expenses
        if (/spend|expense|spent|budget category|budget limit|how much did i spend|spending|daily spend/.test(lower)) {
            if (!hasTransactions) return 'No transactions recorded yet. Add income or expense entries to track spending.';
            if (!hasBudget) return `You've spent ₹${totals.expense.toLocaleString()} so far. Create budget categories on the Budget page to monitor spending limits.`;
            const overBudget = data.budget.filter(cat => {
                const spent = totals.transactions
                    .filter(t => t.type === 'expense' && t.category && t.category.toLowerCase() === cat.name.toLowerCase())
                    .reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
                return spent > parseFloat(cat.limit);
            });
            if (overBudget.length) {
                return `⚠️ You are over budget in: ${overBudget.map(c => c.name).join(', ')}. Review on Budget page.`;
            }
            return `You have ${data.budget.length} budget categories. Total spent: ₹${totals.expense.toLocaleString()}. All within limits!`;
        }

        // Savings
        if (/save|savings|how much|saved|savings progress/.test(lower) && !/goal/.test(lower)) {
            if (!hasSavings) return 'No savings logged yet. Visit the Savings page to track your savings amounts and goals.';
            const totalSaved = data.savings.reduce((sum, item) => sum + (parseFloat(item.amount)||0), 0);
            const avgSaving = (totalSaved / data.savings.length).toFixed(0);
            return `You have ₹${totalSaved.toLocaleString()} saved across ${data.savings.length} entries. Average: ₹${avgSaving}. Keep it up! 💪`;
        }

        // Goals
        if (/goal|financial goal|target|objective|aim/.test(lower)) {
            if (!hasGoals) return 'No financial goals set yet. Go to Goals page to create targets like vacation fund, emergency fund, or car fund.';
            const completed = data.goals.filter(g => (parseFloat(g.current)||0) >= (parseFloat(g.target)||0)).length;
            const inProgress = data.goals.length - completed;
            return `You have ${data.goals.length} goals: ${completed} completed, ${inProgress} in progress. Great progress!`;
        }

        // Income
        if (/income|salary|earn|earned|how much income|revenue/.test(lower)) {
            if (!hasTransactions) return 'No income recorded. Add your salary or income sources on the Dashboard.';
            return `Your total income recorded is ₹${totals.income.toLocaleString()} across ${totals.transactions.filter(t => t.type === 'income').length} transactions.`;
        }

        // Settings & Profile
        if (/settings|profile|currency|notification|personal|account settings|my profile/.test(lower)) {
            const name = data.settings.fullName || 'User';
            const currency = data.settings.currency || 'INR';
            const notifStatus = data.settings.notifications === false ? 'off' : 'on';
            return `Your profile: ${name}. Currency: ${currency}. Notifications: ${notifStatus}. Edit on Settings page.`;
        }

        // Page Navigation
        if (/dashboard/.test(lower)) {
            return '📊 Dashboard: See balance, spending trends, recent transactions, and chart analysis of your weekly cash flow.';
        }
        if (/accounts/.test(lower)) {
            return '💳 Accounts: Manage bank accounts, credit cards, loans. Track total assets and debt in one place.';
        }
        if (/savings/.test(lower)) {
            return '💰 Savings: Log your savings progress and download savings reports to track your growth.';
        }
        if (/goals/.test(lower)) {
            return '🎯 Goals: Set financial targets and milestones. Link savings to specific goals and celebrate achievements.';
        }
        if (/budget/.test(lower)) {
            return '📅 Budget: Create spending categories and set monthly limits. Get alerts if you exceed budgets.';
        }
        if (/settings/.test(lower)) {
            return '⚙️ Settings: Update profile, change currency, manage preferences, and control notifications.';
        }

        // Help & General
        if (/help|what can you do|assistant|features|capabilities|guide/.test(lower)) {
            return '🤖 I can help with: balance, income, expenses, budgets, savings, goals, accounts, settings, and page navigation. Ask me anything about your finances!';
        }

        // Add Income/Expense
        if (/add|record|log|transaction|new entry/.test(lower)) {
            return 'To add transactions: Click "+ Add Income" or "+ Add Expense" on Dashboard. Fill in amount, description, and category.';
        }

        // Export & Reports
        if (/export|report|download|csv|data/.test(lower)) {
            return 'Click "📥 Export Full Report" on Dashboard to download all your financial data as CSV for analysis.';
        }

        // Logout & Security
        if (/logout|sign out|security|password|login|reset/.test(lower)) {
            return 'Click "🚪 Logout" to sign out safely. Your data is stored securely. Passwords should be changed regularly on the Settings page.';
        }

        // Budget Tips
        if (/advice|tip|how to|save money|best practice|reduce/.test(lower)) {
            return '💡 Tips: Set realistic budgets, track expenses regularly, build an emergency fund, and review goals monthly. Small changes add up! 📈';
        }

        // Statistics
        if (/stat|summary|overview|report|analysis/.test(lower)) {
            const savingsRate = totals.income > 0 ? ((1 - (totals.expense / totals.income)) * 100).toFixed(0) : 0;
            return `📊 Quick Stats: Income ₹${totals.income.toLocaleString()}, Expenses ₹${totals.expense.toLocaleString()}, Balance ₹${totals.balance.toLocaleString()}, Savings Rate ${savingsRate}%.`;
        }

        // Motivating Questions
        if (/motivate|encourage|keep going|inspire|motivation|you're doing great|stay positive|never give up|believe in yourself|success story|discouraged|inspiration|save more|doing great|feeling down|financial inspiration/.test(lower)) {
            const motivations = [
                "You're doing amazing! Keep up the great work with your finances. 💪",
                "Every small step counts. You're building a brighter financial future! 🌟",
                "Stay focused and consistent. Your goals are within reach! 🎯",
                "Believe in yourself – you're capable of financial success! 🚀",
                "Small savings today lead to big dreams tomorrow. Keep going! 💰",
                "You're stronger than your challenges. Keep pushing forward! 🔥",
                "Financial freedom is earned through persistence. You're on the right path! 📈",
                "Celebrate your progress, no matter how small. You're doing great! 🎉",
                "Dream big, save smart, live well. You've got this! ✨",
                "Your future self will thank you for today's financial decisions! 🙌",
                "Don't let temporary setbacks discourage you. Every expert was once a beginner! 💡",
                "Your financial journey is unique – keep learning and adapting! 📚",
                "Consistency beats perfection. You're making progress every day! ⏰",
                "Financial wisdom comes from experience. You're gaining valuable insights! 🧠",
                "Stay motivated by focusing on your 'why' – your goals and dreams! 🎯"
            ];
            return motivations[Math.floor(Math.random() * motivations.length)];
        }

        // How to Manage Questions
        if (/how to save money|how to budget|how to manage debt|how to invest|how to track expenses|how to set goals|how to build savings|how to reduce expenses|how to increase income|how to manage accounts|financial advice|money management|effectively|my money/.test(lower)) {
            if (/save money/.test(lower)) {
                return "💡 To save money: Track every expense, create a budget, cut unnecessary subscriptions, cook at home, use cash instead of cards, and automate savings transfers. Start small – even ₹100/day adds up!";
            }
            if (/budget/.test(lower)) {
                return "📅 Budgeting tips: Use 50/30/20 rule (50% needs, 30% wants, 20% savings). Track expenses weekly, set category limits, and review monthly. Apps like this one help automate it!";
            }
            if (/manage debt/.test(lower)) {
                return "💳 Debt management: Prioritize high-interest debt, pay more than minimum, avoid new debt, consolidate if possible, and build emergency fund. Focus on debt-free living!";
            }
            if (/invest/.test(lower)) {
                return "📈 Investment basics: Start with emergency fund, then consider mutual funds, stocks, or PPF. Diversify, invest regularly, and learn continuously. Consult professionals for personalized advice.";
            }
            if (/track expenses/.test(lower)) {
                return "📊 Track expenses by categorizing every transaction, using apps, reviewing bank statements weekly, and setting spending alerts. Knowledge is power in personal finance!";
            }
            if (/set goals/.test(lower)) {
                return "🎯 Set SMART goals: Specific, Measurable, Achievable, Relevant, Time-bound. Break big goals into small milestones. Link savings to specific goals for motivation.";
            }
            if (/build savings/.test(lower)) {
                return "💰 Build savings: Automate transfers, save first before spending, aim for 3-6 months emergency fund, and invest surplus. Compound interest works wonders!";
            }
            if (/reduce expenses/.test(lower)) {
                return "✂️ Reduce expenses: Audit subscriptions, shop smart, use public transport, energy-efficient habits, and negotiate bills. Small cuts create big savings.";
            }
            if (/increase income/.test(lower)) {
                return "💼 Increase income: Ask for raises, side hustles, sell unused items, invest in skills, or start a small business. Multiple income streams build wealth.";
            }
            if (/manage accounts/.test(lower)) {
                return "🏦 Account management: Monitor balances daily, reconcile statements, set up alerts, and review fees. Keep organized records and plan ahead.";
            }
            return "💡 General advice: Live below your means, invest wisely, build emergency fund, and educate yourself. Consistency beats perfection in personal finance!";
        }

        // Show Totals and Transactions
        if (/show all transactions|list all transactions|transaction history|all past transactions|all present transactions|show transactions/.test(lower)) {
            if (!hasTransactions) return 'No transactions recorded yet. Start by adding income or expenses on the Dashboard.';
            const transList = totals.transactions.map(t => `${t.date || 'N/A'}: ${t.type.toUpperCase()} ₹${parseFloat(t.amount).toLocaleString()} - ${t.description || 'No description'} (${t.category || 'Uncategorized'})`).join('\n');
            return `📋 All Transactions (${totals.transactions.length} total):\n${transList}`;
        }

        if (/list all expenses|show expenses|expense history|all expenses/.test(lower)) {
            const expenses = totals.transactions.filter(t => t.type === 'expense');
            if (!expenses.length) return 'No expenses recorded yet.';
            const expList = expenses.map(t => `${t.date || 'N/A'}: ₹${parseFloat(t.amount).toLocaleString()} - ${t.description || 'No description'} (${t.category || 'Uncategorized'})`).join('\n');
            return `📉 All Expenses (${expenses.length} total, ₹${totals.expense.toLocaleString()}):\n${expList}`;
        }

        if (/show income history|income transactions|all income/.test(lower)) {
            const incomes = totals.transactions.filter(t => t.type === 'income');
            if (!incomes.length) return 'No income recorded yet.';
            const incList = incomes.map(t => `${t.date || 'N/A'}: ₹${parseFloat(t.amount).toLocaleString()} - ${t.description || 'No description'} (${t.category || 'Uncategorized'})`).join('\n');
            return `📈 All Income (${incomes.length} total, ₹${totals.income.toLocaleString()}):\n${incList}`;
        }

        if (/show recent transactions|latest transactions|recent activity/.test(lower)) {
            if (!hasTransactions) return 'No transactions recorded yet.';
            const recent = totals.transactions.slice(-10); // last 10
            const recList = recent.map(t => `${t.date || 'N/A'}: ${t.type.toUpperCase()} ₹${parseFloat(t.amount).toLocaleString()} - ${t.description || 'No description'}`).join('\n');
            return `🕒 Recent Transactions (last 10):\n${recList}`;
        }

        if (/show transactions by category|category breakdown|spending by category/.test(lower)) {
            if (!hasTransactions) return 'No transactions recorded yet.';
            const categories = {};
            totals.transactions.forEach(t => {
                const cat = t.category || 'Uncategorized';
                if (!categories[cat]) categories[cat] = { income: 0, expense: 0, count: 0 };
                categories[cat][t.type] += parseFloat(t.amount) || 0;
                categories[cat].count++;
            });
            const catList = Object.entries(categories).map(([cat, data]) => `${cat}: ${data.count} transactions, Income ₹${data.income.toLocaleString()}, Expense ₹${data.expense.toLocaleString()}`).join('\n');
            return `📊 Transactions by Category:\n${catList}`;
        }

        if (/show budget vs actual|budget performance|budget analysis/.test(lower)) {
            if (!hasBudget) return 'No budget categories set. Create budgets on the Budget page.';
            if (!hasTransactions) return 'No transactions to compare with budget.';
            const budgetVsActual = data.budget.map(cat => {
                const spent = totals.transactions.filter(t => t.type === 'expense' && t.category && t.category.toLowerCase() === cat.name.toLowerCase()).reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
                const limit = parseFloat(cat.limit) || 0;
                const status = spent > limit ? 'Over' : 'Under';
                return `${cat.name}: Limit ₹${limit.toLocaleString()}, Spent ₹${spent.toLocaleString()} (${status})`;
            }).join('\n');
            return `📅 Budget vs Actual:\n${budgetVsActual}`;
        }

        if (/show savings progress|savings details|all savings/.test(lower)) {
            if (!hasSavings) return 'No savings logged. Add savings on the Savings page.';
            const savList = data.savings.map(s => `${s.date || 'N/A'}: ₹${parseFloat(s.amount).toLocaleString()} - ${s.description || 'No description'}`).join('\n');
            const totalSaved = data.savings.reduce((sum, s) => sum + (parseFloat(s.amount)||0), 0);
            return `💰 Savings Progress (Total ₹${totalSaved.toLocaleString()}):\n${savList}`;
        }

        if (/show goals progress|goals status|all goals/.test(lower)) {
            if (!hasGoals) return 'No goals set. Create goals on the Goals page.';
            const goalList = data.goals.map(g => {
                const current = parseFloat(g.current) || 0;
                const target = parseFloat(g.target) || 0;
                const progress = target > 0 ? ((current / target) * 100).toFixed(0) : 0;
                const status = current >= target ? 'Completed' : 'In Progress';
                return `${g.name}: ₹${current.toLocaleString()}/₹${target.toLocaleString()} (${progress}%, ${status})`;
            }).join('\n');
            return `🎯 Goals Progress:\n${goalList}`;
        }

        if (/show account balances|account details|all accounts/.test(lower)) {
            if (!hasAccounts) return 'No accounts added. Add accounts on the Accounts page.';
            const accList = data.accounts.map(a => `${a.name}: ₹${parseFloat(a.balance).toLocaleString()} (${a.type})`).join('\n');
            const totalAssets = data.accounts.filter(a => a.type === 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            const totalDebt = data.accounts.filter(a => a.type !== 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            return `💳 Account Balances (Assets: ₹${totalAssets.toLocaleString()}, Debt: ₹${totalDebt.toLocaleString()}):\n${accList}`;
        }

        if (/show total assets|total assets/.test(lower)) {
            if (!hasAccounts) return 'No accounts to calculate assets.';
            const assets = data.accounts.filter(a => a.type === 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            return `🏦 Total Assets: ₹${assets.toLocaleString()}`;
        }

        if (/show total debt|total debt/.test(lower)) {
            if (!hasAccounts) return 'No accounts to calculate debt.';
            const debt = data.accounts.filter(a => a.type !== 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            return `💳 Total Debt: ₹${debt.toLocaleString()}`;
        }

        if (/show net worth|net worth/.test(lower)) {
            const assets = data.accounts.filter(a => a.type === 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            const debt = data.accounts.filter(a => a.type !== 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
            const net = assets - debt;
            return `💎 Net Worth: ₹${net.toLocaleString()} (Assets: ₹${assets.toLocaleString()}, Debt: ₹${debt.toLocaleString()})`;
        }

        if (/show monthly summary|monthly report/.test(lower)) {
            if (!hasTransactions) return 'No transactions for monthly summary.';
            const now = new Date();
            const currentMonth = now.getMonth();
            const currentYear = now.getFullYear();
            const monthlyTrans = totals.transactions.filter(t => {
                const d = new Date(t.date);
                return d.getMonth() === currentMonth && d.getFullYear() === currentYear;
            });
            const monthlyIncome = monthlyTrans.filter(t => t.type === 'income').reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
            const monthlyExpense = monthlyTrans.filter(t => t.type === 'expense').reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
            return `📅 This Month: Income ₹${monthlyIncome.toLocaleString()}, Expenses ₹${monthlyExpense.toLocaleString()}, Net ₹${(monthlyIncome - monthlyExpense).toLocaleString()}`;
        }

        if (/show yearly summary|yearly report/.test(lower)) {
            if (!hasTransactions) return 'No transactions for yearly summary.';
            const now = new Date();
            const currentYear = now.getFullYear();
            const yearlyTrans = totals.transactions.filter(t => new Date(t.date).getFullYear() === currentYear);
            const yearlyIncome = yearlyTrans.filter(t => t.type === 'income').reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
            const yearlyExpense = yearlyTrans.filter(t => t.type === 'expense').reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
            return `📆 This Year: Income ₹${yearlyIncome.toLocaleString()}, Expenses ₹${yearlyExpense.toLocaleString()}, Net ₹${(yearlyIncome - yearlyExpense).toLocaleString()}`;
        }

        if (/show expense breakdown|expense categories/.test(lower)) {
            const expenses = totals.transactions.filter(t => t.type === 'expense');
            if (!expenses.length) return 'No expenses to break down.';
            const breakdown = {};
            expenses.forEach(t => {
                const cat = t.category || 'Uncategorized';
                breakdown[cat] = (breakdown[cat] || 0) + (parseFloat(t.amount) || 0);
            });
            const breakList = Object.entries(breakdown).map(([cat, amt]) => `${cat}: ₹${amt.toLocaleString()}`).join('\n');
            return `📊 Expense Breakdown:\n${breakList}`;
        }

        if (/show income sources|income breakdown/.test(lower)) {
            const incomes = totals.transactions.filter(t => t.type === 'income');
            if (!incomes.length) return 'No income to break down.';
            const breakdown = {};
            incomes.forEach(t => {
                const cat = t.category || 'Uncategorized';
                breakdown[cat] = (breakdown[cat] || 0) + (parseFloat(t.amount) || 0);
            });
            const breakList = Object.entries(breakdown).map(([cat, amt]) => `${cat}: ₹${amt.toLocaleString()}`).join('\n');
            return `💼 Income Sources:\n${breakList}`;
        }

        // Additional General Finance Questions
        if (/am i over budget|over budget|budget status/.test(lower)) {
            if (!hasBudget) return 'No budget categories set. Create budgets on the Budget page.';
            if (!hasTransactions) return 'No transactions to check against budget.';
            const overBudget = data.budget.filter(cat => {
                const spent = totals.transactions.filter(t => t.type === 'expense' && t.category && t.category.toLowerCase() === cat.name.toLowerCase()).reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
                return spent > parseFloat(cat.limit);
            });
            if (overBudget.length === 0) return 'Great! You are within all your budget limits. Keep it up! 👍';
            return `⚠️ You are over budget in: ${overBudget.map(c => c.name).join(', ')}. Review and adjust on Budget page.`;
        }

        if (/show budget performance|budget performance/.test(lower)) {
            if (!hasBudget) return 'No budget categories set. Create budgets on the Budget page.';
            if (!hasTransactions) return 'No transactions to compare with budget.';
            const performance = data.budget.map(cat => {
                const spent = totals.transactions.filter(t => t.type === 'expense' && t.category && t.category.toLowerCase() === cat.name.toLowerCase()).reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
                const limit = parseFloat(cat.limit) || 0;
                const status = spent > limit ? 'Over' : 'Under';
                const percent = limit > 0 ? ((spent / limit) * 100).toFixed(0) : 0;
                return `${cat.name}: ₹${spent.toLocaleString()}/₹${limit.toLocaleString()} (${percent}%, ${status})`;
            }).join('\n');
            return `📊 Budget Performance:\n${performance}`;
        }

        if (/show my goals|my goals/.test(lower)) {
            if (!hasGoals) return 'No goals set. Create goals on the Goals page.';
            const goalList = data.goals.map(g => {
                const current = parseFloat(g.current) || 0;
                const target = parseFloat(g.target) || 0;
                const progress = target > 0 ? ((current / target) * 100).toFixed(0) : 0;
                const status = current >= target ? 'Completed' : 'In Progress';
                return `${g.name}: ₹${current.toLocaleString()}/₹${target.toLocaleString()} (${progress}%, ${status})`;
            }).join('\n');
            return `🎯 Your Goals:\n${goalList}`;
        }

        if (/savings rate|what's my savings rate/.test(lower)) {
            const savingsRate = totals.income > 0 ? ((1 - (totals.expense / totals.income)) * 100).toFixed(0) : 0;
            return `Your savings rate is ${savingsRate}%. This means you're saving ₹${(totals.income - totals.expense).toLocaleString()} out of ₹${totals.income.toLocaleString()} income.`;
        }

        if (/how much have i spent|spent/.test(lower)) {
            return `You've spent ₹${totals.expense.toLocaleString()} so far. Total income: ₹${totals.income.toLocaleString()}, balance: ₹${totals.balance.toLocaleString()}.`;
        }

        // Comprehensive Summary - Show Everything
        if (/show me everything|full summary|complete overview|all my data|dashboard summary|everything/.test(lower)) {
            let summary = `📊 **COMPLETE FINANCIAL OVERVIEW**\n\n`;

            // Balance Summary
            summary += `💰 **Balance & Net Worth:**\n`;
            summary += `Current Balance: ₹${totals.balance.toLocaleString()}\n`;
            summary += `Total Income: ₹${totals.income.toLocaleString()}\n`;
            summary += `Total Expenses: ₹${totals.expense.toLocaleString()}\n`;
            const savingsRate = totals.income > 0 ? ((1 - (totals.expense / totals.income)) * 100).toFixed(0) : 0;
            summary += `Savings Rate: ${savingsRate}%\n\n`;

            // Accounts
            summary += `🏦 **Accounts:**\n`;
            if (hasAccounts) {
                const totalAssets = data.accounts.filter(a => a.type === 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
                const totalDebt = data.accounts.filter(a => a.type !== 'bank').reduce((sum,a) => sum + (parseFloat(a.balance)||0), 0);
                summary += `Total Assets: ₹${totalAssets.toLocaleString()}\n`;
                summary += `Total Debt: ₹${totalDebt.toLocaleString()}\n`;
                summary += `Net Worth: ₹${(totalAssets - totalDebt).toLocaleString()}\n`;
                summary += `Account Details:\n`;
                data.accounts.forEach(acc => {
                    summary += `- ${acc.name}: ₹${parseFloat(acc.balance).toLocaleString()} (${acc.type})\n`;
                });
            } else {
                summary += `No accounts added yet.\n`;
            }
            summary += `\n`;

            // Goals
            summary += `🎯 **Goals:**\n`;
            if (hasGoals) {
                data.goals.forEach(g => {
                    const current = parseFloat(g.current) || 0;
                    const target = parseFloat(g.target) || 0;
                    const progress = target > 0 ? ((current / target) * 100).toFixed(0) : 0;
                    const status = current >= target ? 'Completed' : 'In Progress';
                    summary += `- ${g.name}: ₹${current.toLocaleString()}/₹${target.toLocaleString()} (${progress}%, ${status})\n`;
                });
            } else {
                summary += `No goals set yet.\n`;
            }
            summary += `\n`;

            // Savings
            summary += `💰 **Savings:**\n`;
            if (hasSavings) {
                const totalSaved = data.savings.reduce((sum, item) => sum + (parseFloat(item.amount)||0), 0);
                summary += `Total Saved: ₹${totalSaved.toLocaleString()}\n`;
                summary += `Savings Entries:\n`;
                data.savings.forEach(s => {
                    summary += `- ${s.date || 'N/A'}: ₹${parseFloat(s.amount).toLocaleString()} - ${s.description || 'No description'}\n`;
                });
            } else {
                summary += `No savings logged yet.\n`;
            }
            summary += `\n`;

            // Budget
            summary += `📅 **Budget:**\n`;
            if (hasBudget) {
                summary += `Budget Categories:\n`;
                data.budget.forEach(cat => {
                    const spent = totals.transactions.filter(t => t.type === 'expense' && t.category && t.category.toLowerCase() === cat.name.toLowerCase()).reduce((sum, t) => sum + (parseFloat(t.amount)||0), 0);
                    const limit = parseFloat(cat.limit) || 0;
                    const status = spent > limit ? 'Over Budget' : 'Within Budget';
                    summary += `- ${cat.name}: ₹${spent.toLocaleString()}/₹${limit.toLocaleString()} (${status})\n`;
                });
            } else {
                summary += `No budget categories set.\n`;
            }
            summary += `\n`;

            // Recent Transactions (Dashboard Activities)
            summary += `📈 **Recent Transactions (Dashboard Activities):**\n`;
            if (hasTransactions) {
                const recent = totals.transactions.slice(-10); // Last 10 transactions
                recent.forEach(t => {
                    summary += `- ${t.date || 'N/A'}: ${t.type.toUpperCase()} ₹${parseFloat(t.amount).toLocaleString()} - ${t.description || 'No desc'} (${t.category || 'Uncategorized'})\n`;
                });
                summary += `\nTotal Transactions: ${totals.transactions.length}\n`;
            } else {
                summary += `No transactions recorded yet.\n`;
            }

            return summary;
        }

        return 'Ask about balance, income, expenses, budgets, savings, goals, accounts, or say "show me everything" for a complete overview! 😊';
    }

    function initAssistantChat() {
        const widget = document.getElementById('assistantWidget');
        if (!widget) return;
        const messages = document.getElementById('assistantChatMessages');
        messages.innerHTML = '';
        addAssistantMessage('assistant', 'Hi there! Ask me about your balance, accounts, budget, savings, goals, or say "show me everything" for a complete financial overview.');
    }

    function toggleAssistantChat() {
        const widget = document.getElementById('assistantWidget');
        if (!widget) return;
        const open = widget.classList.toggle('open');
        widget.setAttribute('aria-hidden', !open);
        if (open) {
            const input = document.getElementById('assistantInput');
            if (input) input.focus();
        }
    }

    function sendAssistantMessage() {
        const input = document.getElementById('assistantInput');
        if (!input) return;
        const text = input.value.trim();
        if (!text) return;
        addAssistantMessage('user', text);
        input.value = '';
        setTimeout(() => addAssistantMessage('assistant', getAssistantAnswer(text)), 250);
    }

    window.toggleAssistantChat = toggleAssistantChat;
    window.sendAssistantMessage = sendAssistantMessage;
    window.initAssistantChat = initAssistantChat;

    window.addEventListener('load', initAssistantChat);
})();


