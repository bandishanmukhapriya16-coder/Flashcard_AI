
"""Supabase connection and Streamlit authentication helpers."""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_PUBLISHABLE_KEY = os.getenv(
    "SUPABASE_PUBLISHABLE_KEY", ""
).strip()


@st.cache_resource
def get_supabase_client() -> Client:
    """Create and cache the Supabase client."""

    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise RuntimeError(
            "Supabase credentials are missing. "
            "Configure SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY."
        )

    return create_client(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY)


def current_user_id():
    """Return the currently authenticated user's ID."""

    return st.session_state.get("user_id")


def render_auth():
    """Render registration and login forms."""

    try:
        supabase = get_supabase_client()
    except Exception as error:
        st.error(str(error))
        return False

    if current_user_id():
        return True

    st.title("FlashcardGeniusAI")
    st.subheader("Welcome! Please sign in or create an account.")

    login_tab, signup_tab = st.tabs(["Login", "Register"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input(
                "Password", type="password", key="login_password"
            )
            submitted = st.form_submit_button("Login")

            if submitted:
                try:
                    response = supabase.auth.sign_in_with_password({
                        "email": email.strip(),
                        "password": password
                    })

                    user = response.user

                    if user:
                        st.session_state["user_id"] = user.id
                        st.session_state["user_email"] = user.email
                        st.success("Login successful!")
                        st.rerun()
                    else:
                        st.error("Login failed. Please try again.")

                except Exception as error:
                    st.error(f"Login failed: {error}")

    with signup_tab:
        with st.form("signup_form"):
            email = st.text_input("Email", key="signup_email")
            password = st.text_input(
                "Password", type="password", key="signup_password"
            )
            confirm_password = st.text_input(
                "Confirm password", type="password"
            )
            submitted = st.form_submit_button("Create account")

            if submitted:
                if password != confirm_password:
                    st.error("Passwords do not match.")
                elif len(password) < 6:
                    st.error("Password must contain at least 6 characters.")
                else:
                    try:
                        response = supabase.auth.sign_up({
                            "email": email.strip(),
                            "password": password
                        })

                        if response.user:
                            if response.session:
                                st.session_state["user_id"] = response.user.id
                                st.session_state["user_email"] = (
                                    response.user.email
                                )
                                st.success("Account created successfully!")
                                st.rerun()
                            else:
                                st.success(
                                    "Account created. Check your email "
                                    "to confirm your account, then log in."
                                )
                        else:
                            st.error("Registration could not be completed.")

                    except Exception as error:
                        st.error(f"Registration failed: {error}")

    return bool(current_user_id())


def logout():
    """Sign out the current user."""

    try:
        get_supabase_client().auth.sign_out()
    except Exception:
        pass

    st.session_state.pop("user_id", None)
    st.session_state.pop("user_email", None)
    st.rerun()
