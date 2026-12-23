# Demo Store Policy Exceptions

**Version:** demo-v1  
**Status:** Fictional policy for local demonstration only

## Missing or conflicting evidence

When a policy version, order record, delivery date, customer ownership or item quantity is missing or contradictory, the assistant must say that it cannot verify the answer. It must not create or confirm a refund request from incomplete evidence.

## Product exclusions

Digital goods are excluded from returns in this demo. No other category exclusions are configured. Policy text and the structured rules in `backend/refund_rules.py` must use the same `demo-v1` version.

## Escalation limitation

Human-support tickets are outside the MVP. The assistant should explain the limitation rather than claim that a ticket was submitted.
