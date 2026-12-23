"""Individual support workflow node implementations."""

import re

from backend.agent.prompts import (
    IntentClassifier,
    IntentExtraction,
    classify_locally,
    extract_refund_reason,
)
from backend.database.repository import Repository
from backend.refund_rules import evaluate_refund


def classify_intent(
    state: dict, classifier: IntentClassifier, repository: Repository
) -> dict:
    message = state["user_message"]
    explanation_kind = None
    if re.fullmatch(r"\s*(?:why|why not|how come)\s*[?.!]*\s*", message, re.IGNORECASE):
        explanation_kind = "why"
    elif re.search(
        r"\b(?:explain more|can you explain|can explain more|what does that mean|what does this mean)\b",
        message,
        re.IGNORECASE,
    ):
        explanation_kind = "more"
    elif re.search(
        r"\b(?:so nothing can (?:(?:i|we)\s+)?do|what can (?:(?:i|we)\s+)?do now|anything (?:else )?i can do|is there anything i can do)\b",
        message,
        re.IGNORECASE,
    ):
        explanation_kind = "next_step"

    if explanation_kind:
        latest = repository.get_latest_assistant_message(state["session_id"])
        previous_refund = repository.get_latest_assistant_message(
            state["session_id"], "refund_request"
        )
        latest_is_refund_denial = bool(
            latest
            and latest["intent"] == "refund_request"
            and "refund request not eligible:" in latest["content"].lower()
        )
        latest_continues_denial = bool(
            latest
            and latest["intent"] == "clarification"
            and (
                "marked ineligible because" in latest["content"].lower()
                or "database shows zero units remain eligible" in latest["content"].lower()
                or "order record shows that zero units remain eligible" in latest["content"].lower()
                or "demo cannot create another refund request" in latest["content"].lower()
            )
        )
        if (
            previous_refund
            and "refund request not eligible:" in previous_refund["content"].lower()
            and (latest_is_refund_denial or latest_continues_denial)
        ):
            reason = previous_refund["content"].split(":", maxsplit=1)[1].strip()
            return {
                "intent": "clarification",
                "entities": {
                    "contextual_explanation": reason,
                    "contextual_sources": previous_refund["source_refs"],
                    "explanation_kind": explanation_kind,
                },
            }
        anchor = None
        if latest and latest["intent"] in (
            "track_order",
            "product_availability",
            "return_policy",
            "refund_request",
        ):
            anchor = latest
        elif (
            latest
            and latest["intent"] == "clarification"
            and latest["source_refs"]
        ):
            anchor = repository.get_latest_supported_assistant_message(
                state["session_id"]
            )
        if anchor:
            return {
                "intent": "clarification",
                "entities": {
                    "followup_kind": explanation_kind,
                    "followup_intent": anchor["intent"],
                    "followup_answer": anchor["content"],
                    "followup_sources": anchor["source_refs"],
                },
            }

    extraction = classifier.classify(message)
    local_extraction = classify_locally(message)
    explanatory_query = bool(
        re.search(
            r"\b(?:what (?:is|are|does|do)|why(?:\s+(?:is|are|does|do|was|were|did))?|"
            r"explain|meaning of|tell me about|how does .+ work|how do .+ work)\b",
            message,
            re.IGNORECASE,
        )
    )
    if explanatory_query and local_extraction.intent == "unsupported":
        extraction = local_extraction
    elif (
        extraction.intent in ("unsupported", "clarification")
        and local_extraction.intent == "refund_request"
    ):
        extraction = local_extraction
    context = repository.get_refund_followup_context(state["session_id"])
    order_match = re.fullmatch(r"\s*(ORD-\d{4,})\s*[.!?]?\s*", message, re.IGNORECASE)
    item_match = re.fullmatch(r"\s*(ITEM-\d{4,})\s*[.!?]?\s*", message, re.IGNORECASE)
    says_order_was_given = bool(
        re.search(r"\b(?:already\s+)?(?:gave|given|sent|shared|mentioned)\s+(?:you\s+)?(?:the\s+)?(?:order\s+)?(?:id|number)\b", message, re.IGNORECASE)
    )

    if context and context["awaiting"] == "order_id" and (order_match or item_match):
        extraction = IntentExtraction(
            intent="refund_request",
            order_id=order_match.group(1).upper() if order_match else context.get("order_id"),
            item_id=item_match.group(1).upper() if item_match else context.get("item_id"),
        )
    elif context and context["awaiting"] == "order_id" and says_order_was_given:
        extraction = IntentExtraction(
            intent="refund_request",
            order_id=repository.get_last_order_id(state["session_id"]),
            item_id=context.get("item_id"),
        )
    elif (
        context
        and context["awaiting"] == "reason"
        and extraction.intent in ("unsupported", "clarification")
    ):
        extraction = IntentExtraction(
            intent="refund_request",
            reason=extract_refund_reason(message),
        )

    if extraction.intent == "refund_request":
        current_order_id = extraction.order_id
        current_item_id = extraction.item_id
        remembered_order = (
            repository.get_last_order_id(state["session_id"])
            if not current_order_id
            else None
        )
        extraction.order_id = (
            current_order_id
            or (context or {}).get("order_id")
            or remembered_order
        )
        extraction.item_id = current_item_id or (context or {}).get("item_id")
        extraction.reason = (
            extract_refund_reason(message)
            or extraction.reason
            or (context or {}).get("reason")
        )
    return {
        "intent": extraction.intent,
        "entities": extraction.model_dump(exclude_none=True),
    }


