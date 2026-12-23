from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from backend.agent.prompts import (
    IntentClassifier,
    classify_locally,
    extract_refund_reason,
)


class IntentParsingTests(unittest.TestCase):
    def test_supported_intents_and_entities(self):
        order = classify_locally("Where is my order ORD-1001?")
        self.assertEqual(order.intent, "track_order")
        self.assertEqual(order.order_id, "ORD-1001")

        product = classify_locally("Is SKU TSHIRT-BLK-S in stock?")
        self.assertEqual(product.intent, "product_availability")
        self.assertIn("TSHIRT-BLK-S", product.product_query)

        policy = classify_locally("How long do I have to return a product?")
        self.assertEqual(policy.intent, "return_policy")

        refund = classify_locally(
            "I want a refund for order ORD-1001 because it arrived damaged"
        )
        self.assertEqual(refund.intent, "refund_request")
        self.assertEqual(refund.reason, "it arrived damaged")

    def test_multi_intent_query_asks_for_clarification(self):
        result = classify_locally(
            "Track ORD-1001 and tell me if the black shirt is available"
        )
        self.assertEqual(result.intent, "clarification")

    def test_general_question_uses_groq_response(self):
        classifier = IntentClassifier()
        model = Mock()
        model.invoke.return_value = SimpleNamespace(
            content="An order ID identifies a particular order."
        )
        evidence = [{"kind": "order record", "status": "DELIVERED"}]
        with patch.object(classifier, "_get_chat_model", return_value=model):
            answer = classifier.generate_grounded_response(
                "What is an order ID?", evidence, []
            )
        self.assertEqual(answer, "An order ID identifies a particular order.")
        model.invoke.assert_called_once()
        self.assertIn("DELIVERED", model.invoke.call_args.args[0][1].content)

    def test_return_reason_is_extracted_without_explicit_because(self):
        reason = extract_refund_reason(
            "i dont need this product .it is damaged .Please arrange a return"
        )
        self.assertEqual(reason, "i dont need this product. it is damaged")
        self.assertEqual(
            extract_refund_reason("that product is damaged.i want return"),
            "damaged",
        )
        self.assertIsNone(extract_refund_reason("I need to return that product ORD-1001"))


if __name__ == "__main__":
    unittest.main()
