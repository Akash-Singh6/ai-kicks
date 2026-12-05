"""SQLite storage for the AI Kickz catalog."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "kickz.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price REAL NOT NULL,
    sizes TEXT NOT NULL DEFAULT '',
    image_url TEXT NOT NULL DEFAULT '',
    stock INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

ORDERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    items TEXT NOT NULL,
    total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'Paid',
    stripe_session_id TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

ORDER_STATUSES = ("Paid", "Shipped")

SEED_PRODUCTS = [
    {
        "name": "Volt Relay 1",
        "brand": "AI Kickz",
        "description": "A low runner with a firm heel and a soft forefoot. Built for all-day city miles.",
        "price": 160.0,
        "sizes": "7, 8, 9, 10, 11, 12",
        "image_url": "",
        "stock": 12,
    },
    {
        "name": "Midnight Circuit",
        "brand": "AI Kickz",
        "description": "Matte black upper, gum outsole, and a slightly wider last than the Relay.",
        "price": 145.0,
        "sizes": "8, 9, 10, 11, 12, 13",
        "image_url": "",
        "stock": 7,
    },
    {
        "name": "Paper Trail",
        "brand": "AI Kickz",
        "description": "Cream leather court shoe. Minimal branding, stitched foxing, easy to resole.",
        "price": 120.0,
        "sizes": "6, 7, 8, 9, 10, 11",
        "image_url": "",
        "stock": 18,
    },
    {
        "name": "Harbor Low",
        "brand": "Northline",
        "description": "Salt-stained canvas and a cork-feel insole. Dries fast after wet pavement.",
        "price": 98.0,
        "sizes": "7, 8, 9, 10, 11",
        "image_url": "",
        "stock": 4,
    },
    {
        "name": "Clay Court High",
        "brand": "Northline",
        "description": "High collar, suede overlays, and a cupsole that stays quiet indoors.",
        "price": 175.0,
        "sizes": "8, 9, 10, 11, 12",
        "image_url": "",
        "stock": 0,
    },
    {
        "name": "Signal 90",
        "brand": "Fieldnote",
        "description": "Retro runner with a visible wedge and a reflective heel tab for night walks.",
        "price": 132.0,
        "sizes": "7, 8, 9, 10, 11, 12",
        "image_url": "",
        "stock": 9,
    },
]

SEED_ORDERS = [
    {
        "customer_name": "Maya Chen",
        "customer_email": "maya@example.com",
        "items": "Volt Relay 1 · size 9",
        "total": 160.0,
        "status": "Paid",
        "created_at": "2026-11-28T15:04:00Z",
    },
    {
        "customer_name": "Jordan Hale",
        "customer_email": "jordan@example.com",
        "items": "Paper Trail · size 10, Harbor Low · size 8",
        "total": 218.0,
        "status": "Paid",
        "created_at": "2026-11-27T18:41:00Z",
    },
    {
        "customer_name": "Priya Shah",
        "customer_email": "priya@example.com",
        "items": "Signal 90 · size 11",
        "total": 132.0,
        "status": "Shipped",
        "created_at": "2026-11-21T11:12:00Z",
    },
]


def _like_term(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "brand": row["brand"],
        "description": row["description"],
        "price": row["price"],
        "sizes": row["sizes"],
        "image_url": row["image_url"],
        "stock": row["stock"],
        "created_at": row["created_at"],
    }


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    fresh = not DB_PATH.exists()
    with get_connection() as connection:
        connection.execute(SCHEMA)
        if fresh:
            connection.executemany(
                """
                INSERT INTO products
                    (name, brand, description, price, sizes, image_url, stock)
                VALUES
                    (:name, :brand, :description, :price, :sizes, :image_url, :stock)
                """,
                SEED_PRODUCTS,
            )
        orders_exist = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'orders'"
        ).fetchone()
        connection.execute(ORDERS_SCHEMA)
        _ensure_orders_columns(connection)
        if orders_exist is None:
            connection.executemany(
                """
                INSERT INTO orders
                    (customer_name, customer_email, items, total, status, created_at)
                VALUES
                    (:customer_name, :customer_email, :items, :total, :status, :created_at)
                """,
                SEED_ORDERS,
            )


def list_products(query: str = "") -> list[dict]:
    term = query.strip()
    with get_connection() as connection:
        if not term:
            rows = connection.execute(
                "SELECT * FROM products ORDER BY id ASC"
            ).fetchall()
        else:
            like = _like_term(term)
            rows = connection.execute(
                """
                SELECT * FROM products
                WHERE name LIKE ? ESCAPE '\\'
                   OR brand LIKE ? ESCAPE '\\'
                   OR description LIKE ? ESCAPE '\\'
                ORDER BY id ASC
                """,
                (like, like, like),
            ).fetchall()
    return [row_to_dict(row) for row in rows]


def get_product(product_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
    return row_to_dict(row) if row else None


def create_product(data: dict) -> dict:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO products
                (name, brand, description, price, sizes, image_url, stock)
            VALUES
                (:name, :brand, :description, :price, :sizes, :image_url, :stock)
            """,
            data,
        )
        row = connection.execute(
            "SELECT * FROM products WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return row_to_dict(row)


def update_product(product_id: int, data: dict) -> dict | None:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE products
            SET name = :name,
                brand = :brand,
                description = :description,
                price = :price,
                sizes = :sizes,
                image_url = :image_url,
                stock = :stock
            WHERE id = :id
            """,
            {**data, "id": product_id},
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
    return row_to_dict(row)


def delete_product(product_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM products WHERE id = ?",
            (product_id,),
        )
    return cursor.rowcount > 0


class CartError(ValueError):
    """The bag cannot be checked out as submitted."""


def _ensure_orders_columns(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(orders)")}
    if "stripe_session_id" not in columns:
        connection.execute("ALTER TABLE orders ADD COLUMN stripe_session_id TEXT")
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS orders_stripe_session_id
        ON orders(stripe_session_id)
        WHERE stripe_session_id IS NOT NULL
        """
    )