def track_order(state: dict, repository: Repository) -> dict:
    order_id = state.get("entities", {}).get("order_id")
    if not order_id:
        recent = repository.list_orders(state["session_id"], limit=5)
        if not recent:
            return {"answer": "I couldn't find any recent orders for this account.", "sources": []}
        repository.save_recent_orders(state["session_id"], recent)
        options = ", ".join(f'{order["order_id"]} ({order["status"].lower()})' for order in recent)
        return {
            "answer": f"Which order would you like to track? Your recent orders are: {options}.",
            "sources": [{"type": "database", "reference": order["order_id"]} for order in recent],
        }
    order = repository.get_order(state["session_id"], order_id)
    if not order:
        return {
            "answer": "I couldn't find that order on your account.",
            "sources": [{"type": "database", "reference": order_id}],
        }
    repository.remember_order(state["session_id"], order["order_id"])
    details = [f'Order {order["order_id"]} is {order["status"].lower()}.']
    if order["estimated_delivery"]:
        details.append(f'Estimated delivery: {order["estimated_delivery"]}.')
    elif order["status"] in ("SHIPPED", "PROCESSING"):
        details.append("No estimated delivery date is recorded.")
    if order["tracking_ref"]:
        details.append(f'Tracking reference: {order["tracking_ref"]}.')
    return {
        "answer": " ".join(details),
        "sources": [{"type": "database", "reference": order["order_id"]}],
    }


def check_stock(state: dict, repository: Repository) -> dict:
    query = state.get("entities", {}).get("product_query")
    if not query:
        return {"answer": "Which product or SKU would you like me to check?", "sources": []}
    products = repository.find_products(query)
    if not products:
        return {"answer": f'I could not find a product matching "{query}".', "sources": []}
    if len(products) > 1:
        choices = ", ".join(
            f'{product["name"]} {product["variant"]} (SKU {product["sku"]})'
            for product in products[:5]
        )
        return {
            "answer": f"I found several matches. Which one do you mean: {choices}?",
            "sources": [{"type": "database", "reference": product["sku"]} for product in products[:5]],
        }
    product = products[0]
    available = product["active"] and product["stock_qty"] > 0
    status = f'{product["stock_qty"]} in stock' if available else "unavailable"
    return {
        "answer": f'{product["name"]} {product["variant"]} (SKU {product["sku"]}) is {status}.',
        "sources": [{"type": "database", "reference": product["sku"]}],
    }


