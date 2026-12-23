import unittest
from unittest.mock import patch

from frontend import ui


class WelcomeRenderingTests(unittest.TestCase):
    def test_chat_header_stays_visible_without_suggestions(self):
        with patch.object(ui, "st") as streamlit:
            self.assertIsNone(ui.render_welcome(show_suggestions=False))

        markup = streamlit.markdown.call_args.args[0]
        self.assertIn("How can I assist you?", markup)
        self.assertIn("welcome-chat-header", markup)
        self.assertNotIn("TRY A QUESTION", markup)
        self.assertNotIn("suggestion-card", markup)
