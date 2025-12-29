# app/db.py
import sys, os
import sqlite3
from pathlib import Path
from datetime import date, datetime

if getattr(sys, 'frozen', False):
    # Running as a bundled executable
    BASE_DIR = Path(sys.executable).parent
else:
    # Running as a normal Python script
    BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "store.db"
# -------------------------------------

def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with WAL mode enabled and Row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode to allow simultaneous reads and writes
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    """Create tables if they don't exist yet."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = get_connection()
    cur = conn.cursor()

    # 1) INVENTORY TABLE
    # Added 'min_stock' column for critical stock alerts
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory (
            barcode        TEXT PRIMARY KEY,
            name           TEXT NOT NULL,
            category       TEXT,
            sale_price     REAL NOT NULL DEFAULT 0,
            purchase_price REAL NOT NULL DEFAULT 0,
            stock          REAL NOT NULL DEFAULT 0,
            min_stock      REAL NOT NULL DEFAULT 0,
            vat            REAL NOT NULL DEFAULT 0,
            unit           TEXT,
            brand          TEXT
        );
        """
    )

    # 2) SALES / TRANSACTIONS TABLE
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sales (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            datetime        TEXT NOT NULL,
            payment_method  TEXT NOT NULL,   -- 'NAKIT' / 'KART'
            total_amount    REAL NOT NULL,
            discount_amount REAL NOT NULL DEFAULT 0,
            note            TEXT
        );
        """
    )

    # 3) SALES LINE ITEMS TABLE
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sale_items (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id      INTEGER NOT NULL,
            barcode      TEXT,
            name         TEXT,
            quantity     REAL NOT NULL DEFAULT 1,
            unit_price   REAL NOT NULL DEFAULT 0,
            vat          REAL NOT NULL DEFAULT 0,
            line_total   REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE
        );
        """
    )

    # 4) CANCELLATION LOGS
    # Tracks items deleted from the UI before sale completion
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS cancellations (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            datetime     TEXT NOT NULL,
            barcode      TEXT,
            name         TEXT,
            quantity     REAL NOT NULL DEFAULT 0,
            reason       TEXT 
        );
        """
    )

    # -- MIGRATION HELPER --
    # If using an old DB file, try adding the new column safely
    try:
        cur.execute("ALTER TABLE inventory ADD COLUMN min_stock REAL DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Column likely exists

    conn.commit()
    conn.close()


# ----- INVENTORY HELPERS -----


def insert_inventory_item(
    barcode: str,
    name: str,
    category: str,
    sale_price: float,
    purchase_price: float,
    stock: float,
    min_stock: float, 
    vat: float,
    unit: str,
    brand: str,
) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO inventory
        (barcode, name, category, sale_price, purchase_price, stock, min_stock, vat, unit, brand)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (barcode, name, category, sale_price, purchase_price, stock, min_stock, vat, unit, brand),
    )
    conn.commit()
    conn.close()


def delete_inventory_item(barcode: str) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM inventory WHERE barcode = ?", (barcode,))
    conn.commit()
    conn.close()


def load_all_inventory() -> list[dict]:
    """Return list of dicts for all inventory items."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT barcode, name, category, sale_price, purchase_price,
               stock, min_stock, vat, unit, brand
        FROM inventory
        ORDER BY name COLLATE NOCASE
        """
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_inventory() -> list[dict]:
    return load_all_inventory()


def get_inventory_item(barcode: str) -> dict | None:
    """Return a single inventory item by barcode, or None if not found."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT barcode, name, category, sale_price, purchase_price,
               stock, min_stock, vat, unit, brand
        FROM inventory
        WHERE barcode = ?
        """,
        (barcode,),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row is not None else None


def update_inventory_stock(barcode: str, delta: float) -> None:
    """
    Add 'delta' to current stock (can be negative).
    Example: delta = -1.5 after selling 1.5 kg.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE inventory
        SET stock = stock + ?
        WHERE barcode = ?
        """,
        (delta, barcode),
    )
    conn.commit()
    conn.close()


# ----- SALES WRITING HELPERS -----


def record_sale(
    datetime_str: str,
    payment_method: str,
    total_amount: float,
    discount_amount: float = 0.0,
    note: str | None = None,
    items: list[dict] | None = None,
) -> int:
    """
    Insert a sale + its line items.
    Returns the new sale_id.
    """
    if items is None:
        items = []

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO sales (datetime, payment_method, total_amount, discount_amount, note)
        VALUES (?, ?, ?, ?, ?)
        """,
        (datetime_str, payment_method, total_amount, discount_amount, note),
    )
    sale_id = cur.lastrowid

    for item in items:
        cur.execute(
            """
            INSERT INTO sale_items
            (sale_id, barcode, name, quantity, unit_price, vat, line_total)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sale_id,
                item.get("barcode"),
                item.get("name"),
                float(item.get("quantity", 0)),
                float(item.get("unit_price", 0)),
                float(item.get("vat", 0)),
                float(item.get("line_total", 0)),
            ),
        )

    conn.commit()
    conn.close()
    return sale_id


def log_cancellation(barcode: str, name: str, quantity: float, reason: str = "Satır Silme"):
    """Records an item being removed from the cart."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO cancellations (datetime, barcode, name, quantity, reason)
        VALUES (?, ?, ?, ?, ?)
        """,
        (datetime.now().isoformat(timespec='seconds'), barcode, name, quantity, reason)
    )
    conn.commit()
    conn.close()


# ----- SALES READING HELPERS (REPORTS) -----


def get_daily_sales(day: date | None = None) -> list[dict]:
    if day is None:
        day = date.today()
    day_str = day.isoformat()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM sales
        WHERE substr(datetime, 1, 10) = ?
        ORDER BY datetime ASC
        """,
        (day_str,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_daily_sale_items(day: date | None = None) -> list[dict]:
    if day is None:
        day = date.today()
    day_str = day.isoformat()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            si.id           AS item_id,
            si.sale_id      AS sale_id,
            s.datetime      AS datetime,
            s.payment_method AS payment_method,
            s.note          AS note,
            si.barcode      AS barcode,
            si.name         AS name,
            si.quantity     AS quantity,
            si.unit_price   AS unit_price,
            si.vat          AS vat,
            si.line_total   AS line_total
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        WHERE substr(s.datetime, 1, 10) = ?
        ORDER BY s.datetime DESC, si.sale_id DESC, si.id ASC
        """,
        (day_str,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_sales_between_dates(start_str: str, end_str: str) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    
    cur.execute(
        """
        SELECT
            si.id           AS item_id,
            si.sale_id      AS sale_id,
            s.datetime      AS datetime,
            s.payment_method AS payment_method,
            s.note          AS note,
            si.barcode      AS barcode,
            si.name         AS name,
            si.quantity     AS quantity,
            si.unit_price   AS unit_price,
            si.vat          AS vat,
            si.line_total   AS line_total
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        WHERE s.datetime BETWEEN ? AND ?
        ORDER BY s.datetime DESC, si.sale_id DESC
        """,
        (start_str, end_str),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_refunded_items_report(start_dt: str, end_dt: str) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            s.datetime      AS datetime,
            s.id            AS sale_id,
            si.barcode      AS barcode,
            si.name         AS name,
            si.quantity     AS quantity,
            si.line_total   AS line_total
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        WHERE s.datetime BETWEEN ? AND ?
          AND si.quantity < 0
        ORDER BY s.datetime DESC
        """,
        (start_dt, end_dt)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_cancelled_items_report(start_dt: str, end_dt: str) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM cancellations
        WHERE datetime BETWEEN ? AND ?
        ORDER BY datetime DESC
        """,
        (start_dt, end_dt)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_sale_by_id(sale_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_sale_items_by_id(sale_id: int) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM sale_items WHERE sale_id = ? ORDER BY id ASC", (sale_id,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_hourly_sales_stats(start_dt: str, end_dt: str) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT 
            strftime('%H', datetime) as hour_block,
            COUNT(*) as txn_count,
            SUM(CASE WHEN payment_method = 'NAKIT' THEN total_amount ELSE 0 END) as cash_total,
            SUM(CASE WHEN payment_method = 'KART' THEN total_amount ELSE 0 END) as card_total,
            SUM(total_amount) as grand_total
        FROM sales
        WHERE datetime BETWEEN ? AND ?
        GROUP BY hour_block
        ORDER BY hour_block ASC
        """,
        (start_dt, end_dt)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_sales_in_hour_slice(start_dt: str, end_dt: str, hour: str) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM sales
        WHERE datetime BETWEEN ? AND ?
          AND strftime('%H', datetime) = ?
        ORDER BY datetime ASC
        """,
        (start_dt, end_dt, hour)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_best_sellers(start_dt: str, end_dt: str, limit: int = 100) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT 
            si.barcode,
            si.name,
            SUM(si.quantity) as total_qty,
            SUM(si.line_total) as total_revenue
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        WHERE s.datetime BETWEEN ? AND ?
        GROUP BY si.barcode, si.name
        HAVING total_qty > 0
        ORDER BY total_qty DESC
        LIMIT ?
        """,
        (start_dt, end_dt, limit)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----- NEW MINIMUM STOCK HELPER -----

def get_low_stock_items() -> list[dict]:
    """
    Returns items where current stock <= min_stock.
    
    Logic Update:
    1. standard case: stock <= min_stock AND min_stock > 0
    2. negative stock case: stock < 0 (Show these even if min_stock is 0)
    
    This filters out items that are simply 0 stock / 0 threshold (inactive items).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT barcode, name, stock, min_stock, unit, category
        FROM inventory
        WHERE (stock <= min_stock AND min_stock > 0) 
           OR (stock < 0)
        ORDER BY stock ASC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_monthly_group_stats(start_dt: str, end_dt: str) -> list[dict]:
    """
    Groups sales by Month (YYYY-MM) between dates.
    Example: 2023-10, 2023-11, etc.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT 
            strftime('%Y-%m', datetime) as month_str,
            COUNT(*) as txn_count,
            SUM(CASE WHEN payment_method = 'NAKIT' THEN total_amount ELSE 0 END) as cash_total,
            SUM(CASE WHEN payment_method = 'KART' THEN total_amount ELSE 0 END) as card_total,
            SUM(total_amount) as grand_total
        FROM sales
        WHERE datetime BETWEEN ? AND ?
        GROUP BY month_str
        ORDER BY month_str DESC
        """,
        (start_dt, end_dt)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_sales_for_month_str(month_str: str) -> list[dict]:
    """
    Fetches transactions where the Year-Month matches (YYYY-MM).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM sales
        WHERE strftime('%Y-%m', datetime) = ?
        ORDER BY datetime DESC
        """,
        (month_str,)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]