def retrieve_policy(state: dict, retriever) -> dict:
    results = retriever.retrieve(state["user_message"], top_k=4)
    if not results:
        return {
            "answer": "I couldn't verify the applicable policy from the available policy documents.",
            "sources": [],
        }
    primary = results[0]
    answer = re.sub(r"(?m)^#{1,6}\s+.*$", "", primary["content"]).strip()
    sources = [
        {
            "type": "policy",
            "reference": primary["source"],
            "title": primary["title"],
            "section": primary["section"],
            "version": primary["version"],
        }
    ]
    return {"answer": answer, "sources": sources}


def evaluate_refund_request(state: dict, repository: Repository, retriever) -> dict:
    entities = state.get("entities", {})
    order_id = entities.get("order_id")
    reason = entities.get("reason")
    if not order_id:
        repository.save_refund_followup_context(
            state["session_id"], "order_id", entities
        )
        return {
            "answer": (
                "I can help start a return. What’s the order ID? For example, ORD-1001. "
                "If you already gave it, say “I already gave you the order ID.”"
            ),
            "sources": [],
        }
    if not reason:
        repository.save_refund_followup_context(
            state["session_id"], "reason", entities
        )
        return {
            "answer": (
                "Thanks. What’s the reason for the return? For example: damaged, "
                "incorrect item, or changed mind."
            ),
            "sources": [],
        }
    evidence = retriever.retrieve("return eligibility window exclusions refund", top_k=4)
    matching_policy = any(item.get("version") == "demo-v1" for item in evidence)
    context = repository.refund_context(
        state["session_id"], order_id, entities.get("item_id")
    )
    if not context:
        repository.save_refund_followup_context(
            state["session_id"], "order_id", entities
        )
        return {
            "answer": (
                f"I couldn't find order {order_id} on your account. "
                "Please check the order ID and send it again."
            ),
            "sources": [{"type": "database", "reference": order_id}],
        }
    decision = evaluate_refund(
        {**context, "policy_conflict": not matching_policy}
    )
    if not decision["eligible"]:
        repository.clear_refund_followup_context(state["session_id"])
        return {
            "answer": f'Refund request not eligible: {decision["reason"]}',
            "sources": [
                {"type": "database", "reference": order_id},
                {
                    "type": "policy",
                    "reference": "return_policy.md",
                    "title": "Demo Store Return Policy",
                    "section": "Standard return window",
                    "version": "demo-v1",
                },
            ],
        }
    pending = repository.create_pending_refund(state["session_id"], context, reason)
    repository.clear_refund_followup_context(state["session_id"])
    amount = f'{context["currency"]} {context["amount_minor"] / 100:.2f}'
    answer = (
        f'Return request for order {order_id} is eligible: {context["name"]} '
        f'({context["variant"]}), amount {amount}. Reason: {reason}. '
        "Confirm or cancel using the buttons; nothing has been submitted yet."
    )
    return {
        "answer": answer,
        "sources": [
            {"type": "database", "reference": order_id},
            {
                "type": "policy",
                "reference": "return_policy.md",
                "title": "Demo Store Return Policy",
                "section": "Standard return window",
                "version": "demo-v1",
            },
        ],
        "pending_action": pending,
    }


