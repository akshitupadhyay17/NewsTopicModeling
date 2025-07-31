import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Performance Metrics", page_icon="⚡", layout="wide")

st.title("⚡ Performance Metrics Dashboard")

@st.cache_data(ttl=30)
def load_performance_data():
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            # Performance over time
            perf_query = """
            SELECT batch_id, batch_start, batch_end,
                   raw_article_count, unique_article_count,
                   preprocessing_duration_sec, lda_duration_sec,
                   TIMESTAMPDIFF(SECOND, batch_start, batch_end) as total_duration
            FROM batch_metrics 
            WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            AND batch_end IS NOT NULL
            ORDER BY batch_start DESC
            """
            perf_df = pd.read_sql(perf_query, connection)
            
            # Error rates
            error_query = """
            SELECT DATE(batch_start) as date,
                   COUNT(*) as total_batches,
                   SUM(CASE WHEN batch_end IS NULL THEN 1 ELSE 0 END) as failed_batches
            FROM batch_metrics
            WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY DATE(batch_start)
            ORDER BY date DESC
            """
            error_df = pd.read_sql(error_query, connection)
            
            return perf_df, error_df
    except Exception as e:
        st.error(f"❌ Error loading performance data: {e}")
        return pd.DataFrame(), pd.DataFrame()

perf_df, error_df = load_performance_data()

# Key Performance Indicators
if not perf_df.empty:
    col1, col2, col3, col4 = st.columns(4)
    
    avg_preprocessing = perf_df['preprocessing_duration_sec'].mean()
    avg_modeling = perf_df['lda_duration_sec'].mean()
    avg_throughput = perf_df['unique_article_count'].mean()
    success_rate = len(perf_df[perf_df['batch_end'].notna()]) / len(perf_df) * 100
    
    with col1:
        st.metric("⏱️ Avg Preprocessing", f"{avg_preprocessing:.1f}s")
    with col2:
        st.metric("🧠 Avg Modeling", f"{avg_modeling:.1f}s")
    with col3:
        st.metric("📊 Avg Throughput", f"{avg_throughput:.0f} articles")
    with col4:
        st.metric("✅ Success Rate", f"{success_rate:.1f}%")

# Performance Charts
col1, col2 = st.columns(2)

with col1:
    st.subheader("⏱️ Processing Duration Trends")
    if not perf_df.empty:
        perf_df['batch_start'] = pd.to_datetime(perf_df['batch_start'])
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=perf_df['batch_start'], 
                               y=perf_df['preprocessing_duration_sec'],
                               mode='lines+markers', name='Preprocessing'))
        fig.add_trace(go.Scatter(x=perf_df['batch_start'], 
                               y=perf_df['lda_duration_sec'],
                               mode='lines+markers', name='Topic Modeling'))
        fig.update_layout(title="Processing Duration Over Time", height=400)
        st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("📈 Throughput Analysis")
    if not perf_df.empty:
        # Remove trendline to avoid statsmodels dependency
        fig = px.scatter(perf_df, x='unique_article_count', y='total_duration',
                        title="Articles vs Total Processing Time")
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

# Error Rate Analysis
st.subheader("🚨 Error Rate Analysis")
if not error_df.empty:
    error_df['error_rate'] = (error_df['failed_batches'] / error_df['total_batches']) * 100
    
    fig = px.line(error_df, x='date', y='error_rate',
                 title="Daily Error Rate (%)", markers=True)
    fig.update_layout(height=300)
    st.plotly_chart(fig, use_container_width=True)

# Performance Table
st.subheader("📋 Recent Performance Data")
if not perf_df.empty:
    display_df = perf_df.head(15).copy()
    display_df['batch_start'] = display_df['batch_start'].dt.strftime('%Y-%m-%d %H:%M:%S')
    st.dataframe(display_df, use_container_width=True)

# Model Performance Section
st.subheader("🤖 Model Performance")
if not perf_df.empty:
    col1, col2 = st.columns(2)
    
    with col1:
        # Topic distribution consistency
        try:
            conn = create_connection_from_config()
            with conn.get_connection() as connection:
                topic_dist_query = """
                SELECT topic_id, COUNT(*) as count, AVG(confidence) as avg_conf
                FROM topic_results 
                WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                GROUP BY topic_id
                ORDER BY count DESC
                """
                topic_dist_df = pd.read_sql(topic_dist_query, connection)
                
                if not topic_dist_df.empty:
                    # Add topic names
                    topic_dist_df['topic_name'] = topic_dist_df['topic_id'].apply(lambda x: f"Topic_{x}")
                    
                    fig = px.bar(topic_dist_df, x='topic_name', y='count',
                               title="Topic Distribution (Last 7 Days)")
                    fig.update_layout(height=300, xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
            st.error(f"Error loading topic distribution: {e}")
    
    with col2:
        # Confidence score trends
        try:
            conn = create_connection_from_config()
            with conn.get_connection() as connection:
                conf_query = """
                SELECT DATE(classification_timestamp) as date, 
                       AVG(confidence) as avg_confidence,
                       COUNT(*) as daily_count
                FROM topic_results 
                WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                GROUP BY DATE(classification_timestamp)
                ORDER BY date
                """
                conf_df = pd.read_sql(conf_query, connection)
                
                if not conf_df.empty:
                    fig = px.line(conf_df, x='date', y='avg_confidence',
                                title="Average Confidence Over Time",
                                hover_data=['daily_count'])
                    fig.update_layout(height=300)
                    st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
            st.error(f"Error loading confidence trends: {e}")

# Model Quality Metrics
st.subheader("📊 Model Quality Metrics")
try:
    conn = create_connection_from_config()
    with conn.get_connection() as connection:
        quality_query = """
        SELECT 
            COUNT(*) as total_classifications,
            AVG(confidence) as avg_confidence,
            MIN(confidence) as min_confidence,
            MAX(confidence) as max_confidence,
            COUNT(DISTINCT topic_id) as unique_topics,
            SUM(CASE WHEN confidence >= 0.7 THEN 1 ELSE 0 END) as high_confidence,
            SUM(CASE WHEN confidence < 0.3 THEN 1 ELSE 0 END) as low_confidence
        FROM topic_results 
        WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """
        quality_df = pd.read_sql(quality_query, connection)
        
        if not quality_df.empty:
            row = quality_df.iloc[0]
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("📊 Total Classifications", int(row['total_classifications']))
            with col2:
                st.metric("🎯 Avg Confidence", f"{row['avg_confidence']:.3f}")
            with col3:
                st.metric("✅ High Confidence", f"{int(row['high_confidence'])}")
            with col4:
                st.metric("⚠️ Low Confidence", f"{int(row['low_confidence'])}")
                
except Exception as e:
    st.error(f"Error loading quality metrics: {e}")

