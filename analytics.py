import uuid
from typing import Optional

import streamlit as st
from supabase import create_client, Client


@st.cache_resource
def get_supabase() -> Client:
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"],
    )


def init_analytics():
    if "analytics_session_id" not in st.session_state:
        st.session_state.analytics_session_id = str(uuid.uuid4())

    if "visit_logged" not in st.session_state:
        log_event("app_visit")
        st.session_state.visit_logged = True


def log_event(event_name: str, metadata: Optional[dict] = None):
    supabase = get_supabase()

    row = {
        "session_id": st.session_state.analytics_session_id,
        "event_name": event_name,
        "metadata": metadata or {},
    }

    response = supabase.table("events").insert(row).execute()

    # optional debug
    if hasattr(response, "error") and response.error:
        st.error(response.error)