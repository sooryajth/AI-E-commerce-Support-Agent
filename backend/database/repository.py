"""Parameterized persistence operations with session ownership checks."""

import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from backend.config import session_ttl_hours
from backend.database.models import connect
from backend.database.seed import hash_pin, verify_pin
from backend.refund_rules import POLICY_VERSION, evaluate_refund


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Repository:
    def __init__(self, path: Path):
        self.path = path

    def authenticate_customer(
        self, customer_id: str | None, name: str | None, pin: str
    ) -> tuple[dict | None, bool]:
        with connect(self.path) as connection:
            if customer_id:
                row = connection.execute(
                    "SELECT customer_id, name, demo_pin_hash FROM customers WHERE customer_id = ?",
                    (customer_id.strip().upper(),),
                ).fetchone()
                rows = [row] if row else []
            elif name:
                rows = connection.execute(
                    "SELECT customer_id, name, demo_pin_hash FROM customers WHERE lower(name) = lower(?)",
                    (name.strip(),),
                ).fetchall()
            else:
                return None, False
            if len(rows) != 1:
                return None, len(rows) > 1
            customer = rows[0]
            if not verify_pin(pin, customer["demo_pin_hash"]):
                return None, False
            if ":" not in customer["demo_pin_hash"]:
                connection.execute(
                    "UPDATE customers SET demo_pin_hash = ? WHERE customer_id = ?",
                    (hash_pin(pin), customer["customer_id"]),
                )
            return {"customer_id": customer["customer_id"], "name": customer["name"]}, False

    def create_session(self, customer_id: str) -> dict:
        session_id = secrets.token_urlsafe(32)
        now = utc_now()
        expires = now + timedelta(hours=session_ttl_hours())
        with connect(self.path) as connection:
            connection.execute(
                "INSERT INTO sessions(session_id, customer_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (session_id, customer_id, now.isoformat(), expires.isoformat()),
            )
        return {"session_id": session_id, "customer_id": customer_id, "expires_at": expires}

    def get_session(self, session_id: str) -> dict | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT s.session_id, s.customer_id, s.expires_at, c.name
                   FROM sessions s JOIN customers c USING(customer_id) WHERE s.session_id = ?""",
                (session_id,),
            ).fetchone()
        if not row or datetime.fromisoformat(row["expires_at"]) <= utc_now():
            return None
        return dict(row)

    def get_order(self, session_id: str, order_id: str) -> dict | None:
        session = self.get_session(session_id)
        if not session:
            return None
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT order_id, status, ordered_at, delivered_at, estimated_delivery, tracking_ref
                   FROM orders WHERE order_id = ? AND customer_id = ?""",
                (order_id.strip().upper(), session["customer_id"]),
            ).fetchone()
        return dict(row) if row else None

    def save_recent_orders(self, session_id: str, orders: list[dict]) -> None:
        order_ids = [order["order_id"] for order in orders]
        with connect(self.path) as connection:
            connection.execute(
                """INSERT INTO session_order_context
                   (session_id, last_order_id, recent_order_ids, updated_at)
                   VALUES (?, NULL, ?, ?)
                   ON CONFLICT(session_id) DO UPDATE SET
                       recent_order_ids = excluded.recent_order_ids,
                       updated_at = excluded.updated_at""",
                (session_id, json.dumps(order_ids), utc_now().isoformat()),
            )

    def remember_order(self, session_id: str, order_id: str) -> None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT recent_order_ids FROM session_order_context
                   WHERE session_id = ?""",
                (session_id,),
            ).fetchone()
            recent = json.loads(row["recent_order_ids"]) if row else []
            if order_id not in recent:
                recent.insert(0, order_id)
            connection.execute(
                """INSERT INTO session_order_context
                   (session_id, last_order_id, recent_order_ids, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(session_id) DO UPDATE SET
                       last_order_id = excluded.last_order_id,
                       recent_order_ids = excluded.recent_order_ids,
                       updated_at = excluded.updated_at""",
                (
                    session_id,
                    order_id,
                    json.dumps(recent[:10]),
                    utc_now().isoformat(),
                ),
            )

    def get_recent_order_ids(self, session_id: str) -> list[str]:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT recent_order_ids FROM session_order_context
                   WHERE session_id = ?""",
                (session_id,),
            ).fetchone()
            if row:
                return json.loads(row["recent_order_ids"])
            history = connection.execute(
                """SELECT source_refs FROM conversations
                   WHERE session_id = ? AND role = 'assistant' AND intent = 'track_order'
                   ORDER BY message_id DESC LIMIT 1""",
                (session_id,),
            ).fetchone()
        if not history:
            return []
        return [
            source["reference"]
            for source in json.loads(history["source_refs"])
            if source.get("type") == "database"
            and isinstance(source.get("reference"), str)
        ]

    def get_last_order_id(self, session_id: str) -> str | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT last_order_id FROM session_order_context
                   WHERE session_id = ?""",
                (session_id,),
            ).fetchone()
            if row and row["last_order_id"]:
                return row["last_order_id"]
            messages = connection.execute(
                """SELECT content FROM conversations
                   WHERE session_id = ? AND role = 'user'
                   ORDER BY message_id DESC LIMIT 20""",
                (session_id,),
            ).fetchall()
        recent_order_ids = set(self.get_recent_order_ids(session_id))
        for message in messages:
            import re

            match = re.search(r"\bORD-\d{4,}\b", message["content"], re.IGNORECASE)
            if match:
                order_id = match.group(0).upper()
                if order_id in recent_order_ids and self.get_order(session_id, order_id):
                    return order_id
        return None

    def list_orders(self, session_id: str, limit: int = 5) -> list[dict]:
        session = self.get_session(session_id)
        if not session:
            return []
        with connect(self.path) as connection:
            rows = connection.execute(
                """SELECT order_id, status, ordered_at, estimated_delivery FROM orders
                   WHERE customer_id = ? ORDER BY ordered_at DESC LIMIT ?""",
                (session["customer_id"], min(max(limit, 1), 10)),
            ).fetchall()
        return [dict(row) for row in rows]

    def find_products(self, query: str) -> list[dict]:
        import re

        normalized = re.sub(r"[^a-z0-9]+", " ", query.lower()).strip()
        if not normalized:
            return []
        with connect(self.path) as connection:
            rows = connection.execute(
                "SELECT sku, name, variant, stock_qty, active FROM products ORDER BY sku"
            ).fetchall()
        query_terms = set(normalized.split())
        ranked = []
        for row in rows:
            product = dict(row)
            sku = re.sub(r"[^a-z0-9]+", " ", product["sku"].lower()).strip()
            name = re.sub(
                r"[^a-z0-9]+",
                " ",
                f'{product["name"]} {product["variant"]}'.lower(),
            ).strip()
            product_terms = set(f"{sku} {name}".split())
            score = 2 * len(query_terms & set(sku.split())) + len(query_terms & product_terms)
            if normalized in sku or normalized in name or (
                len(query_terms) > 1 and query_terms.issubset(product_terms)
            ):
                ranked.append((score, product))
        ranked.sort(key=lambda result: result[0], reverse=True)
        return [product for _, product in ranked[:10]]

    def refund_context(self, session_id: str, order_id: str, item_id: str | None = None) -> dict | None:
        session = self.get_session(session_id)
        if not session:
            return None
        with connect(self.path) as connection:
            sql = """SELECT o.order_id, o.status, o.delivered_at, oi.item_id,
                            oi.quantity, oi.refundable_qty, oi.unit_price_minor,
                            p.name, p.variant, p.category, p.currency
                     FROM orders o JOIN order_items oi USING(order_id)
                     JOIN products p USING(product_id)
                     WHERE o.order_id = ? AND o.customer_id = ?"""
            params: tuple = (order_id.strip().upper(), session["customer_id"])
            if item_id:
                sql += " AND oi.item_id = ?"
                params += (item_id.strip().upper(),)
            rows = connection.execute(sql, params).fetchall()
        if len(rows) != 1:
            return None
        result = dict(rows[0])
        result["policy_version"] = POLICY_VERSION
        result["amount_minor"] = result["unit_price_minor"]
        return result

    def create_pending_refund(self, session_id: str, context: dict, reason: str) -> dict:
        action_id = str(uuid4())
        now = utc_now()
        expires = now + timedelta(minutes=15)
        payload = {
            "item_id": context["item_id"],
            "order_id": context["order_id"],
            "quantity": 1,
            "amount_minor": context["amount_minor"],
            "currency": context["currency"],
            "item": f'{context["name"]} ({context["variant"]})',
            "reason": reason[:300],
            "policy_version": POLICY_VERSION,
        }
        with connect(self.path) as connection:
            connection.execute(
                """INSERT INTO pending_actions(action_id, session_id, payload, status, expires_at, created_at)
                   VALUES (?, ?, ?, 'PENDING', ?, ?)""",
                (action_id, session_id, json.dumps(payload), expires.isoformat(), now.isoformat()),
            )
        return {"action_id": action_id, **payload, "expires_at": expires}

    def get_pending_action(self, session_id: str, action_id: str) -> dict | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT action_id, payload, status, expires_at FROM pending_actions
                   WHERE action_id = ? AND session_id = ?""",
                (action_id, session_id),
            ).fetchone()
        if not row:
            return None
        action = dict(row)
        action["payload"] = json.loads(action["payload"])
        return action

    def get_active_pending_action(self, session_id: str) -> dict | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT action_id, payload, status, expires_at FROM pending_actions
                   WHERE session_id = ? AND status = 'PENDING'
                   ORDER BY created_at DESC LIMIT 1""",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        if datetime.fromisoformat(row["expires_at"]) <= utc_now():
            with connect(self.path) as connection:
                connection.execute(
                    """UPDATE pending_actions SET status = 'EXPIRED'
                       WHERE action_id = ? AND status = 'PENDING'""",
                    (row["action_id"],),
                )
            return None
        return {
            "action_id": row["action_id"],
            **json.loads(row["payload"]),
            "expires_at": datetime.fromisoformat(row["expires_at"]),
        }

    def cancel_pending_action(self, session_id: str, action_id: str) -> bool:
        with connect(self.path) as connection:
            result = connection.execute(
                """UPDATE pending_actions SET status = 'CANCELLED'
                   WHERE action_id = ? AND session_id = ? AND status = 'PENDING'""",
                (action_id, session_id),
            )
        return result.rowcount == 1

    def get_refund_followup_context(self, session_id: str) -> dict | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT pending_intent, awaiting, order_id, item_id, reason
                   FROM conversation_context
                   WHERE session_id = ? AND pending_intent = 'refund_request'""",
                (session_id,),
            ).fetchone()
        return dict(row) if row else None

    def save_refund_followup_context(
        self, session_id: str, awaiting: str, entities: dict
    ) -> None:
        with connect(self.path) as connection:
            connection.execute(
                """INSERT INTO conversation_context
                   (session_id, pending_intent, awaiting, order_id, item_id, reason, updated_at)
                   VALUES (?, 'refund_request', ?, ?, ?, ?, ?)
                   ON CONFLICT(session_id) DO UPDATE SET
                       pending_intent = excluded.pending_intent,
                       awaiting = excluded.awaiting,
                       order_id = excluded.order_id,
                       item_id = excluded.item_id,
                       reason = excluded.reason,
                       updated_at = excluded.updated_at""",
                (
                    session_id,
                    awaiting,
                    entities.get("order_id"),
                    entities.get("item_id"),
                    entities.get("reason"),
                    utc_now().isoformat(),
                ),
            )

    def clear_refund_followup_context(self, session_id: str) -> None:
        with connect(self.path) as connection:
            connection.execute(
                "DELETE FROM conversation_context WHERE session_id = ?",
                (session_id,),
            )

    def confirm_refund(self, session_id: str, action_id: str) -> dict:
        with connect(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """SELECT pa.payload, pa.status, pa.expires_at, s.customer_id
                       FROM pending_actions pa JOIN sessions s USING(session_id)
                       WHERE pa.action_id = ? AND pa.session_id = ?""",
                    (action_id, session_id),
                ).fetchone()
                if not row:
                    connection.rollback()
                    return {"status": "NOT_FOUND"}
                if row["status"] == "CONFIRMED":
                    payload = json.loads(row["payload"])
                    refund = connection.execute(
                        "SELECT refund_id FROM refund_requests WHERE idempotency_key = ?",
                        (action_id,),
                    ).fetchone()
                    connection.commit()
                    return {"status": "CONFIRMED", "refund_id": refund["refund_id"] if refund else None}
                if row["status"] != "PENDING":
                    connection.rollback()
                    return {"status": row["status"]}
                if datetime.fromisoformat(row["expires_at"]) <= utc_now():
                    connection.execute(
                        "UPDATE pending_actions SET status = 'EXPIRED' WHERE action_id = ?",
                        (action_id,),
                    )
                    connection.commit()
                    return {"status": "EXPIRED"}
                payload = json.loads(row["payload"])
                context_row = connection.execute(
                    """SELECT o.status, o.delivered_at, oi.refundable_qty, p.category
                       FROM orders o JOIN order_items oi USING(order_id)
                       JOIN products p USING(product_id)
                       WHERE o.order_id = ? AND oi.item_id = ? AND o.customer_id = ?""",
                    (payload["order_id"], payload["item_id"], row["customer_id"]),
                ).fetchone()
                if not context_row:
                    connection.rollback()
                    return {"status": "INELIGIBLE"}
                result = evaluate_refund({**dict(context_row), "policy_version": payload["policy_version"]})
                if not result["eligible"]:
                    connection.execute(
                        "UPDATE pending_actions SET status = 'CANCELLED' WHERE action_id = ?",
                        (action_id,),
                    )
                    connection.commit()
                    return {"status": "INELIGIBLE"}
                if context_row["refundable_qty"] < payload["quantity"]:
                    connection.rollback()
                    return {"status": "INELIGIBLE"}
                refund_id = f"REF-{secrets.token_hex(5).upper()}"
                created_at = utc_now().isoformat()
                connection.execute(
                    """INSERT INTO refund_requests
                       (refund_id, item_id, customer_id, quantity, amount_minor, reason,
                        status, policy_version, idempotency_key, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, 'REQUESTED', ?, ?, ?)""",
                    (
                        refund_id,
                        payload["item_id"],
                        row["customer_id"],
                        payload["quantity"],
                        payload["amount_minor"],
                        payload["reason"],
                        payload["policy_version"],
                        action_id,
                        created_at,
                    ),
                )
                connection.execute(
                    """UPDATE order_items SET refundable_qty = refundable_qty - ?
                       WHERE item_id = ?""",
                    (payload["quantity"], payload["item_id"]),
                )
                connection.execute(
                    "UPDATE pending_actions SET status = 'CONFIRMED' WHERE action_id = ?",
                    (action_id,),
                )
                connection.commit()
                return {"status": "CONFIRMED", "refund_id": refund_id}
            except sqlite3.IntegrityError:
                connection.rollback()
                refund = connection.execute(
                    "SELECT refund_id FROM refund_requests WHERE idempotency_key = ?",
                    (action_id,),
                ).fetchone()
                if refund:
                    return {"status": "CONFIRMED", "refund_id": refund["refund_id"]}
                raise

    def save_message(
        self, session_id: str, role: str, content: str, intent: str | None = None, sources: list | None = None
    ) -> None:
        with connect(self.path) as connection:
            connection.execute(
                """INSERT INTO conversations(session_id, role, content, intent, source_refs, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    role,
                    content,
                    intent,
                    json.dumps(sources or []),
                    utc_now().isoformat(),
                ),
            )

    def get_history(self, session_id: str, limit: int = 100) -> list[dict]:
        with connect(self.path) as connection:
            rows = connection.execute(
                """SELECT role, content, intent, source_refs, created_at FROM conversations
                   WHERE session_id = ? ORDER BY message_id DESC LIMIT ?""",
                (session_id, min(max(limit, 1), 500)),
            ).fetchall()
        return [
            {
                "role": row["role"],
                "content": row["content"],
                "intent": row["intent"],
                "source_refs": json.loads(row["source_refs"]),
                "created_at": row["created_at"],
            }
            for row in reversed(rows)
        ]

    def get_latest_assistant_message(
        self, session_id: str, intent: str | None = None
    ) -> dict | None:
        with connect(self.path) as connection:
            if intent:
                row = connection.execute(
                    """SELECT content, intent, source_refs FROM conversations
                       WHERE session_id = ? AND role = 'assistant' AND intent = ?
                       ORDER BY message_id DESC LIMIT 1""",
                    (session_id, intent),
                ).fetchone()
            else:
                row = connection.execute(
                    """SELECT content, intent, source_refs FROM conversations
                       WHERE session_id = ? AND role = 'assistant'
                       ORDER BY message_id DESC LIMIT 1""",
                    (session_id,),
                ).fetchone()
        if not row:
            return None
        return {
            "content": row["content"],
            "intent": row["intent"],
            "source_refs": json.loads(row["source_refs"]),
        }

    def get_latest_supported_assistant_message(self, session_id: str) -> dict | None:
        with connect(self.path) as connection:
            row = connection.execute(
                """SELECT content, intent, source_refs FROM conversations
                   WHERE session_id = ? AND role = 'assistant'
                     AND intent IN (
                         'track_order', 'product_availability', 'return_policy', 'refund_request'
                     )
                   ORDER BY message_id DESC LIMIT 1""",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "content": row["content"],
            "intent": row["intent"],
            "source_refs": json.loads(row["source_refs"]),
        }