def clarify(state: dict, repository: Repository, retriever) -> dict:
    entities = state.get("entities", {})
    explanation = entities.get("contextual_explanation")
    if explanation:
        kind = entities.get("explanation_kind")
        if "no refundable quantity remains" in explanation.lower():
            if kind == "more":
                answer = (
                    "The order record shows that zero units remain eligible for a refund. "
                    "The demo blocks another request when that count is zero, to prevent "
                    "duplicate requests. This only describes the demo's stored data; it "
                    "doesn't determine whether a real store would accept a physical return."
                )
            elif kind == "next_step":
                answer = (
                    "For this item, this demo can't create another refund request because "
                    "the order record shows zero refundable units remain. You can check "
                    "another order. If you think the record is wrong or need a physical "
                    "return, contact the store directly; this demo can't contact support "
                    "or change the store's records."
                )
            else:
                answer = (
                    f"It was marked ineligible because {explanation} "
                    "No new refund request was created."
                )
        elif kind == "more":
            answer = (
                f"The demo checked the order against its return rules and found: {explanation} "
                "No new refund request was created."
            )
        elif kind == "next_step":
            answer = (
                f"For this item, the demo cannot create a request because {explanation} "
                "You can check another order or contact the store directly. This demo "
                "cannot contact support or override store records."
            )
        else:
            answer = (
                f"It was marked ineligible because {explanation} "
                "No new refund request was created."
            )
        return {
            "answer": answer,
            "sources": entities.get("contextual_sources", []),
        }
    followup_intent = entities.get("followup_intent")
    if followup_intent:
        kind = entities["followup_kind"]
        sources = entities.get("followup_sources", [])
        if followup_intent == "track_order":
            order_id = next(
                (
                    source["reference"]
                    for source in sources
                    if source.get("type") == "database"
                    and str(source.get("reference", "")).startswith("ORD-")
                ),
                None,
            )
            order = repository.get_order(state["session_id"], order_id) if order_id else None
            if not order:
                answer = (
                    "I can only explain details recorded for an order on your account. "
                    "I couldn't verify more information from the current order record."
                )
            elif kind == "next_step":
                if order["status"] == "DELIVERED":
                    answer = (
                        f"The store record marks {order_id} as delivered. If you haven't "
                        "received it, contact the store directly. This demo can't contact "
                        "a courier or open a support ticket."
                    )
                elif order.get("tracking_ref"):
                    answer = (
                        f"{order_id} is marked {order['status'].lower()}. You can use "
                        f'tracking reference {order["tracking_ref"]} with the courier. '
                        "This demo doesn't have live courier updates."
                    )
                else:
                    answer = (
                        f"{order_id} is marked {order['status'].lower()}. No tracking "
                        "reference or live courier information is recorded."
                    )
            elif kind == "why":
                answer = (
                    f"{order_id} is marked {order['status'].lower()} in the store's "
                    "demo records. The record doesn't say why it has that status, and "
                    "this app doesn't receive live courier details."
                )
            else:
                details = [f"The order record says {order_id} is {order['status'].lower()}."]
                if order.get("estimated_delivery"):
                    details.append(f'Its recorded estimate is {order["estimated_delivery"]}.')
                if order.get("tracking_ref"):
                    details.append(f'Tracking reference: {order["tracking_ref"]}.')
                details.append("These are stored demo details, not live courier updates.")
                answer = " ".join(details)
            return {"answer": answer, "sources": sources}

        if followup_intent == "product_availability":
            sku = next(
                (
                    source["reference"]
                    for source in sources
                    if source.get("type") == "database"
                    and not str(source.get("reference", "")).startswith(
                        ("ORD-", "ITEM-")
                    )
                ),
                None,
            )
            products = repository.find_products(sku) if sku else []
            product = next((item for item in products if item["sku"] == sku), None)
            if not product:
                answer = (
                    "I couldn't verify more stock details from the product record. "
                    "You can give me the product name or SKU to check again."
                )
            else:
                active = bool(product["active"])
                quantity = product["stock_qty"]
                if kind == "next_step":
                    answer = (
                        f'{product["name"]} ({product["sku"]}) has {quantity} units '
                        "recorded in stock. No restock date is recorded; you can ask me "
                        "to check another size or variant."
                    )
                elif not active:
                    answer = (
                        f'{product["name"]} ({product["sku"]}) is marked inactive in '
                        "the store record, so it is unavailable."
                    )
                else:
                    answer = (
                        f'The store record lists {quantity} units of '
                        f'{product["name"]} ({product["sku"]}). Availability is based '
                        "on that recorded quantity; the demo has no restock schedule."
                    )
            return {"answer": answer, "sources": sources}

        if followup_intent == "return_policy":
            policy_source = next(
                (source for source in sources if source.get("type") == "policy"),
                None,
            )
            if policy_source:
                results = retriever.retrieve(
                    f'{policy_source.get("title", "")} {policy_source.get("section", "")}',
                    top_k=4,
                )
                matching = next(
                    (
                        result for result in results
                        if result.get("source") == policy_source.get("reference")
                        and result.get("section") == policy_source.get("section")
                    ),
                    None,
                )
                policy_text = (
                    re.sub(r"(?m)^#{1,6}\s+.*$", "", matching["content"]).strip()
                    if matching
                    else entities.get("followup_answer", "")
                )
                answer = (
                    f'This is from {policy_source.get("title", "the demo policy")}, '
                    f'{policy_source.get("section", "the cited section")} '
                    f'({policy_source.get("version", "version not recorded")}): '
                    f"{policy_text} This is a fictional demo policy."
                )
            else:
                answer = (
                    "I couldn't verify a policy source for the previous answer. "
                    "I don't want to guess at the store's rules."
                )
            return {"answer": answer, "sources": sources}

        if followup_intent == "refund_request":
            answer = entities.get("followup_answer", "")
            if "nothing has been submitted" in answer.lower():
                answer = (
                    f"{answer} This is a simulated request only; it doesn't transfer "
                    "money. Use Confirm or Cancel to choose what happens next."
                )
            elif kind == "next_step":
                answer = (
                    f"{answer} You can check another order or contact the store directly "
                    "if you need help outside this demo."
                )
            return {"answer": answer, "sources": sources}

    lowered = state.get("user_message", "").lower()
    choices = []
    if any(term in lowered for term in ("track", "order", "delivery", "shipped")):
        choices.append("track an order")
    if any(term in lowered for term in ("stock", "available", "availability", "product")):
        choices.append("check product availability")
    if any(term in lowered for term in ("policy", "return window", "how long")):
        choices.append("understand the return policy")
    if any(term in lowered for term in ("refund", "money back")):
        choices.append("prepare a refund request")
    if len(choices) > 1:
        return {
            "answer": "I can handle one request at a time. Which would you like me to handle first: "
            + ", ".join(choices[:-1])
            + f' or {choices[-1]}?',
            "sources": [],
        }
    return {
        "answer": "Hi! I can track an order, check product availability, explain return policy, or prepare a refund request.",
        "sources": [],
    }


