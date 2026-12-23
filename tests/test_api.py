import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


class ApiFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.temp_dir.name) / "api-store.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{cls.db_path}"
        os.environ["MCP_TRANSPORT"] = "stdio"
        cls.groq_api_key = os.environ.get("GROQ_API_KEY")
        os.environ["GROQ_API_KEY"] = ""
        from backend.main import app

        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        cls.temp_dir.cleanup()
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("MCP_TRANSPORT", None)
        if cls.groq_api_key is None:
            os.environ.pop("GROQ_API_KEY", None)
        else:
            os.environ["GROQ_API_KEY"] = cls.groq_api_key

    def make_session(self, customer_id):
        response = self.client.post(
            "/sessions", json={"customer_id": customer_id, "pin": "1234"}
        )
        self.assertEqual(response.status_code, 201, response.text)
        data = response.json()
        return data, {"X-Session-ID": data["session_id"]}

    def test_health_checks_database_connection(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["database"], "ready")
        self.assertTrue(response.json()["policies"])

    def test_identity_privacy_history_and_confirmed_refund(self):
        invalid = self.client.post(
            "/sessions", json={"customer_id": "CUST-0001", "pin": "9999"}
        )
        self.assertEqual(invalid.status_code, 401)

        session, headers = self.make_session("CUST-0001")
        other_session, other_headers = self.make_session("CUST-0002")

        private_order = self.client.post(
            "/chat",
            headers=other_headers,
            json={"message": "Where is my order ORD-1001?"},
        )
        self.assertEqual(private_order.status_code, 200)
        self.assertIn("couldn't find", private_order.json()["answer"])

        pending_response = self.client.post(
            "/chat",
            headers=headers,
            json={
                "message": "I want a refund for order ORD-1001 because it arrived damaged"
            },
        )
        self.assertEqual(pending_response.status_code, 200, pending_response.text)
        pending = pending_response.json()["pending_action"]
        self.assertIsNotNone(pending)
        restored = self.client.get("/actions/pending", headers=headers).json()
        self.assertEqual(restored["pending_action"]["action_id"], pending["action_id"])

        denied = self.client.post(
            f'/actions/{pending["action_id"]}/confirm', headers=other_headers
        )
        self.assertEqual(denied.status_code, 404)

        confirmed = self.client.post(
            f'/actions/{pending["action_id"]}/confirm', headers=headers
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertEqual(confirmed.json()["status"], "CONFIRMED")
        repeated = self.client.post(
            f'/actions/{pending["action_id"]}/confirm', headers=headers
        )
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(repeated.json()["refund_id"], confirmed.json()["refund_id"])

        history = self.client.get(
            f'/sessions/{session["session_id"]}/messages', headers=headers
        )
        self.assertEqual(history.status_code, 200)
        self.assertTrue(any("REQUESTED" in item["content"] for item in history.json()["messages"]))

    def test_api_keeps_refund_details_across_clarifying_turns(self):
        _, headers = self.make_session("CUST-0004")
        first = self.client.post(
            "/chat",
            headers=headers,
            json={"message": "i need to return that product"},
        )
        self.assertIn("order ID", first.json()["answer"])

        second = self.client.post(
            "/chat",
            headers=headers,
            json={"message": "i need to return that product ORD-1004"},
        )
        self.assertIn("reason", second.json()["answer"].lower())

        third = self.client.post(
            "/chat",
            headers=headers,
            json={
                "message": (
                    "i dont need this product .it is damaged .Please arrange a return"
                )
            },
        )
        self.assertEqual(third.status_code, 200, third.text)
        pending = third.json()["pending_action"]
        self.assertIsNotNone(pending)
        self.assertIn("ORD-1004", third.json()["answer"])
        self.assertIn("damaged", third.json()["answer"].lower())

        confirmed = self.client.post(
            f'/actions/{pending["action_id"]}/confirm', headers=headers
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.text)

    def test_selected_recent_order_carries_into_return_request(self):
        _, headers = self.make_session("CUST-0006")
        recent = self.client.post(
            "/chat", headers=headers, json={"message": "where is order?"}
        )
        self.assertIn("ORD-1006", recent.json()["answer"])

        selected = self.client.post(
            "/chat", headers=headers, json={"message": "ORD-1006"}
        )
        self.assertIn("Order ORD-1006 is delivered.", selected.json()["answer"])

        return_request = self.client.post(
            "/chat",
            headers=headers,
            json={"message": "it is damaged. please arrange a return"},
        )
        self.assertEqual(return_request.status_code, 200, return_request.text)
        self.assertIsNotNone(
            return_request.json()["pending_action"], return_request.json()
        )
        self.assertIn("ORD-1006", return_request.json()["answer"])
        self.assertIn("damaged", return_request.json()["answer"].lower())

    def test_why_explains_previous_refund_denial(self):
        connection = sqlite3.connect(self.db_path)
        try:
            connection.execute(
                "UPDATE order_items SET refundable_qty = 0 WHERE order_id = 'ORD-1009'"
            )
            connection.commit()
        finally:
            connection.close()
        _, headers = self.make_session("CUST-0009")
        denied = self.client.post(
            "/chat",
            headers=headers,
            json={
                "message": (
                    "I want a return for order ORD-1009 because it is damaged"
                )
            },
        )
        self.assertIn("No refundable quantity remains", denied.json()["answer"])

        explanation = self.client.post(
            "/chat", headers=headers, json={"message": "why?"}
        )
        self.assertEqual(explanation.status_code, 200, explanation.text)
        self.assertIn("No refundable quantity remains", explanation.json()["answer"])
        self.assertIn("No new refund request was created", explanation.json()["answer"])
        self.assertTrue(explanation.json()["sources"])

        more = self.client.post(
            "/chat", headers=headers, json={"message": "can explain more"}
        )
        self.assertIn("zero units remain eligible", more.json()["answer"].lower())
        self.assertIn("prevent duplicate requests", more.json()["answer"].lower())

        next_step = self.client.post(
            "/chat", headers=headers, json={"message": "so nothing can do now?"}
        )
        self.assertIn("For this item", next_step.json()["answer"])
        self.assertIn("contact the store directly", next_step.json()["answer"])

        new_question = self.client.post(
            "/chat",
            headers=headers,
            json={"message": "Where is my order ORD-1009?"},
        )
        self.assertIn("Order ORD-1009 is", new_question.json()["answer"])
        unrelated_why = self.client.post(
            "/chat", headers=headers, json={"message": "why?"}
        )
        self.assertNotIn(
            "No refundable quantity remains",
            unrelated_why.json()["answer"],
        )


if __name__ == "__main__":
    unittest.main()
