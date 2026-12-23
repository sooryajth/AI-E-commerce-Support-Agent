"""Streamlit customer interface; all session and model access stays in FastAPI."""

import logging
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
import requests
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
project_root = str(PROJECT_ROOT)
if project_root not in sys.path:
    # Streamlit may add the script directory instead of the repository root.
    sys.path.insert(0, project_root)

load_dotenv(PROJECT_ROOT / ".env")

from frontend.landing import render_landing
from frontend.ui import (
    apply_styles,
    render_auth_card_heading,
    render_auth_header,
    render_auth_story,
    render_pending_action,
    render_sidebar,
    render_sources,
    render_welcome,
    render_workspace_header,
)

SUPPORT_AVATAR = Path(__file__).with_name("support_assistant.svg")
logger = logging.getLogger(__name__)

st.set_page_config(page_title="Demo Store Support", page_icon="✳", layout="wide")


def _resolve_api_url() -> str:
    api_url: object | None = os.getenv("SUPPORT_API_URL")
    if not api_url:
        try:
            api_url = st.secrets.get("SUPPORT_API_URL")
        except FileNotFoundError:
            api_url = None

    if api_url is None:
        return "http://127.0.0.1:8000"
    if not isinstance(api_url, str):
        raise ValueError("SUPPORT_API_URL must be a string.")

    api_url = api_url.strip().rstrip("/")
    if not api_url:
        return "http://127.0.0.1:8000"
    try:
        parsed_url = urlsplit(api_url)
    except ValueError as exc:
        raise ValueError("SUPPORT_API_URL must be a valid HTTP(S) URL.") from exc
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
        raise ValueError("SUPPORT_API_URL must be a valid HTTP(S) URL.")
    return api_url


API_URL = _resolve_api_url()
API_HOST = urlsplit(API_URL).hostname or "invalid"

if "session" not in st.session_state and st.query_params.get("assistant") != "1":
    render_landing()
    st.stop()


