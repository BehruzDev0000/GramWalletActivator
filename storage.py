import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from locales import DEFAULT_LANG, normalize_lang


@dataclass
class ActivationOrder:
    id: int
    requester_tg_id: int
    target_identifier: str
    memo: str
    payment_method: str
    expected_ton: float
    expected_stars: int
    payout_ton: float
    status: str
    payment_tx_hash: str | None
    dest_gram_address: str | None
    payout_tx_hash: str | None
    error_message: str | None
    created_at: int
    updated_at: int


class OrderStore:
    """SQLite persistence for user languages, activation orders, and replay-safe payouts."""

    def __init__(self, db_path: str | Path = "orders.db") -> None:
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                lang TEXT NOT NULL DEFAULT 'en',
                updated_at INTEGER NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requester_tg_id INTEGER NOT NULL,
                target_identifier TEXT NOT NULL,
                memo TEXT NOT NULL UNIQUE,
                payment_method TEXT NOT NULL DEFAULT 'ton',
                expected_ton REAL NOT NULL,
                expected_stars INTEGER NOT NULL DEFAULT 0,
                payout_ton REAL NOT NULL,
                status TEXT NOT NULL,
                payment_tx_hash TEXT UNIQUE,
                dest_gram_address TEXT,
                payout_tx_hash TEXT,
                error_message TEXT,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            )
            """
        )
        existing_cols = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "payment_method" not in existing_cols:
            self.conn.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT NOT NULL DEFAULT 'ton'")
        if "expected_stars" not in existing_cols:
            self.conn.execute("ALTER TABLE orders ADD COLUMN expected_stars INTEGER NOT NULL DEFAULT 0")
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def get_user_lang(self, user_id: int) -> str:
        row = self.conn.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            return DEFAULT_LANG
        return normalize_lang(row["lang"])

    def set_user_lang(self, user_id: int, lang: str) -> str:
        code = normalize_lang(lang)
        now = int(time.time())
        self.conn.execute(
            """
            INSERT INTO users (user_id, lang, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET lang = excluded.lang, updated_at = excluded.updated_at
            """,
            (user_id, code, now),
        )
        self.conn.commit()
        return code

    @staticmethod
    def _to_order(row: sqlite3.Row | None) -> ActivationOrder | None:
        if row is None:
            return None
        return ActivationOrder(**dict(row))

    def create_order(
        self,
        requester_tg_id: int,
        target_identifier: str,
        memo: str,
        expected_ton: float,
        payout_ton: float,
        dest_gram_address: str | None = None,
        payment_method: str = "ton",
        expected_stars: int = 0,
    ) -> ActivationOrder:
        now = int(time.time())
        cur = self.conn.execute(
            """
            INSERT INTO orders (
                requester_tg_id, target_identifier, memo, payment_method,
                expected_ton, expected_stars, payout_ton,
                status, dest_gram_address, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (
                requester_tg_id,
                target_identifier,
                memo,
                payment_method,
                expected_ton,
                expected_stars,
                payout_ton,
                dest_gram_address,
                now,
                now,
            ),
        )
        self.conn.commit()
        order = self.get_order(cur.lastrowid)
        assert order is not None
        return order

    def get_order(self, order_id: int) -> ActivationOrder | None:
        row = self.conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._to_order(row)

    def list_pending_orders(self, payment_method: str | None = None) -> list[ActivationOrder]:
        if payment_method is not None:
            rows = self.conn.execute(
                "SELECT * FROM orders WHERE status = 'pending' AND payment_method = ? ORDER BY id ASC",
                (payment_method,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM orders WHERE status = 'pending' ORDER BY id ASC"
            ).fetchall()
        return [ActivationOrder(**dict(r)) for r in rows]

    def list_user_orders(self, requester_tg_id: int, limit: int = 5) -> list[ActivationOrder]:
        rows = self.conn.execute(
            "SELECT * FROM orders WHERE requester_tg_id = ? ORDER BY id DESC LIMIT ?",
            (requester_tg_id, limit),
        ).fetchall()
        return [ActivationOrder(**dict(r)) for r in rows]

    def is_tx_used(self, payment_tx_hash: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM orders WHERE payment_tx_hash = ? LIMIT 1",
            (payment_tx_hash,),
        ).fetchone()
        return row is not None

    def claim_order_for_payout(self, order_id: int, payment_tx_hash: str) -> bool:
        """Atomically claim a pending order for payout, rejecting duplicate payment IDs."""
        now = int(time.time())
        try:
            cur = self.conn.execute(
                """
                UPDATE orders
                SET status = 'processing', payment_tx_hash = ?, updated_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (payment_tx_hash, now, order_id),
            )
            self.conn.commit()
            return cur.rowcount == 1
        except sqlite3.IntegrityError:
            self.conn.rollback()
            return False

    def mark_sent(self, order_id: int, dest_gram_address: str, payout_tx_hash: str) -> None:
        now = int(time.time())
        self.conn.execute(
            """
            UPDATE orders
            SET status = 'sent', dest_gram_address = ?, payout_tx_hash = ?, error_message = NULL, updated_at = ?
            WHERE id = ?
            """,
            (dest_gram_address, payout_tx_hash, now, order_id),
        )
        self.conn.commit()

    def mark_failed(self, order_id: int, error_message: str) -> None:
        now = int(time.time())
        self.conn.execute(
            """
            UPDATE orders
            SET status = 'failed', error_message = ?, updated_at = ?
            WHERE id = ?
            """,
            (error_message, now, order_id),
        )
        self.conn.commit()
