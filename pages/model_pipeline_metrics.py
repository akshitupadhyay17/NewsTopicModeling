import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

st.set_page_config(layout="wide", page_title="⚙️ Pipeline Metrics", page_icon="🛠️")
st.title("⚙️ Model & Pipeline Metrics Dashboard")

# --- Database Connection ---
try:
    db = st.secrets["database"]
    url = URL.create(
        drivername="mysql+pymysql",
        username=db["user"],
        password=db["password"],
        host=db["host"],
        port=db.get("port", 3306),
        database=db["database"]
    )
    engine = create_engine(url)
    
    # Test connection
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    
except Exception as e:
    st.error(f"❌ Database connection failed: {e}")
    st.stop()

# --- Load Batch Metrics ---
try:
    with engine.connect() as conn:
        # Check if batch_metrics has data
        count_result = conn.execute(text("SELECT COUNT(*) as count FROM batch_metrics"))
        batch_count = count_result.fetchone()[0]
        
        if batch_count > 0:
            df_batches = pd.read_sql("SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72", con=engine)
            df_batches['batch_start'] = pd.to_datetime(df_batches['batch_start'])
            df_batches['batch_end'] = pd.to_datetime(df_batches['batch_end'])
            
            st.success(f"✅ Loaded {len(df_batches)} batch records")
            
            # Display metrics
            latest = df_batches.iloc[0]
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Raw Articles", int(latest['raw_article_count']))
            col2.metric("Unique Articles", int(latest['unique_article_count']))
            col3.metric("Deduplication %", f"{latest['deduplication_percent']:.1f}%")
            col4.metric("Processing Time", f"{latest.get('lda_duration_sec', 0):.1f}s")
            
            # Add charts here
            
        else:
            st.info("📊 No pipeline metrics available yet. Start the scheduler to generate data.")
            
except Exception as e:
    st.error(f"❌ Error loading batch data: {e}")
