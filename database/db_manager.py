import sqlite3
import os
import json
from datetime import datetime
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, DEFAULT_CATEGORIES


class DatabaseManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        self.db_path = DB_PATH
        self._initialized = True
        self.init_db()

    def get_conn(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        with self.get_conn() as conn:
            c = conn.cursor()

            c.execute('''CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                description TEXT DEFAULT '',
                payment_method TEXT DEFAULT 'Cash',
                tags TEXT DEFAULT '',
                is_recurring INTEGER DEFAULT 0,
                recurring_period TEXT DEFAULT '',
                receipt_path TEXT DEFAULT '',
                ai_analyzed INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS income (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                source TEXT DEFAULT '',
                date TEXT NOT NULL,
                description TEXT DEFAULT '',
                is_recurring INTEGER DEFAULT 0,
                recurring_period TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                color TEXT DEFAULT '#808080',
                icon TEXT DEFAULT '📦',
                monthly_budget REAL DEFAULT 0
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                UNIQUE(category, month, year)
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS bill_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT,
                analysis_json TEXT,
                total_amount REAL DEFAULT 0,
                imported INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )''')

            for cat in DEFAULT_CATEGORIES:
                c.execute(
                    "INSERT OR IGNORE INTO categories (name, color, icon) VALUES (?,?,?)", cat
                )
            conn.commit()

    # ──────────────────────────── EXPENSES ────────────────────────────
    def add_expense(self, data: dict) -> int:
        with self.get_conn() as conn:
            c = conn.cursor()
            c.execute(
                '''INSERT INTO expenses
                   (title,amount,category,date,description,payment_method,tags,
                    is_recurring,recurring_period,receipt_path,ai_analyzed)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                (data['title'], data['amount'], data['category'], data['date'],
                 data.get('description', ''), data.get('payment_method', 'Cash'),
                 data.get('tags', ''), int(data.get('is_recurring', 0)),
                 data.get('recurring_period', ''), data.get('receipt_path', ''),
                 int(data.get('ai_analyzed', 0)))
            )
            conn.commit()
            return c.lastrowid

    def get_expenses(self, filters=None) -> list:
        query = "SELECT * FROM expenses WHERE 1=1"
        params = []
        if filters:
            if filters.get('category') and filters['category'] != 'All':
                query += " AND category=?"
                params.append(filters['category'])
            if filters.get('start_date'):
                query += " AND date>=?"
                params.append(filters['start_date'])
            if filters.get('end_date'):
                query += " AND date<=?"
                params.append(filters['end_date'])
            if filters.get('payment_method') and filters['payment_method'] != 'All':
                query += " AND payment_method=?"
                params.append(filters['payment_method'])
            if filters.get('search'):
                s = f"%{filters['search']}%"
                query += " AND (title LIKE ? OR description LIKE ? OR tags LIKE ?)"
                params.extend([s, s, s])
        query += " ORDER BY date DESC, created_at DESC"
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_expense_by_id(self, eid: int) -> dict:
        with self.get_conn() as conn:
            row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
            return dict(row) if row else {}

    def update_expense(self, eid: int, data: dict):
        with self.get_conn() as conn:
            conn.execute(
                '''UPDATE expenses SET title=?,amount=?,category=?,date=?,description=?,
                   payment_method=?,tags=?,is_recurring=?,recurring_period=? WHERE id=?''',
                (data['title'], data['amount'], data['category'], data['date'],
                 data.get('description', ''), data.get('payment_method', 'Cash'),
                 data.get('tags', ''), int(data.get('is_recurring', 0)),
                 data.get('recurring_period', ''), eid)
            )
            conn.commit()

    def delete_expense(self, eid: int):
        with self.get_conn() as conn:
            conn.execute("DELETE FROM expenses WHERE id=?", (eid,))
            conn.commit()

    def delete_expenses_bulk(self, ids: list):
        with self.get_conn() as conn:
            conn.executemany("DELETE FROM expenses WHERE id=?", [(i,) for i in ids])
            conn.commit()

    # ──────────────────────────── INCOME ────────────────────────────
    def add_income(self, data: dict) -> int:
        with self.get_conn() as conn:
            c = conn.cursor()
            c.execute(
                '''INSERT INTO income (title,amount,source,date,description,is_recurring,recurring_period)
                   VALUES (?,?,?,?,?,?,?)''',
                (data['title'], data['amount'], data.get('source', ''),
                 data['date'], data.get('description', ''),
                 int(data.get('is_recurring', 0)), data.get('recurring_period', ''))
            )
            conn.commit()
            return c.lastrowid

    def get_income(self, filters=None) -> list:
        query = "SELECT * FROM income WHERE 1=1"
        params = []
        if filters:
            if filters.get('start_date'):
                query += " AND date>=?"
                params.append(filters['start_date'])
            if filters.get('end_date'):
                query += " AND date<=?"
                params.append(filters['end_date'])
        query += " ORDER BY date DESC"
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def delete_income(self, iid: int):
        with self.get_conn() as conn:
            conn.execute("DELETE FROM income WHERE id=?", (iid,))
            conn.commit()

    # ──────────────────────────── CATEGORIES ────────────────────────────
    def get_categories(self) -> list:
        with self.get_conn() as conn:
            return [dict(r) for r in
                    conn.execute("SELECT * FROM categories ORDER BY name").fetchall()]

    def get_category_names(self) -> list:
        return [c['name'] for c in self.get_categories()]

    def add_category(self, name: str, color: str, icon: str) -> bool:
        try:
            with self.get_conn() as conn:
                conn.execute(
                    "INSERT INTO categories (name,color,icon) VALUES (?,?,?)",
                    (name, color, icon)
                )
                conn.commit()
            return True
        except Exception:
            return False

    def update_category_budget(self, name: str, budget: float):
        with self.get_conn() as conn:
            conn.execute(
                "UPDATE categories SET monthly_budget=? WHERE name=?", (budget, name)
            )
            conn.commit()

    def delete_category(self, name: str):
        with self.get_conn() as conn:
            conn.execute("DELETE FROM categories WHERE name=?", (name,))
            conn.commit()

    # ──────────────────────────── BUDGETS ────────────────────────────
    def set_budget(self, category: str, amount: float, month: int, year: int):
        with self.get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO budgets (category,amount,month,year) VALUES (?,?,?,?)",
                (category, amount, month, year)
            )
            conn.commit()

    def get_budgets(self, month: int, year: int) -> list:
        with self.get_conn() as conn:
            return [dict(r) for r in
                    conn.execute(
                        "SELECT * FROM budgets WHERE month=? AND year=?",
                        (month, year)
                    ).fetchall()]

    def delete_budget(self, bid: int):
        with self.get_conn() as conn:
            conn.execute("DELETE FROM budgets WHERE id=?", (bid,))
            conn.commit()

    # ──────────────────────────── ANALYTICS ────────────────────────────
    def get_monthly_category_totals(self, month: int, year: int) -> list:
        prefix = f"{year}-{month:02d}%"
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT category, SUM(amount) as total FROM expenses WHERE date LIKE ? GROUP BY category",
                (prefix,)
            ).fetchall()]

    def get_yearly_monthly_totals(self, year: int) -> list:
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(
                """SELECT strftime('%m', date) as month, SUM(amount) as total
                   FROM expenses WHERE date LIKE ? GROUP BY month ORDER BY month""",
                (f"{year}%",)
            ).fetchall()]

    def get_yearly_monthly_income(self, year: int) -> list:
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(
                """SELECT strftime('%m', date) as month, SUM(amount) as total
                   FROM income WHERE date LIKE ? GROUP BY month ORDER BY month""",
                (f"{year}%",)
            ).fetchall()]

    def get_total_expenses(self, start_date=None, end_date=None) -> float:
        query = "SELECT COALESCE(SUM(amount),0) as total FROM expenses WHERE 1=1"
        params = []
        if start_date:
            query += " AND date>=?"
            params.append(start_date)
        if end_date:
            query += " AND date<=?"
            params.append(end_date)
        with self.get_conn() as conn:
            return conn.execute(query, params).fetchone()[0]

    def get_total_income(self, start_date=None, end_date=None) -> float:
        query = "SELECT COALESCE(SUM(amount),0) as total FROM income WHERE 1=1"
        params = []
        if start_date:
            query += " AND date>=?"
            params.append(start_date)
        if end_date:
            query += " AND date<=?"
            params.append(end_date)
        with self.get_conn() as conn:
            return conn.execute(query, params).fetchone()[0]

    def get_recent_expenses(self, limit=10) -> list:
        with self.get_conn() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM expenses ORDER BY date DESC, created_at DESC LIMIT ?", (limit,)
            ).fetchall()]

    # ──────────────────────────── BILL ANALYSES ────────────────────────────
    def save_analysis(self, file_name: str, analysis: dict, total: float) -> int:
        with self.get_conn() as conn:
            c = conn.cursor()
            c.execute(
                "INSERT INTO bill_analyses (file_name,analysis_json,total_amount) VALUES (?,?,?)",
                (file_name, json.dumps(analysis), total)
            )
            conn.commit()
            return c.lastrowid

    def get_analyses(self) -> list:
        with self.get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM bill_analyses ORDER BY created_at DESC"
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                try:
                    d['analysis'] = json.loads(d['analysis_json'])
                except Exception:
                    d['analysis'] = {}
                result.append(d)
            return result

    def mark_analysis_imported(self, aid: int):
        with self.get_conn() as conn:
            conn.execute("UPDATE bill_analyses SET imported=1 WHERE id=?", (aid,))
            conn.commit()

    # ──────────────────────────── SETTINGS ────────────────────────────
    def get_setting(self, key: str, default='') -> str:
        with self.get_conn() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key=?", (key,)
            ).fetchone()
            return row[0] if row else default

    def set_setting(self, key: str, value):
        with self.get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)",
                (key, str(value))
            )
            conn.commit()
