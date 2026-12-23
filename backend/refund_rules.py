"""Deterministic, fail-closed refund eligibility rules."""

from datetime import datetime, timezone
import json
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parents[1] / "data" / "policies" / "refund_rules.json"
RULES = json.loads(RULES_PATH.read_text(encoding="utf-8"))
POLICY_VERSION = RULES["version"]
RETURN_WINDOW_DAYS = RULES["return_window_days"]
EXCLUDED_CATEGORIES = set(RULES["excluded_categories"])


def evaluate_refund(context: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if context.get("policy_version") != POLICY_VERSION:
        return {"eligible": False, "reason": "The policy version could not be verified."}
    if context.get("status") not in RULES["allowed_order_statuses"] or not context.get("delivered_at"):
        return {"eligible": False, "reason": "Only delivered orders can be considered."}
    if context.get("category") in EXCLUDED_CATEGORIES:
        return {"eligible": False, "reason": "This product category is excluded from returns."}
    if context.get("refundable_qty", 0) < 1:
        return {"eligible": False, "reason": "No refundable quantity remains for this item."}
    try:
        delivered = datetime.fromisoformat(context["delivered_at"])
        if delivered.tzinfo is None:
            delivered = delivered.replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return {"eligible": False, "reason": "The delivery date could not be verified."}
    age = (now - delivered.astimezone(timezone.utc)).total_seconds()
    if age < 0:
        return {"eligible": False, "reason": "The delivery date could not be verified."}
    if age > RETURN_WINDOW_DAYS * 24 * 60 * 60:
        return {"eligible": False, "reason": "The 14-day return window has passed."}
    if context.get("policy_conflict"):
        return {"eligible": False, "reason": "The applicable policy could not be verified."}
    return {"eligible": True, "reason": "Delivered within 14 days; one unit remains refundable."}
