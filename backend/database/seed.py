"""Create deterministic fictional demo data."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.database.models import connect, initialize_database
from backend.config import database_path

DEMO_PIN = "1234"


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, 120_000
    )
    return f"{salt.hex()}:{digest.hex()}"


def verify_pin(pin: str, stored_hash: str) -> bool:
    try:
        if ":" in stored_hash:
            salt_hex, digest_hex = stored_hash.split(":", maxsplit=1)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 120_000)
        else:
            expected = bytes.fromhex(stored_hash)
            actual = hashlib.pbkdf2_hmac(
                "sha256",
                ("demo-store-v1:" + pin).encode("utf-8"),
                b"local-demo-pin",
                120_000,
            )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def seed_database(path: Path) -> None:
    initialize_database(path)
    now = datetime.now(timezone.utc)
    with connect(path) as connection:
        customer_count = connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        if customer_count:
            return
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO customers(customer_id, name, demo_pin_hash) VALUES (?, ?, ?)",
            [
                (f"CUST-{index:04d}", f"Demo Customer {index:02d}", hash_pin(DEMO_PIN))
                for index in range(1, 21)
            ],
        )
        catalog = [
            ("TSHIRT-BLK-S", "Classic T-Shirt", "Black / Small", "apparel", 2499, 18),
            ("TSHIRT-BLK-M", "Classic T-Shirt", "Black / Medium", "apparel", 2499, 0),
            ("TSHIRT-WHT-M", "Classic T-Shirt", "White / Medium", "apparel", 2499, 7),
            ("MUG-CER-WHT", "Ceramic Mug", "White / 12 oz", "home", 1299, 12),
            ("BAG-CAN-NAT", "Canvas Tote Bag", "Natural", "accessory", 1599, 4),
            ("HEADPHONES-WL", "Wireless Headphones", "Black", "electronics", 7999, 3),
            ("SOCKS-WOOL-M", "Wool Socks", "Grey / Medium", "apparel", 1899, 0),
            ("BOOK-COOK-01", "Everyday Cookbook", "Paperback", "digital_goods", 2299, 11),
            ("BOTTLE-STEEL", "Steel Water Bottle", "Blue / 750 ml", "accessory", 2799, 9),
            ("LAMP-DESK-01", "Desk Lamp", "White", "home", 4599, 2),
        ]
        catalog.extend(
            (
                f"DEMO-GOOD-{index:03d}",
                f"Demo Accessory {index:02d}",
                "Standard",
                "accessory",
                999 + index * 25,
                index % 8,
            )
            for index in range(1, 41)
        )
        connection.executemany(
            """INSERT INTO products
               (product_id, sku, name, variant, category, price_minor, currency, stock_qty, active)
               VALUES (?, ?, ?, ?, ?, ?, 'USD', ?, 1)""",
            [
                (f"PROD-{index:04d}", sku, name, variant, category, price, stock)
                for index, (sku, name, variant, category, price, stock) in enumerate(catalog, 1)
            ],
        )
        products = connection.execute(
            "SELECT product_id, price_minor FROM products ORDER BY product_id"
        ).fetchall()
        statuses = ("DELIVERED", "SHIPPED", "PROCESSING", "DELIVERED", "CANCELLED")
        for index in range(1, 101):
            customer_number = ((index - 1) % 20) + 1
            age_days = 4 if index == 1 else 2 + (index % 45)
            ordered_at = now - timedelta(days=age_days + 3)
            status = statuses[(index - 1) % len(statuses)]
            delivered_at = (
                (now - timedelta(days=age_days)).isoformat() if status == "DELIVERED" else None
            )
            estimated = (
                (now + timedelta(days=3)).date().isoformat()
                if status in ("PROCESSING", "SHIPPED")
                else None
            )
            connection.execute(
                """INSERT INTO orders
                   (order_id, customer_id, status, ordered_at, delivered_at, estimated_delivery, tracking_ref)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    f"ORD-{1000 + index}",
                    f"CUST-{customer_number:04d}",
                    status,
                    ordered_at.isoformat(),
                    delivered_at,
                    estimated,
                    f"TRK-{900000 + index}" if status in ("SHIPPED", "DELIVERED") else None,
                ),
            )
            product = products[(index - 1) % len(products)]
            refundable_qty = 1 if status == "DELIVERED" else 0
            connection.execute(
                """INSERT INTO order_items
                   (item_id, order_id, product_id, quantity, unit_price_minor, refundable_qty)
                   VALUES (?, ?, ?, 1, ?, ?)""",
                (
                    f"ITEM-{index:04d}",
                    f"ORD-{1000 + index}",
                    product["product_id"],
                    product["price_minor"],
                    refundable_qty,
                ),
            )
        connection.commit()


if __name__ == "__main__":
    seed_database(database_path())
    print(f"Seeded local demo database at {database_path()}")
