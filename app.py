from flask import Flask, render_template, request, redirect, url_for, Response, flash, jsonify, g, has_app_context
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import os
import shutil
import sqlite3
import re
from html import escape

# -------------------- APP CONFIG --------------------
app = Flask(__name__)
app.secret_key = "finance_flow_secure_key"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

PROJECT_DB = os.path.join(app.root_path, "database.db")
DB = PROJECT_DB

# -------------------- DATABASE UTILS --------------------
def _connect_db():
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn

def _sqlite_integrity_ok(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False
    try:
        conn = sqlite3.connect(path)
        try:
            result = conn.execute("PRAGMA integrity_check").fetchone()
            return bool(result and result[0] == "ok")
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return False

def _timestamp():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

def prepare_database_file():
    if os.path.exists(DB) and not _sqlite_integrity_ok(DB):
        corrupt_backup = os.path.join(app.root_path, f"database_corrupt_{_timestamp()}.db")
        os.replace(DB, corrupt_backup)
        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = DB + suffix
            if os.path.exists(sidecar):
                os.remove(sidecar)

def get_db():
    if has_app_context():
        if "db" not in g:
            g.db = _connect_db()
        return g.db
    return _connect_db()

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def get_user_id():
    return int(current_user.id)

def get_db_connection():
    return get_db()


# -------------------- USER MODEL --------------------
class User(UserMixin):
    def __init__(self, id, username):
        self.id = str(id)
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return User(user["id"], user["username"]) if user else None

# -------------------- TABLES INITIALIZATION --------------------
def create_tables():
    db = get_db()
    def ensure_column(table, column, definition):
        columns = [row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()]
        if column not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    # Users table
    db.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )""")
    # Income table
    db.execute("""CREATE TABLE IF NOT EXISTS income(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        source TEXT,
        date TEXT,
        created_at TEXT
    )""")
    # Expenses table
    db.execute("""CREATE TABLE IF NOT EXISTS expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        category TEXT,
        date TEXT,
        created_at TEXT
    )""")
    # Budget table
    db.execute("""CREATE TABLE IF NOT EXISTS budget(
        user_id INTEGER PRIMARY KEY,
        monthly_budget REAL
    )""")
    # Savings table
    db.execute("""CREATE TABLE IF NOT EXISTS savings_goals(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        userid INTEGER,
        amount REAL,
        description TEXT,
        date TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS budget_categories(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT,
        limit_amount REAL,
        color TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS accounts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT,
        type TEXT,
        balance REAL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS goals(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        title TEXT,
        target REAL,
        current REAL,
        date TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS settings(
        user_id INTEGER PRIMARY KEY,
        full_name TEXT,
        email TEXT,
        dark_mode INTEGER DEFAULT 1,
        profile_pic TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS recurring_transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        type TEXT,
        name TEXT,
        amount REAL,
        category TEXT,
        day_of_month INTEGER,
        active INTEGER DEFAULT 1,
        last_run_date TEXT,
        created_at TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS investments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        asset_type TEXT,
        symbol TEXT,
        name TEXT,
        quantity REAL,
        buy_price REAL,
        current_price REAL,
        created_at TEXT,
        updated_at TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS account_transfers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        from_account_id INTEGER,
        to_account_id INTEGER,
        amount REAL,
        note TEXT,
        date TEXT,
        created_at TEXT
    )""")
    ensure_column("budget_categories", "limit_amount", "REAL")
    ensure_column("budget_categories", "monthly_limit", "REAL")
    ensure_column("accounts", "type", "TEXT")
    ensure_column("accounts", "account_type", "TEXT")
    ensure_column("goals", "target", "REAL")
    ensure_column("goals", "current", "REAL")
    ensure_column("goals", "date", "TEXT")
    ensure_column("goals", "target_amount", "REAL")
    ensure_column("goals", "current_amount", "REAL")
    ensure_column("goals", "target_date", "TEXT")
    ensure_column("expenses", "description", "TEXT")
    ensure_column("income", "created_at", "TEXT")
    ensure_column("expenses", "created_at", "TEXT")
    ensure_column("recurring_transactions", "category", "TEXT")
    ensure_column("recurring_transactions", "active", "INTEGER DEFAULT 1")
    ensure_column("recurring_transactions", "last_run_date", "TEXT")
    ensure_column("recurring_transactions", "created_at", "TEXT")
    ensure_column("investments", "updated_at", "TEXT")
    ensure_column("account_transfers", "note", "TEXT")
    db.execute("UPDATE budget_categories SET limit_amount=monthly_limit WHERE limit_amount IS NULL AND monthly_limit IS NOT NULL")
    db.execute("UPDATE accounts SET type=account_type WHERE type IS NULL AND account_type IS NOT NULL")
    db.execute("UPDATE goals SET target=target_amount WHERE target IS NULL AND target_amount IS NOT NULL")
    db.execute("UPDATE goals SET current=current_amount WHERE current IS NULL AND current_amount IS NOT NULL")
    db.execute("UPDATE goals SET date=target_date WHERE date IS NULL AND target_date IS NOT NULL")
    db.commit()

def infer_transaction_category(description):
    text = (description or "").lower()
    rules = [
        ("Food", [
            "swiggy", "zomato", "dominos", "domino's", "pizza hut", "mcdonald", "mcd", "kfc",
            "burger king", "subway", "starbucks", "ccd", "cafe coffee day", "barista", "restaurant",
            "cafe", "coffee", "pizza", "burger", "biryani", "dosa", "idli", "meal", "lunch",
            "dinner", "breakfast", "food", "bakery", "sweet", "ice cream", "eatclub", "faasos",
            "behrouz", "freshmenu", "oven story", "box8"
        ]),
        ("Groceries", [
            "grocery", "groceries", "blinkit", "zepto", "bigbasket", "bbnow", "dmart", "d-mart",
            "reliance fresh", "jiomart", "more supermarket", "spencer", "nature basket", "milk",
            "vegetable", "fruit", "ration", "kirana", "supermarket", "mart"
        ]),
        ("Transport", [
            "uber", "ola", "rapido", "namma yatri", "metro", "irctc", "railway", "train", "bus",
            "redbus", "abhibus", "taxi", "cab", "auto", "rickshaw", "parking", "toll", "fastag",
            "airport taxi", "commute"
        ]),
        ("Fuel", ["fuel", "petrol", "diesel", "cng", "hpcl", "iocl", "indian oil", "bharat petroleum", "bpcl", "shell"]),
        ("Bills", [
            "electricity", "water bill", "gas bill", "cylinder", "wifi", "internet", "broadband",
            "airtel", "jio fiber", "act fibernet", "mobile", "recharge", "postpaid", "prepaid",
            "utility", "bill", "bescom", "torrent power", "adani electricity"
        ]),
        ("Rent", ["rent", "landlord", "lease", "flat rent", "house rent", "apartment rent", "pg rent"]),
        ("Subscriptions", [
            "netflix", "spotify", "prime", "amazon prime", "hotstar", "disney", "subscription",
            "youtube premium", "icloud", "google one", "microsoft 365", "notion", "canva",
            "adobe", "chatgpt", "openai", "github", "coursera plus"
        ]),
        ("Shopping", [
            "amazon", "flipkart", "myntra", "ajio", "nykaa", "meesho", "tata cliq", "croma",
            "reliance digital", "shopping", "clothes", "apparel", "shoes", "footwear", "electronics",
            "accessories", "mall", "lifestyle", "max fashion", "zara", "h&m"
        ]),
        ("Health", [
            "doctor", "hospital", "clinic", "pharmacy", "medicine", "medical", "apollo", "1mg",
            "pharmeasy", "netmeds", "diagnostic", "lab test", "pathology", "dentist", "health",
            "consultation", "insurance health"
        ]),
        ("Education", [
            "course", "tuition", "school", "college", "university", "book", "exam", "udemy",
            "coursera", "skillshare", "byjus", "unacademy", "class", "coaching", "library",
            "stationery", "notebook"
        ]),
        ("Entertainment", [
            "movie", "cinema", "pvr", "inox", "bookmyshow", "game", "gaming", "playstation",
            "xbox", "steam", "concert", "event", "bowling", "club", "party"
        ]),
        ("Travel", [
            "flight", "hotel", "airbnb", "makemytrip", "goibibo", "cleartrip", "yatra", "booking.com",
            "agoda", "trip", "vacation", "resort", "hostel", "luggage", "visa", "tour"
        ]),
        ("Insurance", ["insurance", "premium", "policy", "lic", "term plan", "vehicle insurance", "car insurance", "bike insurance"]),
        ("Loan EMI", ["emi", "loan", "mortgage", "personal loan", "home loan", "car loan", "credit card payment", "repayment"]),
        ("Taxes", ["tax", "gst", "income tax", "tds", "itr", "property tax", "challan"]),
        ("Personal Care", ["salon", "spa", "haircut", "beauty", "makeup", "gym", "fitness", "cult fit", "wellness"]),
        ("Fees & Charges", ["fee", "charges", "atm charge", "bank charge", "late fee", "penalty", "processing fee"]),
    ]
    for category, keywords in rules:
        if any(keyword in text for keyword in keywords):
            return category
    return "General"

def should_autocategorize(category):
    return not category or category.strip().lower() in ("general", "none", "uncategorized")

def process_due_recurring_transactions(db, uid):
    today = datetime.date.today()
    month_key = today.strftime("%Y-%m")
    rows = db.execute(
        "SELECT * FROM recurring_transactions WHERE user_id=? AND COALESCE(active, 1)=1",
        (uid,)
    ).fetchall()
    posted = 0
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for row in rows:
        due_day = max(1, min(int(row["day_of_month"] or 1), 28))
        last_run = row["last_run_date"] or ""
        if today.day < due_day or last_run.startswith(month_key):
            continue
        amount = float(row["amount"] or 0)
        name = row["name"] or "Recurring Transaction"
        trans_type = (row["type"] or "").lower()
        category = row["category"] or ""
        if amount <= 0 or trans_type not in ("income", "expense"):
            continue
        if trans_type == "income":
            db.execute(
                "INSERT INTO income(user_id, amount, source, date, created_at) VALUES(?,?,?,?,?)",
                (uid, amount, name, str(today), now)
            )
        else:
            final_category = infer_transaction_category(name) if should_autocategorize(category) else category
            db.execute(
                "INSERT INTO expenses(user_id, amount, category, description, date, created_at) VALUES(?,?,?,?,?,?)",
                (uid, amount, final_category, name, str(today), now)
            )
        db.execute(
            "UPDATE recurring_transactions SET last_run_date=? WHERE id=? AND user_id=?",
            (str(today), row["id"], uid)
        )
        posted += 1
    if posted:
        db.commit()
    return posted

def get_dashboard_transactions(db, uid):
    return db.execute("""
        SELECT * FROM (
            SELECT id, 'income' AS type, COALESCE(source, 'Income') AS name,
                   COALESCE(source, 'Income') AS description, '' AS category, amount, date, id AS raw_id,
                   COALESCE(created_at, date || ' 00:00:00') AS sort_key
            FROM income
            WHERE user_id=?
            UNION ALL
            SELECT id, 'expense' AS type, COALESCE(description, category, 'Expense') AS name,
                   COALESCE(description, category, 'Expense') AS description,
                   COALESCE(category, 'General') AS category, amount, date, id AS raw_id,
                   COALESCE(created_at, date || ' 00:00:00') AS sort_key
            FROM expenses
            WHERE user_id=?
        )
        ORDER BY sort_key DESC, raw_id DESC
    """, (uid, uid)).fetchall()

def row_list(rows):
    return [dict(row) for row in rows]

def get_goals_with_effective_progress(db, uid):
    rows = db.execute("""
        SELECT g.id, g.title, g.target, g.current, g.date,
               COALESCE((
                   SELECT SUM(s.amount)
                   FROM savings_goals s
                   WHERE s.userid = g.user_id
                     AND LOWER(COALESCE(s.description, '')) = LOWER(COALESCE(g.title, ''))
               ), 0) AS linked_savings
        FROM goals g
        WHERE g.user_id=?
        ORDER BY g.id
    """, (uid,)).fetchall()
    goals = []
    for row in rows:
        goal = dict(row)
        stored_current = float(goal.get("current") or 0)
        linked_savings = float(goal.pop("linked_savings", 0) or 0)
        goal["current"] = max(stored_current, linked_savings)
        goals.append(goal)
    return goals

def month_bounds(month_value=None):
    today = datetime.date.today()
    if month_value:
        try:
            start = datetime.datetime.strptime(month_value, "%Y-%m").date()
        except ValueError:
            start = today.replace(day=1)
    else:
        start = today.replace(day=1)
    if start.month == 12:
        end = datetime.date(start.year + 1, 1, 1)
    else:
        end = datetime.date(start.year, start.month + 1, 1)
    return start, end

def portfolio_summary(rows):
    invested = 0
    current = 0
    items = []
    for row in rows:
        row_dict = dict(row)
        quantity = float(row["quantity"] or 0)
        buy_price = float(row_dict.get("buyPrice", row_dict.get("buy_price", 0)) or 0)
        current_price = float(row_dict.get("currentPrice", row_dict.get("current_price", 0)) or 0)
        cost = quantity * buy_price
        value = quantity * current_price
        gain = value - cost
        gain_percent = (gain / cost * 100) if cost else 0
        invested += cost
        current += value
        item = row_dict
        item.update({
            "cost": cost,
            "value": value,
            "gain": gain,
            "gainPercent": gain_percent
        })
        items.append(item)
    gain_total = current - invested
    return {
        "items": items,
        "totals": {
            "invested": invested,
            "current": current,
            "gain": gain_total,
            "gainPercent": (gain_total / invested * 100) if invested else 0
        }
    }

def calculate_profile_analytics(db, uid):
    income_total = db.execute("SELECT SUM(amount) FROM income WHERE user_id=?", (uid,)).fetchone()[0] or 0
    expense_total = db.execute("SELECT SUM(amount) FROM expenses WHERE user_id=?", (uid,)).fetchone()[0] or 0
    transaction_net = income_total - expense_total
    accounts = db.execute("SELECT type, balance FROM accounts WHERE user_id=?", (uid,)).fetchall()
    goals = db.execute("SELECT target, current FROM goals WHERE user_id=?", (uid,)).fetchall()
    budget_rows = db.execute("SELECT name, limit_amount FROM budget_categories WHERE user_id=?", (uid,)).fetchall()
    assets = sum(float(row["balance"] or 0) for row in accounts if row["type"] == "bank")
    debts = sum(abs(float(row["balance"] or 0)) for row in accounts if row["type"] != "bank")
    savings_rate = (transaction_net / income_total * 100) if income_total else 0
    net_worth = assets - debts + transaction_net
    goal_progress_values = [
        min((float(goal["current"] or 0) / float(goal["target"] or 1)) * 100, 100)
        for goal in goals if float(goal["target"] or 0) > 0
    ]
    goal_progress = sum(goal_progress_values) / len(goal_progress_values) if goal_progress_values else 0
    budget_total = sum(float(row["limit_amount"] or 0) for row in budget_rows)
    budget_score = 100
    if budget_total:
        budget_score = max(0, min(100, 100 - max(0, expense_total - budget_total) / budget_total * 100))
    debt_score = 100 if assets <= 0 else max(0, min(100, 100 - (debts / assets * 100)))
    score = round(max(0, min(100, (max(0, savings_rate) * 0.35) + (goal_progress * 0.25) + (budget_score * 0.25) + (debt_score * 0.15))))
    return {
        "score": score,
        "summary": {
            "income": income_total,
            "expense": expense_total,
            "netSavings": transaction_net,
            "savingsRate": savings_rate,
            "assets": assets,
            "debts": debts,
            "netWorth": net_worth,
            "goalsTracked": len(goals),
            "budgetsTracked": len(budget_rows)
        }
    }

def is_strong_password(password):
    return (
        len(password or "") >= 8
        and re.search(r"[a-z]", password or "")
        and re.search(r"[A-Z]", password or "")
        and re.search(r"\d", password or "")
        and re.search(r"[^A-Za-z0-9]", password or "")
    )

def is_valid_email(email):
    return bool(re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email or ""))

# -------------------- AUTHENTICATION --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"]
        raw_password = request.form["password"]
        if not is_strong_password(raw_password):
            flash("Password must be 8+ characters with uppercase, lowercase, number, and symbol.")
            return redirect(url_for("register"))
        password = generate_password_hash(raw_password)
        db = get_db()
        try:
            db.execute("INSERT INTO users(username, password) VALUES(?,?)", (email, password))
            db.commit()
            flash("Registration Successful ✅")
            return redirect(url_for("login"))
        except:
            flash("Email already exists ❌")
    return render_template("register.html")

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = get_db()
        email = request.form["email"]
        user = db.execute("SELECT * FROM users WHERE username=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], request.form["password"]):
            login_user(User(user["id"], user["username"]))
            return redirect(url_for("dashboard"))
        flash("Invalid Email or Password ❌")
    return render_template("login.html")

@app.route("/auth/google", methods=["POST"])
def google_auth_demo():
    db = get_db()
    email = "google.user@financeflow.local"
    user = db.execute("SELECT * FROM users WHERE username=?", (email,)).fetchone()
    if not user:
        db.execute(
            "INSERT INTO users(username, password) VALUES(?,?)",
            (email, generate_password_hash("GoogleDemo@1234"))
        )
        db.commit()
        user = db.execute("SELECT * FROM users WHERE username=?", (email,)).fetchone()
    login_user(User(user["id"], user["username"]))
    flash("Signed in with Google demo account.")
    return redirect(url_for("dashboard"))

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
        
    if request.method == 'POST':
        email = request.form.get('email')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if new_password != confirm_password:
            flash("Passwords do not match. Please re-enter both fields.")
            return redirect(url_for('forgot'))
        if not is_strong_password(new_password):
            flash("Password must be 8+ characters with uppercase, lowercase, number, and symbol.")
            return redirect(url_for('forgot'))
        
        # 1. Hash the new password!
        hashed_pw = generate_password_hash(new_password)

        # 2. Update the database
        conn = get_db_connection() # Using your SQLite connection logic
        cursor = conn.cursor()
        
        # Existing app schema stores login identity in username.
        # Here, we accept email input and match it against username.
        cursor.execute("UPDATE users SET password = ? WHERE username = ?", (hashed_pw, email))

        if cursor.rowcount == 0:
            conn.close()
            flash("No account found with that email.")
            return redirect(url_for('forgot'))

        conn.commit()
        conn.close()
        
        flash("Password updated successfully! Please log in.")
        return redirect(url_for('login'))
    return render_template('forgot.html')

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# -------------------- MAIN NAVIGATION (FILES ATTACHED) --------------------

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    uid = get_user_id()
    
    # Calculate summary data
    income_total = db.execute("SELECT SUM(amount) FROM income WHERE user_id=?", (uid,)).fetchone()[0] or 0
    expense_total = db.execute("SELECT SUM(amount) FROM expenses WHERE user_id=?", (uid,)).fetchone()[0] or 0
    savings_records = db.execute(
        "SELECT id, amount, description, date FROM savings_goals WHERE userid=? ORDER BY id DESC",
        (uid,)
    ).fetchall()
    
    return render_template("dashboard.html", 
                           username=current_user.username, 
                           income=income_total, 
                           expense=expense_total, 
                           savings=(income_total - expense_total),
                           savings_records=[dict(row) for row in savings_records])

@app.route("/accounts")
@login_required
def accounts():
    return render_template("accounts.html", username=current_user.username)

import csv
from io import StringIO

# -------------------- UPDATED SAVINGS ROUTES --------------------

def sync_savings_account(uid):
    db = get_db()
    total_savings = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM savings_goals WHERE userid=?", (uid,)
    ).fetchone()[0] or 0
    existing = db.execute(
        "SELECT id, name FROM accounts WHERE user_id=? AND type='savings' ORDER BY id LIMIT 1", (uid,)
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE accounts SET balance=?, account_type='savings' WHERE id=? AND user_id=?",
            (total_savings, existing["id"], uid)
        )
    elif total_savings > 0:
        db.execute(
            "INSERT INTO accounts(user_id, name, type, account_type, balance) VALUES(?,?,?,?,?)",
            (uid, "Savings Account", "savings", "savings", total_savings)
        )

@app.route("/savings")
@login_required
def savings():
    db = get_db()
    uid = get_user_id()
    
    # 1. Fetch all savings records for this user
    # Note: Using 'userid' to match your create_tables() definition
    data = db.execute("SELECT * FROM savings_goals WHERE userid=?", (uid,)).fetchall()
    
    # 2. Calculate total savings for the summary card
    total_savings = db.execute("SELECT SUM(amount) FROM savings_goals WHERE userid=?", (uid,)).fetchone()[0] or 0
    
    return render_template("savings.html", 
                           username=current_user.username, 
                           savings=data, 
                           total_savings=total_savings)

@app.route('/add_savings', methods=['POST'])
@login_required
def add_savings():
    amount = request.form.get('amount')
    description = request.form.get('description')
    today_date = datetime.date.today().strftime("%d %b %Y")
    uid = get_user_id()

    if not amount or not description:
        flash("Please fill out all fields! ❌")
        return redirect(url_for('savings'))

    # 3. Insert into SQLite database
    db = get_db()
    db.execute("INSERT INTO savings_goals(userid, amount, description, date) VALUES(?,?,?,?)",
               (uid, amount, description, today_date))
    sync_savings_account(uid)
    db.commit()

    flash("Saving record added successfully! ✅")
    return redirect(url_for('savings'))

@app.route("/export_savings")
@login_required
def export_savings():
    db = get_db()
    uid = get_user_id()
    
    # 4. Fetch data for the CSV
    data = db.execute("SELECT description, date, amount FROM savings_goals WHERE userid=?", (uid,)).fetchall()
    
    def generate():
        si = StringIO()
        cw = csv.writer(si)
        cw.writerow(['Description', 'Date', 'Amount']) # CSV Header
        for row in data:
            cw.writerow([row['description'], row['date'], row['amount']])
        yield si.getvalue()

    response = Response(generate(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=savings_report.csv"
    return response

@app.route("/delete_savings/<int:id>")
@login_required
def delete_savings(id):
    db = get_db()
    uid = get_user_id()
    
    # Securely delete only if the record belongs to the logged-in user
    db.execute("DELETE FROM savings_goals WHERE id=? AND userid=?", (id, uid))
    sync_savings_account(uid)
    db.commit()
    
    flash("Record deleted successfully! 🗑️")
    return redirect(url_for("savings"))



@app.route("/edit_savings/<int:id>", methods=["GET", "POST"])
@login_required
def edit_savings(id):
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        amount = request.form.get("amount")
        description = request.form.get("description")
        if not amount or not description:
            flash("Please fill out all fields!")
            return redirect(url_for("edit_savings", id=id))
        db.execute(
            "UPDATE savings_goals SET amount=?, description=? WHERE id=? AND userid=?",
            (amount, description, id, uid)
        )
        sync_savings_account(uid)
        db.commit()
        flash("Saving record updated successfully!")
        return redirect(url_for("savings"))

    record = db.execute("SELECT * FROM savings_goals WHERE id=? AND userid=?", (id, uid)).fetchone()
    if not record:
        flash("Saving record not found.")
        return redirect(url_for("savings"))
    data = db.execute("SELECT * FROM savings_goals WHERE userid=?", (uid,)).fetchall()
    total_savings = db.execute("SELECT SUM(amount) FROM savings_goals WHERE userid=?", (uid,)).fetchone()[0] or 0
    return render_template(
        "savings.html",
        username=current_user.username,
        savings=data,
        total_savings=total_savings,
        edit_record=record
    )

@app.route("/budget")
@login_required
def budget():
    now = datetime.datetime.now()
    date_title = now.strftime("%B %Y")
    return render_template("budget.html", username=current_user.username, date_title=date_title)

@app.route("/goals")
@login_required
def goals():
    return render_template("goals.html", username=current_user.username)

@app.route("/settings")
@login_required
def settings():
    return render_template("settings.html", username=current_user.username)

@app.route("/assistant")
@login_required
def assistant():
    return render_template("assistant.html", username=current_user.username)

# -------------------- DATA ACTIONS --------------------

@app.route("/add_income", methods=["POST"])
@login_required
def add_income():
    db = get_db()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute("INSERT INTO income(user_id, amount, source, date, created_at) VALUES(?,?,?,?,?)",
               (get_user_id(), request.form["amount"], request.form["source"], str(datetime.date.today()), now))
    db.commit()
    return redirect(url_for("dashboard"))

@app.route("/add_expense", methods=["POST"])
@login_required
def add_expense():
    db = get_db()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    category = request.form.get("category") or ""
    description = request.form.get("description") or category or "Expense"
    if should_autocategorize(category):
        category = infer_transaction_category(description)
    db.execute("INSERT INTO expenses(user_id, amount, category, date, created_at) VALUES(?,?,?,?,?)",
               (get_user_id(), request.form["amount"], category, str(datetime.date.today()), now))
    db.commit()
    return redirect(url_for("dashboard"))

@app.route("/set_budget", methods=["POST"])
@login_required
def set_budget():
    db = get_db()
    db.execute("INSERT OR REPLACE INTO budget(user_id, monthly_budget) VALUES(?,?)",
               (get_user_id(), request.form["budget"]))
    db.commit()
    return redirect(url_for("budget"))

# -------------------- JSON DATA API --------------------
@app.route("/api/dashboard_data")
@login_required
def api_dashboard_data():
    db = get_db()
    uid = get_user_id()
    process_due_recurring_transactions(db, uid)
    transactions = []
    for row in get_dashboard_transactions(db, uid):
        transactions.append({
            "id": f"{row['type']}_{row['raw_id']}",
            "type": row["type"],
            "amount": row["amount"] or 0,
            "name": row["name"],
            "description": row["description"],
            "category": row["category"],
            "date": row["date"],
            "timestamp": row["sort_key"]
        })
    return jsonify({
        "transactions": transactions,
        "totals": {
            "income": db.execute("SELECT SUM(amount) FROM income WHERE user_id=?", (uid,)).fetchone()[0] or 0,
            "expense": db.execute("SELECT SUM(amount) FROM expenses WHERE user_id=?", (uid,)).fetchone()[0] or 0
        },
        "budget": row_list(db.execute(
            "SELECT id, name, limit_amount AS 'limit', color FROM budget_categories WHERE user_id=? ORDER BY id",
            (uid,)
        ).fetchall()),
        "accounts": row_list(db.execute(
            "SELECT id, name, type, balance FROM accounts WHERE user_id=? ORDER BY id",
            (uid,)
        ).fetchall()),
        "savings": row_list(db.execute(
            "SELECT id, description, date, amount FROM savings_goals WHERE userid=? ORDER BY id",
            (uid,)
        ).fetchall()),
        "goals": get_goals_with_effective_progress(db, uid),
        "recurring": row_list(db.execute(
            """SELECT id, type, name, amount, category, day_of_month AS dayOfMonth,
                      active, last_run_date AS lastRunDate
               FROM recurring_transactions WHERE user_id=? ORDER BY id DESC""",
            (uid,)
        ).fetchall()),
        "investments": portfolio_summary(db.execute(
            """SELECT id, asset_type AS assetType, symbol, name, quantity, buy_price AS buyPrice,
                      current_price AS currentPrice, created_at AS createdAt, updated_at AS updatedAt
               FROM investments WHERE user_id=? ORDER BY id DESC""",
            (uid,)
        ).fetchall()),
        "settings": dict(db.execute(
            "SELECT full_name AS fullName, email, dark_mode AS darkMode, profile_pic AS profilePic FROM settings WHERE user_id=?",
            (uid,)
        ).fetchone() or {})
    })

@app.route("/api/transactions", methods=["POST"])
@login_required
def api_add_transaction():
    data = request.get_json(silent=True) or request.form
    amount = float(data.get("amount") or 0)
    name = (data.get("name") or data.get("description") or "").strip()
    category = (data.get("category") or "").strip()
    trans_type = (data.get("type") or "").strip().lower()
    if amount <= 0 or not name or trans_type not in ("income", "expense"):
        return jsonify({"error": "Amount, description and type are required."}), 400

    db = get_db()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if trans_type == "income":
        db.execute("INSERT INTO income(user_id, amount, source, date, created_at) VALUES(?,?,?,?,?)",
                   (get_user_id(), amount, name, str(datetime.date.today()), now))
    else:
        category = infer_transaction_category(name) if should_autocategorize(category) else category
        db.execute("INSERT INTO expenses(user_id, amount, category, description, date, created_at) VALUES(?,?,?,?,?,?)",
                   (get_user_id(), amount, category, name, str(datetime.date.today()), now))
    db.commit()
    return api_dashboard_data()

@app.route("/api/transactions/<transaction_key>", methods=["PUT", "DELETE"])
@login_required
def api_update_transaction(transaction_key):
    if "_" not in transaction_key:
        return jsonify({"error": "Invalid transaction id."}), 400

    trans_type, raw_id = transaction_key.split("_", 1)
    if trans_type not in ("income", "expense") or not raw_id.isdigit():
        return jsonify({"error": "Invalid transaction id."}), 400

    db = get_db()
    uid = get_user_id()
    row_id = int(raw_id)

    if request.method == "DELETE":
        table = "income" if trans_type == "income" else "expenses"
        db.execute(f"DELETE FROM {table} WHERE id=? AND user_id=?", (row_id, uid))
        db.commit()
        return api_dashboard_data()

    data = request.get_json(silent=True) or {}
    amount = float(data.get("amount") or 0)
    name = (data.get("name") or data.get("description") or "").strip()
    category = (data.get("category") or "").strip()
    if amount <= 0 or not name:
        return jsonify({"error": "Amount and description are required."}), 400

    if trans_type == "income":
        db.execute(
            "UPDATE income SET amount=?, source=? WHERE id=? AND user_id=?",
            (amount, name, row_id, uid)
        )
    else:
        category = infer_transaction_category(name) if should_autocategorize(category) else category
        db.execute(
            "UPDATE expenses SET amount=?, category=?, description=? WHERE id=? AND user_id=?",
            (amount, category, name, row_id, uid)
        )
    db.commit()
    return api_dashboard_data()

@app.route("/api/recurring_transactions", methods=["GET", "POST"])
@login_required
def api_recurring_transactions():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        trans_type = (data.get("type") or "").strip().lower()
        name = (data.get("name") or "").strip()
        amount = float(data.get("amount") or 0)
        category = (data.get("category") or "").strip()
        day_of_month = int(data.get("dayOfMonth") or data.get("day_of_month") or 1)
        day_of_month = max(1, min(day_of_month, 28))
        if trans_type not in ("income", "expense") or not name or amount <= 0:
            return jsonify({"error": "Type, description and amount are required."}), 400
        if trans_type == "expense" and should_autocategorize(category):
            category = infer_transaction_category(name)
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            """INSERT INTO recurring_transactions(user_id, type, name, amount, category, day_of_month, active, created_at)
               VALUES(?,?,?,?,?,?,1,?)""",
            (uid, trans_type, name, amount, category, day_of_month, now)
        )
        db.commit()
    rows = db.execute(
        """SELECT id, type, name, amount, category, day_of_month AS dayOfMonth,
                  active, last_run_date AS lastRunDate
           FROM recurring_transactions WHERE user_id=? ORDER BY id DESC""",
        (uid,)
    ).fetchall()
    return jsonify(row_list(rows))

@app.route("/api/recurring_transactions/<int:recurring_id>", methods=["DELETE"])
@login_required
def api_delete_recurring_transaction(recurring_id):
    db = get_db()
    db.execute("DELETE FROM recurring_transactions WHERE id=? AND user_id=?", (recurring_id, get_user_id()))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/budget_categories", methods=["GET", "POST"])
@login_required
def api_budget_categories():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        category_id = data.get("id")
        name = (data.get("name") or "").strip()
        limit_amount = float(data.get("limit") or data.get("limit_amount") or 0)
        color = data.get("color") or "#0ea5e9"
        if not name or limit_amount <= 0:
            return jsonify({"error": "Name and limit are required."}), 400
        if category_id:
            db.execute(
                "UPDATE budget_categories SET name=?, limit_amount=?, monthly_limit=?, color=? WHERE id=? AND user_id=?",
                (name, limit_amount, limit_amount, color, category_id, uid)
            )
        else:
            db.execute(
                "INSERT INTO budget_categories(user_id, name, limit_amount, monthly_limit, color) VALUES(?,?,?,?,?)",
                (uid, name, limit_amount, limit_amount, color)
            )
        db.commit()
    rows = db.execute(
        "SELECT id, name, limit_amount AS 'limit', color FROM budget_categories WHERE user_id=? ORDER BY id",
        (uid,)
    ).fetchall()
    return jsonify(row_list(rows))

@app.route("/api/budget_categories/<int:category_id>", methods=["DELETE"])
@login_required
def api_delete_budget_category(category_id):
    db = get_db()
    db.execute("DELETE FROM budget_categories WHERE id=? AND user_id=?", (category_id, get_user_id()))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/accounts", methods=["GET", "POST"])
@login_required
def api_accounts():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        account_type = (data.get("type") or "").strip()
        balance = float(data.get("balance") or 0)
        if not name or account_type not in ("bank", "wallet", "savings", "credit", "loan"):
            return jsonify({"error": "Name and account type are required."}), 400
        db.execute("INSERT INTO accounts(user_id, name, type, account_type, balance) VALUES(?,?,?,?,?)",
                   (uid, name, account_type, account_type, balance))
        db.commit()
    else:
        sync_savings_account(uid)
        db.commit()
    return jsonify(row_list(db.execute(
        "SELECT id, name, type, balance FROM accounts WHERE user_id=? ORDER BY id", (uid,)
    ).fetchall()))

@app.route("/api/accounts/transfer", methods=["POST"])
@login_required
def api_account_transfer():
    db = get_db()
    uid = get_user_id()
    data = request.get_json(silent=True) or {}
    from_id = int(data.get("fromAccountId") or 0)
    to_id = int(data.get("toAccountId") or 0)
    amount = float(data.get("amount") or 0)
    note = (data.get("note") or "").strip()
    if from_id == to_id or amount <= 0:
        return jsonify({"error": "Choose two different accounts and a valid amount."}), 400
    accounts = db.execute(
        "SELECT id, balance FROM accounts WHERE user_id=? AND id IN (?,?)",
        (uid, from_id, to_id)
    ).fetchall()
    if len(accounts) != 2:
        return jsonify({"error": "Both accounts must belong to your profile."}), 404
    db.execute("UPDATE accounts SET balance=COALESCE(balance,0)-? WHERE id=? AND user_id=?", (amount, from_id, uid))
    db.execute("UPDATE accounts SET balance=COALESCE(balance,0)+? WHERE id=? AND user_id=?", (amount, to_id, uid))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """INSERT INTO account_transfers(user_id, from_account_id, to_account_id, amount, note, date, created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (uid, from_id, to_id, amount, note, str(datetime.date.today()), now)
    )
    db.commit()
    return jsonify(row_list(db.execute(
        "SELECT id, name, type, balance FROM accounts WHERE user_id=? ORDER BY id", (uid,)
    ).fetchall()))

@app.route("/api/investments", methods=["GET", "POST"])
@login_required
def api_investments():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        investment_id = data.get("id")
        asset_type = (data.get("assetType") or data.get("asset_type") or "").strip().lower()
        symbol = (data.get("symbol") or "").strip().upper()
        name = (data.get("name") or symbol).strip()
        quantity = float(data.get("quantity") or 0)
        buy_price = float(data.get("buyPrice") or data.get("buy_price") or 0)
        current_price = float(data.get("currentPrice") or data.get("current_price") or 0)
        if asset_type not in ("stock", "crypto") or not symbol or quantity <= 0 or buy_price < 0 or current_price < 0:
            return jsonify({"error": "Asset type, symbol, quantity, buy price and current price are required."}), 400
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if investment_id:
            db.execute(
                """UPDATE investments
                   SET asset_type=?, symbol=?, name=?, quantity=?, buy_price=?, current_price=?, updated_at=?
                   WHERE id=? AND user_id=?""",
                (asset_type, symbol, name, quantity, buy_price, current_price, now, investment_id, uid)
            )
        else:
            db.execute(
                """INSERT INTO investments(user_id, asset_type, symbol, name, quantity, buy_price, current_price, created_at, updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (uid, asset_type, symbol, name, quantity, buy_price, current_price, now, now)
            )
        db.commit()
    rows = db.execute(
        """SELECT id, asset_type AS assetType, symbol, name, quantity, buy_price AS buyPrice,
                  current_price AS currentPrice, created_at AS createdAt, updated_at AS updatedAt
           FROM investments WHERE user_id=? ORDER BY id DESC""",
        (uid,)
    ).fetchall()
    return jsonify(portfolio_summary(rows))

@app.route("/api/investments/<int:investment_id>", methods=["DELETE"])
@login_required
def api_delete_investment(investment_id):
    db = get_db()
    db.execute("DELETE FROM investments WHERE id=? AND user_id=?", (investment_id, get_user_id()))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/goals", methods=["GET", "POST"])
@login_required
def api_goals():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        target = float(data.get("target") or 0)
        current = float(data.get("current") or 0)
        date = data.get("date") or "Oct 2026"
        if not title or target <= 0:
            return jsonify({"error": "Title and target are required."}), 400
        db.execute("""
            INSERT INTO goals(user_id, title, target, current, date, target_amount, current_amount, target_date)
            VALUES(?,?,?,?,?,?,?,?)
        """, (uid, title, target, current, date, target, current, date))
        db.commit()
    return jsonify(get_goals_with_effective_progress(db, uid))

@app.route("/api/goals/<int:goal_id>", methods=["DELETE"])
@login_required
def api_delete_goal(goal_id):
    db = get_db()
    db.execute("DELETE FROM goals WHERE id=? AND user_id=?", (goal_id, get_user_id()))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/goals/<int:goal_id>/contribute", methods=["POST"])
@login_required
def api_contribute_goal(goal_id):
    db = get_db()
    uid = get_user_id()
    data = request.get_json(silent=True) or {}
    amount = float(data.get("amount") or 0)
    if amount <= 0:
        return jsonify({"error": "Contribution amount must be positive."}), 400

    goal = db.execute(
        "SELECT id, title, current FROM goals WHERE id=? AND user_id=?",
        (goal_id, uid)
    ).fetchone()
    if not goal:
        return jsonify({"error": "Goal not found."}), 404

    today = datetime.date.today().strftime("%d %b %Y")
    db.execute(
        "INSERT INTO savings_goals(userid, amount, description, date) VALUES(?,?,?,?)",
        (uid, amount, goal["title"], today)
    )
    new_current = float(goal["current"] or 0) + amount
    db.execute(
        "UPDATE goals SET current=?, current_amount=? WHERE id=? AND user_id=?",
        (new_current, new_current, goal_id, uid)
    )
    db.commit()
    sync_savings_account(uid)
    return jsonify({"ok": True, "current": new_current})

@app.route("/api/settings", methods=["GET", "POST"])
@login_required
def api_settings():
    db = get_db()
    uid = get_user_id()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        full_name = (data.get("fullName") or "").strip() or current_user.username
        email = (data.get("email") or "").strip() or current_user.username
        if not is_valid_email(email):
            return jsonify({"error": "Please enter a valid email address."}), 400
        db.execute("""
            INSERT OR REPLACE INTO settings(user_id, full_name, email, dark_mode, profile_pic)
            VALUES(?,?,?,?,?)
        """, (
            uid,
            full_name,
            email,
            1 if data.get("darkMode", True) else 0,
            data.get("profilePic") or ""
        ))
        db.commit()
    row = db.execute(
        "SELECT full_name AS fullName, email, dark_mode AS darkMode, profile_pic AS profilePic FROM settings WHERE user_id=?",
        (uid,)
    ).fetchone()
    settings_payload = dict(row) if row else {
        "fullName": current_user.username,
        "email": current_user.username,
        "darkMode": 1,
        "profilePic": ""
    }
    settings_payload["fullName"] = settings_payload.get("fullName") or current_user.username
    settings_payload["email"] = settings_payload.get("email") or current_user.username
    settings_payload["darkMode"] = bool(settings_payload.get("darkMode", 1))
    settings_payload["profilePic"] = settings_payload.get("profilePic") or ""
    return jsonify(settings_payload)

@app.route("/api/change_password", methods=["POST"])
@login_required
def api_change_password():
    data = request.get_json(silent=True) or {}
    current_password = data.get("currentPassword") or ""
    new_password = data.get("newPassword") or ""
    confirm_password = data.get("confirmPassword") or ""

    if not current_password or not new_password or not confirm_password:
        return jsonify({"error": "Please fill all password fields."}), 400
    if new_password != confirm_password:
        return jsonify({"error": "New passwords do not match."}), 400
    if not is_strong_password(new_password):
        return jsonify({"error": "Password must be 8+ characters with uppercase, lowercase, number, and symbol."}), 400

    db = get_db()
    user = db.execute("SELECT password FROM users WHERE id=?", (get_user_id(),)).fetchone()
    if not user or not check_password_hash(user["password"], current_password):
        return jsonify({"error": "Current password is incorrect."}), 400
    if check_password_hash(user["password"], new_password):
        return jsonify({"error": "Choose a new password that is different from your current one."}), 400

    db.execute("UPDATE users SET password=? WHERE id=?", (generate_password_hash(new_password), get_user_id()))
    db.commit()
    return jsonify({"ok": True, "message": "Password updated successfully."})

@app.route("/api/profile_analytics")
@login_required
def api_profile_analytics():
    return jsonify(calculate_profile_analytics(get_db(), get_user_id()))

# -------------------- EXPORT DATA --------------------
@app.route("/export_dashboard")
@login_required
def export_dashboard():
    db = get_db()
    uid = get_user_id()
    username = current_user.username

    generated_at = datetime.datetime.now()
    income_total = db.execute("SELECT SUM(amount) FROM income WHERE user_id=?", (uid,)).fetchone()[0] or 0
    expense_total = db.execute("SELECT SUM(amount) FROM expenses WHERE user_id=?", (uid,)).fetchone()[0] or 0
    savings_total = db.execute("SELECT SUM(amount) FROM savings_goals WHERE userid=?", (uid,)).fetchone()[0] or 0
    budget_total = db.execute("SELECT SUM(limit_amount) FROM budget_categories WHERE user_id=?", (uid,)).fetchone()[0] or 0
    transactions = get_dashboard_transactions(db, uid)
    income_rows = db.execute("SELECT id, source, amount, date FROM income WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    expense_rows = db.execute(
        "SELECT id, category, description, amount, date FROM expenses WHERE user_id=? ORDER BY id",
        (uid,)
    ).fetchall()
    budget_rows = db.execute("SELECT name, limit_amount, color FROM budget_categories WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    savings_rows = db.execute("SELECT id, description, date, amount FROM savings_goals WHERE userid=? ORDER BY id", (uid,)).fetchall()
    account_rows = db.execute("SELECT id, name, type, balance FROM accounts WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    goal_rows = db.execute("SELECT id, title, target, current, date FROM goals WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    recurring_rows = db.execute(
        "SELECT id, type, name, amount, category, day_of_month, active, last_run_date FROM recurring_transactions WHERE user_id=? ORDER BY id",
        (uid,)
    ).fetchall()
    settings_row = db.execute("SELECT full_name, email, dark_mode FROM settings WHERE user_id=?", (uid,)).fetchone()

    report_sections = [
        ("SUMMARY", [
            ["Total Income", income_total],
            ["Total Expenses", expense_total],
            ["Net Savings", income_total - expense_total],
            ["Savings Records Total", savings_total],
            ["Budget Total", budget_total],
        ]),
        ("TRANSACTIONS", [["Type", "Category", "Description", "Amount", "Date", "Reference ID"]] + [
            [row["type"], row["category"], row["description"], row["amount"], row["date"], row["raw_id"]]
            for row in transactions
        ]),
        ("INCOME ENTRIES", [["Source / Description", "Amount", "Date", "Reference ID"]] + [
            [row["source"], row["amount"], row["date"], row["id"]] for row in income_rows
        ]),
        ("EXPENSE ENTRIES", [["Category", "Description", "Amount", "Date", "Reference ID"]] + [
            [row["category"], row["description"] or row["category"], row["amount"], row["date"], row["id"]]
            for row in expense_rows
        ]),
        ("BUDGET CATEGORIES", [["Name", "Limit", "Color"]] + [
            [row["name"], row["limit_amount"], row["color"]] for row in budget_rows
        ]),
        ("SAVINGS ENTRIES", [["Description", "Date", "Amount", "Reference ID"]] + [
            [row["description"], row["date"], row["amount"], row["id"]] for row in savings_rows
        ]),
        ("ACCOUNTS", [["Name", "Type", "Balance", "Reference ID"]] + [
            [row["name"], row["type"], row["balance"], row["id"]] for row in account_rows
        ]),
        ("GOALS", [["Title", "Target", "Current", "Target Date", "Reference ID"]] + [
            [row["title"], row["target"], row["current"], row["date"], row["id"]] for row in goal_rows
        ]),
        ("RECURRING TRANSACTIONS", [["Type", "Description", "Amount", "Category", "Day Of Month", "Active", "Last Run", "Reference ID"]] + [
            [row["type"], row["name"], row["amount"], row["category"], row["day_of_month"], "Yes" if row["active"] else "No", row["last_run_date"], row["id"]]
            for row in recurring_rows
        ]),
    ]
    if settings_row:
        report_sections.append(("SETTINGS", [
            ["Full Name", "Email", "Dark Mode"],
            [settings_row["full_name"], settings_row["email"], "Yes" if settings_row["dark_mode"] else "No"]
        ]))

    export_format = (request.args.get("format") or "csv").lower()
    stamp = generated_at.strftime('%Y%m%d_%H%M%S')

    if export_format in ("excel", "xls"):
        html_parts = [
            "<html><head><meta charset='utf-8'></head><body>",
            f"<h1>FinanceFlow Full Report</h1><p>{escape(username)} | {generated_at:%Y-%m-%d %H:%M:%S}</p>"
        ]
        for title, rows in report_sections:
            html_parts.append(f"<h2>{escape(title)}</h2><table border='1'>")
            for row in rows:
                html_parts.append("<tr>" + "".join(f"<td>{escape(str(cell or ''))}</td>" for cell in row) + "</tr>")
            html_parts.append("</table>")
        html_parts.append("</body></html>")
        response = Response("".join(html_parts), mimetype="application/vnd.ms-excel")
        filename = f"FinanceFlow_Full_Report_{stamp}.xls"
    elif export_format == "pdf":
        lines = [
            "FinanceFlow Full Report",
            f"User: {username}",
            f"Generated At: {generated_at:%Y-%m-%d %H:%M:%S}",
            "",
        ]
        for title, rows in report_sections:
            lines.append(title)
            for row in rows[:40]:
                lines.append(" | ".join(str(cell or "") for cell in row))
            lines.append("")
        text = "\n".join(lines).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 10 Tf 40 780 Td 12 TL ({text[:6500].replace(chr(10), ') Tj T* (')}) Tj ET"
        objects = [
            "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
            "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
            "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj",
            "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
            f"5 0 obj << /Length {len(stream.encode('latin-1', 'ignore'))} >> stream\n{stream}\nendstream endobj",
        ]
        pdf = "%PDF-1.4\n"
        offsets = [0]
        for obj in objects:
            offsets.append(len(pdf.encode("latin-1")))
            pdf += obj + "\n"
        xref_pos = len(pdf.encode("latin-1"))
        pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
        pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets[1:])
        pdf += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF"
        response = Response(pdf.encode("latin-1", "ignore"), mimetype="application/pdf")
        filename = f"FinanceFlow_Full_Report_{stamp}.pdf"
    else:
        si = StringIO()
        cw = csv.writer(si)
        cw.writerow(["FINANCEFLOW FULL REPORT", username])
        cw.writerow(["Generated At", generated_at.strftime("%Y-%m-%d %H:%M:%S")])
        cw.writerow([])
        for title, rows in report_sections:
            cw.writerow([title])
            for row in rows:
                cw.writerow(row)
            cw.writerow([])
        response = Response(si.getvalue(), mimetype="text/csv")
        filename = f"FinanceFlow_Full_Report_{stamp}.csv"

    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response

@app.route("/export_monthly_report")
@login_required
def export_monthly_report():
    db = get_db()
    uid = get_user_id()
    start, end = month_bounds(request.args.get("month"))
    month_title = start.strftime("%B %Y")
    export_format = (request.args.get("format") or "csv").lower()
    income_rows = db.execute(
        "SELECT source, amount, date FROM income WHERE user_id=? AND date>=? AND date<? ORDER BY date",
        (uid, str(start), str(end))
    ).fetchall()
    expense_rows = db.execute(
        "SELECT category, description, amount, date FROM expenses WHERE user_id=? AND date>=? AND date<? ORDER BY date",
        (uid, str(start), str(end))
    ).fetchall()
    income_total = sum(float(row["amount"] or 0) for row in income_rows)
    expense_total = sum(float(row["amount"] or 0) for row in expense_rows)
    summary_rows = [
        ["Month", month_title],
        ["Income", income_total],
        ["Expenses", expense_total],
        ["Net Savings", income_total - expense_total],
    ]
    stamp = start.strftime("%Y_%m")

    if export_format == "pdf":
        lines = [f"FinanceFlow Monthly Report - {month_title}", ""]
        lines += [f"{row[0]}: {row[1]}" for row in summary_rows]
        lines += ["", "Income"]
        lines += [f"{row['date']} | {row['source']} | {row['amount']}" for row in income_rows[:35]]
        lines += ["", "Expenses"]
        lines += [f"{row['date']} | {row['category']} | {row['description'] or row['category']} | {row['amount']}" for row in expense_rows[:35]]
        text = "\n".join(lines).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 10 Tf 40 780 Td 12 TL ({text[:6500].replace(chr(10), ') Tj T* (')}) Tj ET"
        objects = [
            "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
            "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
            "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj",
            "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
            f"5 0 obj << /Length {len(stream.encode('latin-1', 'ignore'))} >> stream\n{stream}\nendstream endobj",
        ]
        pdf = "%PDF-1.4\n"
        offsets = [0]
        for obj in objects:
            offsets.append(len(pdf.encode("latin-1")))
            pdf += obj + "\n"
        xref_pos = len(pdf.encode("latin-1"))
        pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
        pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets[1:])
        pdf += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF"
        response = Response(pdf.encode("latin-1", "ignore"), mimetype="application/pdf")
        filename = f"FinanceFlow_{stamp}_Monthly_Report.pdf"
    else:
        si = StringIO()
        cw = csv.writer(si)
        cw.writerow([f"FINANCEFLOW MONTHLY REPORT - {month_title}"])
        for row in summary_rows:
            cw.writerow(row)
        cw.writerow([])
        cw.writerow(["INCOME"])
        cw.writerow(["Date", "Source", "Amount"])
        for row in income_rows:
            cw.writerow([row["date"], row["source"], row["amount"]])
        cw.writerow([])
        cw.writerow(["EXPENSES"])
        cw.writerow(["Date", "Category", "Description", "Amount"])
        for row in expense_rows:
            cw.writerow([row["date"], row["category"], row["description"] or row["category"], row["amount"]])
        response = Response(si.getvalue(), mimetype="text/csv")
        filename = f"FinanceFlow_{stamp}_Monthly_Report.csv"
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


# -------------------- ACCOUNT DELETION --------------------
@app.route('/delete_account', methods=['POST'])
@login_required
def delete_account():
    db = get_db()
    uid = get_user_id()
    try:
        # Remove user-related records
        db.execute("DELETE FROM income WHERE user_id=?", (uid,))
        db.execute("DELETE FROM expenses WHERE user_id=?", (uid,))
        db.execute("DELETE FROM savings_goals WHERE userid=?", (uid,))
        db.execute("DELETE FROM budget WHERE user_id=?", (uid,))
        db.execute("DELETE FROM budget_categories WHERE user_id=?", (uid,))
        db.execute("DELETE FROM recurring_transactions WHERE user_id=?", (uid,))
        db.execute("DELETE FROM investments WHERE user_id=?", (uid,))
        db.execute("DELETE FROM account_transfers WHERE user_id=?", (uid,))
        db.execute("DELETE FROM accounts WHERE user_id=?", (uid,))
        db.execute("DELETE FROM goals WHERE user_id=?", (uid,))
        db.execute("DELETE FROM settings WHERE user_id=?", (uid,))
        # Finally remove the user
        db.execute("DELETE FROM users WHERE id=?", (uid,))
        db.commit()
    except Exception as e:
        db.rollback()
        return ("Error deleting account", 500)
    # logout the user session after deletion
    try:
        logout_user()
    except:
        pass
    return ("OK", 200)


# -------------------- RUN APP --------------------
prepare_database_file()
with app.app_context():
    create_tables()

if __name__ == "__main__":
    app.run(debug=True)
