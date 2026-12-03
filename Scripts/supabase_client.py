
"""Supabase connection and Streamlit authentication helpers."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from supabase import create_client


# --------------------------------------------------
# ENVIRONMENT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load local .env file when running in VS Code.
load_dotenv(PROJECT_ROOT / ".env")


def get_setting(name):
    """Read settings from Streamlit Secrets or environment variables."""

    # Streamlit Cloud Secrets
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""

    # Local .env or Render environment variables
    return str(value or os.getenv(name, "")).strip()


SUPABASE_URL = get_setting("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = get_setting("SUPABASE_PUBLISHABLE_KEY")


# --------------------------------------------------
# SUPABASE CLIENT
# --------------------------------------------------

def _new_client():

    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        st.error(
            "Supabase credentials are missing. "
            "Configure SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY "
            "in your .env file or deployment environment variables."
        )
        st.stop()

    return create_client(
        SUPABASE_URL,
        SUPABASE_PUBLISHABLE_KEY
    )


def get_supabase_client():
    """Return a Supabase client for the current Streamlit session."""

    if "supabase_client_instance" not in st.session_state:
        st.session_state.supabase_client_instance = _new_client()

    client = st.session_state.supabase_client_instance

    saved = st.session_state.get("supabase_auth_tokens")

    if saved:
        try:
            client.auth.set_session(
                saved["access_token"],
                saved["refresh_token"]
            )

        except Exception:
            st.session_state.pop("supabase_auth_tokens", None)
            st.session_state.pop("authenticated", None)
            st.session_state.pop("auth_user_id", None)
            st.session_state.pop("auth_email", None)

    return client


# --------------------------------------------------
# USER INFORMATION
# --------------------------------------------------

def current_user_id():
    return st.session_state.get("auth_user_id")


# --------------------------------------------------
# SESSION MANAGEMENT
# --------------------------------------------------

def _store_session(session):

    st.session_state.supabase_auth_tokens = {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
    }

    st.session_state.auth_user_id = session.user.id
    st.session_state.auth_email = session.user.email or "Student"
    st.session_state.authenticated = True


def logout():

    client = st.session_state.get("supabase_client_instance")

    if client:
        try:
            client.auth.sign_out()
        except Exception:
            pass

    for key in (
        "supabase_auth_tokens",
        "auth_user_id",
        "auth_email",
        "authenticated",
        "supabase_client_instance"
    ):
        st.session_state.pop(key, None)


# --------------------------------------------------
# LOGIN AND REGISTRATION
# --------------------------------------------------

def render_auth():
    """Display login and account registration screens."""

    if (
        st.session_state.get("authenticated")
        and st.session_state.get("auth_user_id")
    ):
        try:
            get_supabase_client()

            if st.session_state.get("authenticated"):
                return

        except Exception:
            pass

    st.title("🧠 FlashcardGeniusAI")

    st.subheader("Sign in to your personal learning workspace")

    st.caption(
        "Create an account or sign in. "
        "Your flashcards and learning records are private to your account."
    )

    client = get_supabase_client()

    login_tab, signup_tab = st.tabs(
        ["Login", "Create account"]
    )

    # --------------------------------------------------
    # LOGIN
    # --------------------------------------------------

    with login_tab:

        with st.form("login_form"):

            email = st.text_input(
                "Email address",
                key="login_email"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            submitted = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if submitted:

            if not email.strip() or not password:

                st.warning(
                    "Enter both your email and password."
                )

            else:

                try:

                    result = client.auth.sign_in_with_password({
                        "email": email.strip(),
                        "password": password
                    })

                    if result.session:

                        _store_session(result.session)

                        st.success("Login successful.")

                        st.rerun()

                    else:

                        st.error(
                            "Login did not return an active session. "
                            "Check your Supabase Auth settings."
                        )

                except Exception as exc:

                    st.error(f"Login failed: {exc}")

    # --------------------------------------------------
    # SIGN UP
    # --------------------------------------------------

    with signup_tab:

        with st.form("signup_form"):

            new_email = st.text_input(
                "Email address",
                key="signup_email"
            )

            new_password = st.text_input(
                "Password (at least 6 characters)",
                type="password",
                key="signup_password"
            )

            confirm = st.text_input(
                "Confirm password",
                type="password",
                key="signup_confirm"
            )

            create = st.form_submit_button(
                "Create account",
                use_container_width=True
            )

        if create:

            if not new_email.strip() or len(new_password) < 6:

                st.warning(
                    "Enter a valid email and a password "
                    "with at least 6 characters."
                )

            elif new_password != confirm:

                st.warning(
                    "The passwords do not match."
                )

            else:

                try:

                    result = client.auth.sign_up({
                        "email": new_email.strip(),
                        "password": new_password
                    })

                    if result.session:

                        _store_session(result.session)

                        st.success(
                            "Account created successfully."
                        )

                        st.rerun()

                    else:

                        st.success(
                            "Account created. Check your email "
                            "to confirm the account, then log in."
                        )

                except Exception as exc:

                    st.error(
                        f"Account creation failed: {exc}"
                    )

    st.info(
        "Authentication is provided by Supabase. "
        "Your password is never stored by this application."
    )
    
