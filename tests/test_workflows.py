import hashlib
import tempfile
import unittest
from pathlib import Path

from backend.agent.graph import build_graph
from backend.agent.nodes import unsupported
from backend.agent.prompts import classify_locally
from backend.database.models import connect, initialize_database
from backend.database.repository import Repository
from backend.database.seed import seed_database
from backend.rag.retriever import PolicyRetriever


class LocalIntentClassifier:
    def classify(self, message):
        return classify_locally(message)

    def generate_grounded_response(self, message, evidence, conversation):
        return None


class SupportWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "store.db"
        initialize_database(self.db_path)
        seed_database(self.db_path)
        self.repository = Repository(self.db_path)
        self.customer, ambiguous = self.repository.authenticate_customer(
            "CUST-0001", None, "1234"
        )
        self.assertFalse(ambiguous)
        self.session = self.repository.create_session(self.customer["customer_id"])
        self.other_customer, _ = self.repository.authenticate_customer(
            "CUST-0002", None, "1234"
        )
        self.other_session = self.repository.create_session(
            self.other_customer["customer_id"]
        )
        self.graph = build_graph(
            self.repository, PolicyRetriever(), LocalIntentClassifier()
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def invoke(self, message):
        return self.graph.invoke(
            {
                "session_id": self.session["session_id"],
                "customer_id": self.customer["customer_id"],
                "user_message": message,
            }
        )

    def test_seed_contains_expected_synthetic_dataset(self):
        with connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0], 20)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM products").fetchone()[0], 50)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 100)

    def test_legacy_demo_pin_hash_is_upgraded_after_authentication(self):
        legacy_hash = hashlib.pbkdf2_hmac(
            "sha256",
            b"demo-store-v1:1234",
            b"local-demo-pin",
            120_000,
        ).hex()
        with connect(self.db_path) as connection:
            connection.execute(
                "UPDATE customers SET demo_pin_hash = ? WHERE customer_id = 'CUST-0001'",
                (legacy_hash,),
            )
        customer, ambiguous = self.repository.authenticate_customer(
            "CUST-0001", None, "1234"
        )
        self.assertFalse(ambiguous)
        self.assertEqual(customer["customer_id"], "CUST-0001")
        with connect(self.db_path) as connection:
            upgraded = connection.execute(
                "SELECT demo_pin_hash FROM customers WHERE customer_id = 'CUST-0001'"
            ).fetchone()[0]
        self.assertIn(":", upgraded)

    def test_order_lookup_is_exact_and_customer_scoped(self):
        response = self.invoke("Where is my order ORD-1001?")
        self.assertIn("Order ORD-1001 is delivered.", response["answer"])
        self.assertIsNone(self.repository.get_order(self.other_session["session_id"], "ORD-1001"))
        self.assertIsNone(self.repository.get_order(self.session["session_id"], "ORD-1002"))

    def test_existing_recent_order_chat_can_recover_selected_order(self):
        order_ids = [order["order_id"] for order in self.repository.list_orders(self.session["session_id"])]
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            "Which order would you like to track?",
            "track_order",
            [{"type": "database", "reference": order_id} for order_id in order_ids],
        )
        self.repository.save_message(
            self.session["session_id"], "user", "ORD-1001"
        )
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            "I can help with order tracking.",
            "unsupported",
        )
        self.assertEqual(
            self.repository.get_last_order_id(self.session["session_id"]),
            "ORD-1001",
        )

    def test_stock_lookup_reports_zero_stock_as_unavailable(self):
        available = self.invoke("Is SKU TSHIRT-BLK-S in stock?")
        self.assertIn("18 in stock", available["answer"])
        unavailable = self.invoke("Is SKU TSHIRT-BLK-M in stock?")
        self.assertIn("unavailable", unavailable["answer"])

    def test_policy_answer_has_versioned_source(self):
        response = self.invoke("How long do I have to return a product?")
        self.assertTrue(response["sources"])
        self.assertTrue(all(source["version"] == "demo-v1" for source in response["sources"]))
        self.assertIn("14 calendar days", response["answer"])
        self.assertNotIn("##", response["answer"])
        self.assertNotIn("Request status", response["answer"])
        self.assertEqual(len(response["sources"]), 1)

    def test_followup_explains_order_status_from_order_record(self):
        response = self.invoke("Where is my order ORD-1001?")
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            response["answer"],
            response["intent"],
            response["sources"],
        )
        explanation = self.invoke("why?")
        self.assertIn("marked delivered", explanation["answer"])
        self.assertIn("doesn't say why", explanation["answer"])

    def test_followup_explains_product_stock_from_inventory(self):
        response = self.invoke("Is SKU TSHIRT-BLK-M in stock?")
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            response["answer"],
            response["intent"],
            response["sources"],
        )
        explanation = self.invoke("can explain more")
        self.assertIn("0 units", explanation["answer"])
        self.assertIn("no restock schedule", explanation["answer"])

    def test_followup_explains_policy_with_its_source(self):
        response = self.invoke("How long do I have to return a product?")
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            response["answer"],
            response["intent"],
            response["sources"],
        )
        explanation = self.invoke("can you explain more?")
        self.assertIn("14 calendar days", explanation["answer"])
        self.assertIn("Demo Store Return Policy", explanation["answer"])
        self.assertEqual(explanation["sources"], response["sources"])

    def test_unsupported_simple_question_uses_general_response(self):
        classifier = LocalIntentClassifier()
        classifier.generate_grounded_response = lambda message, evidence, conversation: (
            "An order ID is a code that identifies a specific order."
        )
        graph = build_graph(self.repository, PolicyRetriever(), classifier)
        response = graph.invoke(
            {
                "session_id": self.session["session_id"],
                "customer_id": self.customer["customer_id"],
                "user_message": "What is an order ID?",
            }
        )
        self.assertEqual(response["intent"], "unsupported")
        self.assertIn("identifies a specific order", response["answer"])

    def test_supported_order_answer_is_composed_conversationally(self):
        class ConversationalClassifier(LocalIntentClassifier):
            def generate_grounded_response(self, message, evidence, conversation):
                self.evidence = evidence
                return (
                    "I checked that for you: ORD-1001 is delivered. "
                    "Its tracking reference is TRK-900001."
                )

        classifier = ConversationalClassifier()
        graph = build_graph(self.repository, PolicyRetriever(), classifier)
        response = graph.invoke(
            {
                "session_id": self.session["session_id"],
                "customer_id": self.customer["customer_id"],
                "user_message": "Where is my order ORD-1001?",
            }
        )

        self.assertIn("I checked that for you", response["answer"])
        self.assertIn("ORD-1001", response["answer"])
        self.assertIn("delivered", response["answer"])
        self.assertTrue(
            any(
                item["kind"] == "verified application answer"
                for item in classifier.evidence
            )
        )

    def test_unsupported_answer_receives_recent_order_and_policy_evidence(self):
        order_question = "Where is my order ORD-1001?"
        self.repository.save_message(
            self.session["session_id"], "user", order_question
        )
        order_answer = self.invoke(order_question)
        self.repository.save_message(
            self.session["session_id"],
            "assistant",
            order_answer["answer"],
            order_answer["intent"],
            order_answer["sources"],
        )
        followup = "Explain delivery status and return policy."
        self.repository.save_message(self.session["session_id"], "user", followup)

        class CapturingClassifier:
            def generate_grounded_response(self, message, evidence, conversation):
                self.message = message
                self.evidence = evidence
                self.conversation = conversation
                return "I checked the available order and policy evidence."

        classifier = CapturingClassifier()
        response = unsupported(
            {
                "session_id": self.session["session_id"],
                "user_message": followup,
            },
            self.repository,
            PolicyRetriever(),
            classifier,
        )

        self.assertIn("order record", [item["kind"] for item in classifier.evidence])
        self.assertTrue(
            any(item["kind"] == "policy document" for item in classifier.evidence)
        )
        self.assertTrue(
            any(source["type"] == "database" for source in response["sources"])
        )
        self.assertTrue(
            any(source["type"] == "policy" for source in response["sources"])
        )
        self.assertIn(order_question, [item["content"] for item in classifier.conversation])

    def test_unsupported_question_has_clear_fallback_when_no_answer_is_available(self):
        response = self.invoke("Can you tell me something about this store?")
        self.assertIn("couldn't verify an answer", response["answer"])
        self.assertIn("order ID", response["answer"])

    def test_refund_requires_confirmation_and_is_idempotent(self):
        response = self.invoke(
            "I want a refund for order ORD-1001 because it arrived damaged"
        )
        pending = response["pending_action"]
        self.assertIsNotNone(pending)
        self.assertIn("nothing has been submitted", response["answer"])
        with connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM refund_requests").fetchone()[0], 0)
        first = self.repository.confirm_refund(self.session["session_id"], pending["action_id"])
        second = self.repository.confirm_refund(self.session["session_id"], pending["action_id"])
        self.assertEqual(first["status"], "CONFIRMED")
        self.assertEqual(first["refund_id"], second["refund_id"])
        with connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM refund_requests").fetchone()[0], 1)

    def test_refund_followup_keeps_order_and_reason_across_messages(self):
        first = self.invoke("i need to return that product")
        self.assertIn("order ID", first["answer"])

        second = self.invoke("i need to return that product ORD-1001")
        self.assertIn("reason", second["answer"].lower())

        third = self.invoke(
            "i dont need this product .it is damaged .Please arrange a return"
        )
        pending = third.get("pending_action")
        self.assertIsNotNone(pending)
        self.assertIn("ORD-1001", third["answer"])
        self.assertIn("damaged", third["answer"].lower())
        self.assertIn("nothing has been submitted", third["answer"])
        self.assertIsNone(
            self.repository.get_refund_followup_context(self.session["session_id"])
        )
        with connect(self.db_path) as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM refund_requests").fetchone()[0],
                0,
            )
        result = self.repository.confirm_refund(
            self.session["session_id"], pending["action_id"]
        )
        self.assertEqual(result["status"], "CONFIRMED")
        with connect(self.db_path) as connection:
            record = connection.execute(
                "SELECT reason, status FROM refund_requests"
            ).fetchone()
        self.assertEqual(record["status"], "REQUESTED")
        self.assertIn("damaged", record["reason"].lower())

    def test_standalone_order_id_answers_order_clarification(self):
        first = self.invoke("I need to return this item because it is damaged")
        self.assertIn("order ID", first["answer"])
        next_turn = self.invoke("ORD-1001")
        self.assertIsNotNone(next_turn.get("pending_action"))
        self.assertIn("damaged", next_turn["answer"].lower())

    def test_expired_return_window_does_not_create_pending_action(self):
        customer, _ = self.repository.authenticate_customer("CUST-0019", None, "1234")
        session = self.repository.create_session(customer["customer_id"])
        result = self.graph.invoke(
            {
                "session_id": session["session_id"],
                "customer_id": customer["customer_id"],
                "user_message": (
                    "I want a refund for order ORD-1019 because I changed my mind"
                ),
            }
        )
        self.assertIn("14-day return window has passed", result["answer"])
        self.assertIsNone(result.get("pending_action"))
        with connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM refund_requests").fetchone()[0], 0)

    def test_cancelled_refund_creates_no_record(self):
        response = self.invoke(
            "I want a refund for order ORD-1001 because it arrived damaged"
        )
        action_id = response["pending_action"]["action_id"]
        self.assertTrue(
            self.repository.cancel_pending_action(self.session["session_id"], action_id)
        )
        result = self.repository.confirm_refund(self.session["session_id"], action_id)
        self.assertEqual(result["status"], "CANCELLED")
        with connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM refund_requests").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