class SupportAPIError(RuntimeError):
    """A safe, user-facing API error with its HTTP status when available."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def api(method: str, path: str, **kwargs):
    request_timeout = kwargs.pop("timeout", 20)
    try:
        response = requests.request(
            method, f"{API_URL}{path}", timeout=request_timeout, **kwargs
        )
    except requests.RequestException as exc:
        logger.warning(
            "Support API request failed (method=%s host=%s error_type=%s)",
            method.upper(),
            API_HOST,
            type(exc).__name__,
        )
        raise SupportAPIError(
            "The support service is unavailable. Please try again in a moment."
        ) from exc

    try:
        data = response.json()
    except ValueError as exc:
        if not response.ok:
            data = {}
        else:
            raise SupportAPIError(
                "The support service returned an invalid response.",
                response.status_code,
            ) from exc

    if not response.ok:
        if response.status_code >= 500:
            logger.warning(
                "Support API returned HTTP %s (method=%s host=%s)",
                response.status_code,
                method.upper(),
                API_HOST,
            )
        if path == "/sessions" and response.status_code == 401:
            detail = "That customer ID or demo PIN wasn't recognized. Check it and try again."
        elif response.status_code == 401:
            detail = "Your session has expired. Please sign in again."
        else:
            detail_value = data.get("detail") if isinstance(data, dict) else None
            detail = (
                detail_value
                if isinstance(detail_value, str)
                else "We couldn't complete that request. Check the details and try again."
            )
        raise SupportAPIError(detail, response.status_code)
    if not isinstance(data, dict):
        raise SupportAPIError("The support service returned an invalid response.")
    return data


@st.cache_data(ttl=10, show_spinner=False)
def support_service_online() -> bool:
    try:
        return api("GET", "/health", timeout=3).get("status") == "ok"
    except SupportAPIError:
        return False


def clear_session() -> None:
    for key in (
        "session",
        "messages",
        "pending_action",
        "_loaded_session_id",
        "chat_prompt",
        "notice",
        "auth_error",
        "customer_id_input",
        "demo_pin_input",
    ):
        st.session_state.pop(key, None)


def expire_session() -> None:
    clear_session()
    st.session_state.auth_error = "Your session expired. Sign in again to continue."
    st.query_params["assistant"] = "1"
    st.rerun()


def render_sign_in() -> None:
    apply_styles()
    render_auth_header()
    service_online = support_service_online()
    with st.container(key="auth-shell"):
        render_auth_story(service_online)
        with st.container(key="auth-fields"):
            render_auth_card_heading()
            customer_id = st.text_input(
                "Customer ID",
                placeholder="CUST-0001",
                autocomplete="username",
                key="customer_id_input",
            )
            pin = st.text_input(
                "Demo PIN",
                type="password",
                max_chars=12,
                autocomplete="current-password",
                key="demo_pin_input",
            )
            error = st.session_state.get("auth_error")
            if error:
                st.error(error)
            submitted = st.button(
                "Continue", type="primary", use_container_width=True
            )
            if submitted:
                if not customer_id.strip() or not pin:
                    st.session_state.auth_error = "Enter your customer ID and demo PIN."
                    st.rerun()
                try:
                    with st.spinner("Verifying your customer identity..."):
                        result = api(
                            "POST",
                            "/sessions",
                            json={"customer_id": customer_id.strip(), "pin": pin},
                            timeout=60,
                        )
                except SupportAPIError as exc:
                    st.session_state.auth_error = str(exc)
                    st.rerun()
                clear_session()
                st.session_state.session = result
                st.session_state.messages = []
                st.session_state.pending_action = None
                st.session_state._loaded_session_id = result["session_id"]
                st.rerun()
            st.markdown(
                '<div class="demo-account"><strong>DEMO ACCOUNT</strong>'
                '<span>CUST-0001 <i>·</i> PIN 1234</span>'
                '<small>Synthetic identity and order data only.</small></div>',
                unsafe_allow_html=True,
            )


def load_session_data(session: dict) -> None:
    session_id = session["session_id"]
    if st.session_state.get("_loaded_session_id") == session_id:
        refresh_history(session)
        refresh_pending(session)
        return
    headers = {"X-Session-ID": session_id}
    history = api(
        "GET",
        f"/sessions/{session_id}/messages",
        headers=headers,
    )
    pending = api("GET", "/actions/pending", headers=headers)
    st.session_state.messages = history["messages"]
    st.session_state.pending_action = pending["pending_action"]
    st.session_state._loaded_session_id = session_id


def refresh_history(session: dict) -> None:
    session_id = session["session_id"]
    history = api(
        "GET",
        f"/sessions/{session_id}/messages",
        headers={"X-Session-ID": session_id},
    )
    st.session_state.messages = history["messages"]


def refresh_pending(session: dict) -> None:
    st.session_state.pending_action = api(
        "GET",
        "/actions/pending",
        headers={"X-Session-ID": session["session_id"]},
    )["pending_action"]


def render_messages(messages: list[dict]) -> None:
    for message in messages:
        avatar = SUPPORT_AVATAR if message["role"] == "assistant" else None
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])
            render_sources(message.get("source_refs", []))


def handle_refund_action(action: str, pending: dict, session: dict) -> None:
    session_id = session["session_id"]
    headers = {"X-Session-ID": session_id}
    endpoint = f'/actions/{pending["action_id"]}/{action}'
    try:
        result = api("POST", endpoint, headers=headers)
        refresh_history(session)
        st.session_state.pending_action = None
        message = result["message"]
        if result.get("refund_id"):
            message += f' Reference: {result["refund_id"]}.'
        st.session_state.notice = ("success", message)
    except SupportAPIError as exc:
        if exc.status_code == 401:
            expire_session()
        st.session_state.notice = ("error", str(exc))
        try:
            refresh_pending(session)
        except SupportAPIError as refresh_error:
            if refresh_error.status_code == 401:
                expire_session()
            st.session_state.notice = ("error", str(refresh_error))
    st.rerun()


def render_chat() -> None:
    apply_styles()
    session = st.session_state.session
    try:
        load_session_data(session)
    except SupportAPIError as exc:
        if exc.status_code == 401:
            expire_session()
        st.error(str(exc))
        st.stop()

    messages = st.session_state.messages
    if render_sidebar(session, messages):
        clear_session()
        st.query_params.clear()
        st.rerun()

    render_workspace_header(session["customer_name"], support_service_online())
    notice = st.session_state.pop("notice", None)
    if notice:
        level, message = notice
        if level == "success":
            st.success(message)
        else:
            st.error(message)

    suggested_prompt = render_welcome(show_suggestions=not messages)
    if messages:
        render_messages(messages)

    pending = st.session_state.pending_action
    if pending:
        action = render_pending_action(pending)
        if action:
            handle_refund_action(action, pending, session)

    prompt = st.chat_input(
        "Ask anything about your orders...",
        disabled=bool(pending),
        key="chat_prompt",
    )
    if suggested_prompt:
        prompt = suggested_prompt
    if not prompt:
        return

    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar=SUPPORT_AVATAR):
        st.markdown(
            '<div class="typing-indicator" role="status" aria-label="Assistant is typing">'
            '<i></i><i></i><i></i><span class="sr-only">Assistant is typing</span></div>',
            unsafe_allow_html=True,
        )

    try:
        api(
            "POST",
            "/chat",
            headers={"X-Session-ID": session["session_id"]},
            json={"message": prompt},
            timeout=60,
        )
        refresh_history(session)
        refresh_pending(session)
    except SupportAPIError as exc:
        if exc.status_code == 401:
            expire_session()
        st.session_state.notice = ("error", str(exc))
        try:
            refresh_history(session)
            refresh_pending(session)
        except SupportAPIError as refresh_error:
            if refresh_error.status_code == 401:
                expire_session()
            st.session_state.notice = ("error", str(refresh_error))
    st.rerun()


if "session" not in st.session_state:
    render_sign_in()
    st.stop()

render_chat()
