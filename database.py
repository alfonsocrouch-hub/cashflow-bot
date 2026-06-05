import json
import sqlite3
from contextlib import contextmanager
from datetime import date

from config import DB_PATH


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('ingreso', 'egreso')),
                category TEXT,
                subcategory TEXT,
                product TEXT,
                client TEXT,
                amount REAL NOT NULL,
                transaction_date TEXT NOT NULL,
                payment_condition TEXT DEFAULT 'contado',
                credit_days INTEGER DEFAULT 0,
                expected_payment_date TEXT,
                description TEXT,
                is_future INTEGER DEFAULT 0,
                is_paid INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS transfers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_company TEXT NOT NULL,
                dest_company TEXT NOT NULL,
                amount REAL NOT NULL,
                concept TEXT,
                transfer_date TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS conversation_state (
                phone TEXT PRIMARY KEY,
                state TEXT DEFAULT 'idle',
                data TEXT DEFAULT '{}',
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE INDEX IF NOT EXISTS idx_tx_company ON transactions(company);
            CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(transaction_date);
            CREATE INDEX IF NOT EXISTS idx_tx_epd ON transactions(expected_payment_date);
        """)


# ── Conversation state ──────────────────────────────────────────────────────

def get_state(phone: str) -> tuple:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT state, data FROM conversation_state WHERE phone = ?", (phone,)
        ).fetchone()
    if row:
        return row["state"], json.loads(row["data"] or "{}")
    return "idle", {}


def save_state(phone: str, state: str, data: dict):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO conversation_state (phone, state, data, updated_at)
            VALUES (?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(phone) DO UPDATE SET
                state = excluded.state,
                data = excluded.data,
                updated_at = excluded.updated_at
        """, (phone, state, json.dumps(data, ensure_ascii=False)))


# ── Transactions ────────────────────────────────────────────────────────────

def insert_transaction(t: dict) -> int:
    with get_conn() as conn:
        cur = conn.execute("""
            INSERT INTO transactions (
                company, type, category, subcategory, product, client,
                amount, transaction_date, payment_condition, credit_days,
                expected_payment_date, description, is_future, is_paid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            t["company"], t["type"], t.get("category"), t.get("subcategory"),
            t.get("product"), t.get("client"), t["amount"],
            t["transaction_date"], t.get("payment_condition", "contado"),
            t.get("credit_days", 0), t.get("expected_payment_date"),
            t.get("description"), int(t.get("is_future", False)),
            int(t.get("is_paid", False))
        ))
        return cur.lastrowid


def insert_transfer(t: dict) -> int:
    with get_conn() as conn:
        cur = conn.execute("""
            INSERT INTO transfers (source_company, dest_company, amount, concept, transfer_date)
            VALUES (?, ?, ?, ?, ?)
        """, (t["source_company"], t["dest_company"], t["amount"],
              t.get("concept"), t["transfer_date"]))
        return cur.lastrowid


def get_transactions(company: str = None, start_date: str = None, end_date: str = None,
                     tx_type: str = None) -> list:
    with get_conn() as conn:
        q = "SELECT * FROM transactions WHERE 1=1"
        params = []
        if company:
            q += " AND company = ?"
            params.append(company)
        if start_date:
            q += " AND transaction_date >= ?"
            params.append(start_date)
        if end_date:
            q += " AND transaction_date <= ?"
            params.append(end_date)
        if tx_type:
            q += " AND type = ?"
            params.append(tx_type)
        q += " ORDER BY transaction_date ASC, id ASC"
        return [dict(r) for r in conn.execute(q, params).fetchall()]


def get_transfers(start_date: str = None, end_date: str = None) -> list:
    with get_conn() as conn:
        q = "SELECT * FROM transfers WHERE 1=1"
        params = []
        if start_date:
            q += " AND transfer_date >= ?"
            params.append(start_date)
        if end_date:
            q += " AND transfer_date <= ?"
            params.append(end_date)
        q += " ORDER BY transfer_date ASC"
        return [dict(r) for r in conn.execute(q, params).fetchall()]


def get_pending_collections(company: str = None, start_date: str = None,
                            end_date: str = None) -> list:
    with get_conn() as conn:
        q = """
            SELECT * FROM transactions
            WHERE type = 'ingreso'
            AND payment_condition = 'credito'
            AND is_paid = 0
        """
        params = []
        if company:
            q += " AND company = ?"
            params.append(company)
        if start_date:
            q += " AND expected_payment_date >= ?"
            params.append(start_date)
        if end_date:
            q += " AND expected_payment_date <= ?"
            params.append(end_date)
        q += " ORDER BY expected_payment_date ASC"
        return [dict(r) for r in conn.execute(q, params).fetchall()]


def get_balance(company: str) -> dict:
    today = date.today().isoformat()
    with get_conn() as conn:
        # Cash effectively received: contado + credito already due/paid
        cash_in = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transactions
            WHERE type = 'ingreso' AND company = ? AND is_future = 0
            AND (
                payment_condition = 'contado'
                OR (payment_condition = 'credito' AND expected_payment_date <= ?)
            )
        """, (company, today)).fetchone()[0]

        cash_out = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transactions
            WHERE type = 'egreso' AND company = ? AND transaction_date <= ?
        """, (company, today)).fetchone()[0]

        pending_in = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transactions
            WHERE type = 'ingreso' AND company = ?
            AND payment_condition = 'credito'
            AND is_paid = 0
            AND expected_payment_date > ?
        """, (company, today)).fetchone()[0]

        future_out = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transactions
            WHERE type = 'egreso' AND company = ? AND transaction_date > ?
        """, (company, today)).fetchone()[0]

        transfers_in = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transfers
            WHERE dest_company = ? AND transfer_date <= ?
        """, (company, today)).fetchone()[0]

        transfers_out = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transfers
            WHERE source_company = ? AND transfer_date <= ?
        """, (company, today)).fetchone()[0]

    balance = cash_in + transfers_in - cash_out - transfers_out
    return {
        "company": company,
        "cash_in": cash_in,
        "cash_out": cash_out,
        "transfers_in": transfers_in,
        "transfers_out": transfers_out,
        "balance": balance,
        "pending_in": pending_in,
        "future_out": future_out,
        "total_balance": balance + pending_in,
    }


def get_historical_averages(company: str, months: int = 3) -> dict:
    """Returns avg monthly income and expense based on last N months of real data."""
    from datetime import timedelta
    end = date.today().replace(day=1)
    start = (end.replace(day=1) - timedelta(days=months * 30)).replace(day=1)

    with get_conn() as conn:
        avg_in = conn.execute("""
            SELECT COALESCE(AVG(monthly), 0) FROM (
                SELECT strftime('%Y-%m', transaction_date) as mo, SUM(amount) as monthly
                FROM transactions
                WHERE type = 'ingreso' AND company = ?
                AND transaction_date >= ? AND transaction_date < ?
                AND is_future = 0
                GROUP BY mo
            )
        """, (company, start.isoformat(), end.isoformat())).fetchone()[0]

        avg_out = conn.execute("""
            SELECT COALESCE(AVG(monthly), 0) FROM (
                SELECT strftime('%Y-%m', transaction_date) as mo, SUM(amount) as monthly
                FROM transactions
                WHERE type = 'egreso' AND company = ?
                AND transaction_date >= ? AND transaction_date < ?
                AND is_future = 0
                GROUP BY mo
            )
        """, (company, start.isoformat(), end.isoformat())).fetchone()[0]

    return {"avg_income": avg_in, "avg_expense": avg_out}
