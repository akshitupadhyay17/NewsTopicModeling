import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# --- Page Config ---
st.set_page_config(layout="wide", page_title="📊 Topic Analysis", page_icon="📊")
st.title("📊 Topic Analysis & Trends Dashboard")

# --- Database Connection Using Secrets ---
@st.cache_resource
def get_database_connection():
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
        engine = create_engine(url, pool_pre_ping=True)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        return engine
        
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        st.markdown("### 🔧 Troubleshooting:")
        st.markdown("1. Check if MySQL server is running")
        st.markdown("2. Verify credentials in `.streamlit/secrets.toml`")
        st.markdown("3. Ensure database `TopicModelingDB` exists")
        return None

engine = get_database_connection()
if engine is None:
    st.stop()

st.success("✅ Database connected successfully")

# --- Enhanced Data Loading ---
@st.cache_data(ttl=60)  # Cache for 1 minute
def load_dashboard_data():
    try:
        with engine.connect() as conn:
            # Check table counts
            tables = ["raw_articles", "topic_results", "topics", "batch_metrics"]
            table_counts = {}
            
            for table in tables:
                try:
                    result = conn.execute(text(f"SELECT COUNT(*) as count FROM {table}"))
                    table_counts[table] = result.fetchone()[0]
                except Exception as e:
                    table_counts[table] = 0
                    st.warning(f"⚠️ Table {table}: {e}")
            
            # Load topic data if available
            df_topics = pd.DataFrame()
            if table_counts.get("topic_results", 0) > 0 and table_counts.get("topics", 0) > 0:
                df_topics = pd.read_sql("""
                    SELECT tr.*, t.topic_label 
                    FROM topic_results tr 
                    JOIN topics t ON tr.topic_id = t.topic_id 
                    ORDER BY tr.classification_timestamp DESC 
                    LIMIT 1000
                """, con=engine)
            
            return table_counts, df_topics
            
    except Exception as e:
        st.error(f"❌ Error loading data: {e}")
        return {}, pd.DataFrame()

# Load data
table_counts, df_topics = load_dashboard_data()

# --- Display Status ---
st.subheader("📊 Database Status")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Raw Articles", table_counts.get("raw_articles", 0))
col2.metric("Topic Results", table_counts.get("topic_results", 0))
col3.metric("Topics", table_counts.get("topics", 0))
col4.metric("Batch Metrics", table_counts.get("batch_metrics", 0))

# --- Conditional Content ---
if not df_topics.empty:
    st.success(f"✅ Loaded {len(df_topics)} topic results")
    
    # Add your visualization code here
    st.subheader("📈 Topic Distribution")
    topic_counts = df_topics['topic_label'].value_counts()
    fig = px.bar(x=topic_counts.index, y=topic_counts.values, 
                 title="Articles per Topic")
    st.plotly_chart(fig, use_container_width=True)
    
else:
    st.warning("⚠️ No topic data available yet.")
    
    # Show actionable guidance
    st.markdown("### 🚀 Start Data Collection")
    
    if st.button("🔄 Check Scheduler Status"):
        st.rerun()
    
    if table_counts.get("raw_articles", 0) == 0:
        st.info("📡 **Step 1:** Start news fetching")
        st.code("python schedular/schedul_task.py")
    elif table_counts.get("topic_results", 0) == 0:
        st.info("🧠 **Step 2:** Waiting for topic modeling to complete...")
    
    # Manual trigger option
    st.markdown("### 🔧 Manual Operations")
    if st.button("📡 Fetch News Now"):
        try:
            from pipeline.fetch_news import TimestampBasedNewsIngestion
            from database.sql_connection import create_connection_from_config
            
            api_key = st.secrets.get("NEWS_API_KEY")
            if api_key:
                conn = create_connection_from_config()
                ingestor = TimestampBasedNewsIngestion(api_key, conn)
                
                with st.spinner("📡 Fetching latest news..."):
                    articles, batch_id = ingestor.fetch_latest_articles()
                    if articles:
                        count = ingestor.store_raw_articles(articles)
                        st.success(f"✅ Fetched {count} articles in batch {batch_id}")
                        st.rerun()
                    else:
                        st.info("📭 No new articles available")
            else:
                st.error("❌ NEWS_API_KEY not configured in secrets")
                
        except Exception as e:
            st.error(f"❌ Manual fetch failed: {e}")