def price_cart(lines: list[dict]) -> list[dict]:
    """Price bag lines from the catalog. Client prices are ignored."""
    merged: dict[tuple[int, str], int] = {}
    for line in lines:
        product_id = int(line["product_id"])
        size = str(line["size"]).strip()
        quantity = int(line["quantity"])
        if quantity < 1:
            raise CartError("Quantity must be at least 1.")
        if not size:
            raise CartError("Choose a size.")
        key = (product_id, size)
        merged[key] = merged.get(key, 0) + quantity

    wanted: dict[int, int] = {}
    for (product_id, _size), quantity in merged.items():
        wanted[product_id] = wanted.get(product_id, 0) + quantity

    priced: list[dict] = []
    with get_connection() as connection:
        products: dict[int, sqlite3.Row] = {}
        for product_id, quantity in wanted.items():
            row = connection.execute(
                "SELECT * FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
            if row is None:
                raise CartError("A pair in your bag is no longer on the floor.")
            if row["stock"] < quantity:
                if row["stock"] <= 0:
                    raise CartError(f"{row['name']} is sold out.")
                raise CartError(f"{row['name']} has {row['stock']} in stock.")
            products[product_id] = row

        for (product_id, size), quantity in merged.items():
            row = products[product_id]
            sizes = [part.strip() for part in row["sizes"].split(",") if part.strip()]
            if sizes and size not in sizes:
                raise CartError(f"{row['name']} is not offered in size {size}.")
            unit_amount = int(round(float(row["price"]) * 100))
            if unit_amount < 1:
                raise CartError(f"{row['name']} does not have a price Stripe can charge.")
            priced.append(
                {
                    "product_id": product_id,
                    "name": row["name"],
                    "size": size,
                    "quantity": quantity,
                    "unit_amount": unit_amount,
                }
            )
    return priced


def fulfill_paid_order(
    *,
    stripe_session_id: str,
    customer_name: str,
    customer_email: str,
    lines: list[dict],
    total: float,
) -> bool:
    """Save a paid Stripe session and decrement stock. False if already saved."""
    session_id = stripe_session_id.strip()
    if not session_id:
        raise ValueError("missing stripe session")
    name = customer_name.strip() or "Customer"
    email = customer_email.strip() or "unknown"

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT 1 FROM orders WHERE stripe_session_id = ?",
            (session_id,),
        ).fetchone()
        if existing:
            return False

        parts: list[str] = []
        decrements: list[tuple[int, int]] = []
        for line in lines:
            product_id = int(line["product_id"])
            size = str(line["size"]).strip() or "—"
            quantity = int(line["quantity"])
            if quantity < 1:
                continue
            row = connection.execute(
                "SELECT name FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
            label = row["name"] if row else f"Product {product_id}"
            text = f"{label} · size {size}"
            if quantity > 1:
                text += f" × {quantity}"
            parts.append(text)
            if row:
                decrements.append((quantity, product_id))

        try:
            connection.execute(
                """
                INSERT INTO orders
                    (customer_name, customer_email, items, total, status, stripe_session_id)
                VALUES
                    (?, ?, ?, ?, 'Paid', ?)
                """,
                (name, email, ", ".join(parts) or "Paid in Stripe", round(float(total), 2), session_id),
            )
        except sqlite3.IntegrityError:
            return False

        for quantity, product_id in decrements:
            connection.execute(
                "UPDATE products SET stock = MAX(stock - ?, 0) WHERE id = ?",
                (quantity, product_id),
            )
    return True


def order_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "customer_name": row["customer_name"],
        "customer_email": row["customer_email"],
        "items": row["items"],
        "total": row["total"],
        "status": row["status"],
        "created_at": row["created_at"],
    }


def list_orders() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM orders ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [order_to_dict(row) for row in rows]


def update_order_status(order_id: int, status: str) -> dict | None:
    if status not in ORDER_STATUSES:
        raise ValueError("unsupported order status")
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()
    return order_to_dict(row)