def _recent_conversation(
    repository: Repository, session_id: str, message: str
) -> list[dict]:
    history = repository.get_history(session_id, limit=12)
    if (
        history
        and history[-1]["role"] == "user"
        and history[-1]["content"] == message
    ):
        history = history[:-1]
    return [
        {"role": item["role"], "content": item["content"][:800]}
        for item in history[-6:]
        if item["role"] in ("user", "assistant")
    ]


def compose_response(
    state: dict,
    repository: Repository,
    classifier: IntentClassifier,
) -> dict:
    answer = state.get("answer", "")
    if not answer or state.get("intent") == "unsupported":
        return {}
    evidence = [
        {
            "kind": "verified application answer",
            "intent": state.get("intent"),
            "answer": answer,
            "sources": state.get("sources", []),
        }
    ]
    composed = classifier.generate_grounded_response(
        state["user_message"],
        evidence,
        _recent_conversation(repository, state["session_id"], state["user_message"]),
    )
    if not composed:
        return {}

    value_pattern = r"\b(?:ORD|ITEM|TRK)-[A-Z0-9-]+|\b\d+(?:[-/.]\d+)*\b"
    required_values = set(re.findall(value_pattern, answer, re.I))
    composed_values = set(re.findall(value_pattern, composed, re.I))
    if not required_values.issubset(composed_values):
        return {}
    if state.get("pending_action"):
        required_confirmation_terms = {"confirm", "cancel", "not", "submitted"}
        if not required_confirmation_terms.issubset(set(composed.lower().split())):
            return {}
    return {"answer": composed}


