import streamlit as st
import pandas as pd
from database.sql_connection import create_connection_from_config
from utils.file_utils import get_last_batch_id

st.title("🧪 Test Dashboard")

# Test database
try:
    conn = create_connection_from_config()
    db_status = "✅ Connected" if conn.test_connection() else "❌ Disconnected"
except Exception as e:
    db_status = f"❌ Error: {str(e)[:50]}"

# Test batch ID
batch_id = get_last_batch_id()

# Display
col1, col2 = st.columns(2)
with col1:
    st.metric("Database", db_status)
with col2:
    st.metric("Last Batch", batch_id or "None")

st.success("✅ Test app working!")