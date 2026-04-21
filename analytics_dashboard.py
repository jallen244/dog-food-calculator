import pandas as pd
import streamlit as st
from supabase import create_client


@st.cache_resource
def get_supabase():
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"],
    )


def load_events():
    supabase = get_supabase()

    response = (
        supabase
        .table("events")
        .select("*")
        .order("ts", desc=True)
        .limit(5000)
        .execute()
    )

    data = response.data or []

    df = pd.DataFrame(data)

    if not df.empty:
        df["ts"] = pd.to_datetime(df["ts"])

    return df