def unsupported(
    state: dict,
    repository: Repository,
    retriever,
    classifier: IntentClassifier,
) -> dict:
    session_id = state["session_id"]
    message = state["user_message"]
    conversation = _recent_conversation(repository, session_id, message)
    history = repository.get_history(session_id, limit=12)
    if history and history[-1]["role"] == "user" and history[-1]["content"] == message:
        history = history[:-1]
    previous_user_messages = [
        item["content"]
        for item in history
        if item["role"] == "user"
    ]
    message_is_followup = len(message.split()) <= 8 or bool(
        re.search(r"\b(?:it|this|that|they|those|more|why|then)\b", message, re.I)
    )
    search_query = " ".join(
        (previous_user_messages[-1:] if message_is_followup else []) + [message]
    )

    evidence = []
    sources = []
    order_ids = re.findall(r"\bORD-\d{4,}\b", search_query, re.I)
    order_related = bool(
        re.search(
            r"\b(?:my order|order status|tracking|track|delivery|delivered|shipped|refund|return)\b",
            search_query,
            re.I,
        )
    )
    order_id = order_ids[-1].upper() if order_ids else None
    if order_related and not order_id:
        order_id = repository.get_last_order_id(session_id)
    if order_id:
        order = repository.get_order(session_id, order_id)
        if order:
            evidence.append({"kind": "order record", **order})
            sources.append({"type": "database", "reference": order_id})
            if re.search(r"\b(?:refund|return|eligible|eligibility)\b", search_query, re.I):
                item_context = repository.refund_context(session_id, order_id)
                if item_context:
                    evidence.append({"kind": "order item record", **item_context})

    product_related = bool(
        re.search(
            r"\b(?:product|item|stock|available|availability|sku|size|colour|color|variant|price|material)\b",
            search_query,
            re.I,
        )
    )
    if product_related:
        products = repository.find_products(search_query)
        for product in products[:3]:
            evidence.append({"kind": "product record", **product})
            sources.append(
                {"type": "database", "reference": product["sku"]}
            )

    policy_related = bool(
        re.search(
            r"\b(?:policy|return|refund|eligible|eligibility|exchange|warranty|shipping)\b",
            search_query,
            re.I,
        )
    )
    if policy_related:
        for policy in retriever.retrieve(
            f"{search_query} return refund policy", top_k=4
        ):
            terms = set(re.findall(r"[a-z0-9]+", search_query.lower()))
            policy_terms = set(
                re.findall(
                    r"[a-z0-9]+",
                    f'{policy["title"]} {policy["section"]} {policy["content"]}'.lower(),
                )
            )
            if not terms.intersection(policy_terms):
                continue
            evidence.append(
                {
                    "kind": "policy document",
                    "title": policy["title"],
                    "section": policy["section"],
                    "version": policy["version"],
                    "content": policy["content"][:3000],
                }
            )
            sources.append(
                {
                    "type": "policy",
                    "reference": policy["source"],
                    "title": policy["title"],
                    "section": policy["section"],
                    "version": policy["version"],
                }
            )

    unique_sources = list(
        {
            (source["type"], source["reference"], source.get("section")): source
            for source in sources
        }.values()
    )
    answer = classifier.generate_grounded_response(message, evidence, conversation)
    return {
        "answer": answer
        or (
            "I couldn't verify an answer from the available store records or policy "
            "documents. Please share the order ID or product name, or ask about a "
            "specific return-policy detail."
        ),
        "sources": unique_sources,
    }
