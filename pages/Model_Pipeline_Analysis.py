import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Model & Pipeline Analysis", page_icon="⚙️", layout="wide")

@st.cache_data(ttl=30)
def load_comprehensive_data():
    """Load all model and pipeline data"""
    conn = create_connection_from_config()
    
    with conn.get_connection() as db_conn:
        # Model Performance Metrics
        model_query = """
        SELECT 
            DATE(tr.classification_timestamp) as date,
            COUNT(*) as classifications,
            AVG(tr.confidence) as avg_confidence,
            MIN(tr.confidence) as min_confidence,
            MAX(tr.confidence) as max_confidence,
            COUNT(DISTINCT tr.topic_id) as topics_used,
            SUM(CASE WHEN tr.confidence >= 0.8 THEN 1 ELSE 0 END) as high_confidence_count,
            SUM(CASE WHEN tr.confidence < 0.3 THEN 1 ELSE 0 END) as low_confidence_count
        FROM topic_results tr
        WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY DATE(tr.classification_timestamp)
        ORDER BY date DESC
        """
        model_df = pd.read_sql(model_query, db_conn)
        
        # Pipeline Metrics
        pipeline_query = """
        SELECT 
            batch_id, batch_start, batch_end,
            raw_article_count, unique_article_count, deduplication_percent,
            preprocessing_duration_sec, lda_duration_sec,
            TIMESTAMPDIFF(SECOND, batch_start, batch_end) as total_duration_sec,
            CASE WHEN batch_end IS NOT NULL THEN 'Completed' ELSE 'Failed' END as status
        FROM batch_metrics
        WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        ORDER BY batch_start DESC
        """
        pipeline_df = pd.read_sql(pipeline_query, db_conn)
        
        # Topic Distribution
        topic_dist_query = """
        SELECT t.topic_id, t.topic_label, t.keywords,
               COUNT(tr.topic_id) as article_count,
               AVG(tr.confidence) as avg_confidence
        FROM topics t
        LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
        AND tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY t.topic_id, t.topic_label, t.keywords
        ORDER BY article_count DESC
        """
        topic_dist_df = pd.read_sql(topic_dist_query, db_conn)
        
        # Error Analysis
        error_query = """
        SELECT batch_id, batch_start,
               CASE 
                   WHEN batch_end IS NULL THEN 'Processing Failed'
                   WHEN preprocessing_duration_sec IS NULL THEN 'Preprocessing Failed'
                   WHEN lda_duration_sec IS NULL THEN 'Modeling Failed'
                   ELSE 'Success'
               END as error_type,
               raw_article_count, unique_article_count
        FROM batch_metrics
        WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        ORDER BY batch_start DESC
        """
        error_df = pd.read_sql(error_query, db_conn)
        
        return model_df, pipeline_df, topic_dist_df, error_df

# Load data
try:
    model_df, pipeline_df, topic_dist_df, error_df = load_comprehensive_data()
    data_loaded = True
except Exception as e:
    st.error(f"❌ Error loading data: {e}")
    data_loaded = False

st.title("⚙️ Model & Pipeline Analysis")

if data_loaded:
    # === MODEL OVERVIEW SECTION ===
    st.header("🤖 Model Overview")
    
    # Model Information
    try:
        from pipeline.topic_modelling import LDATopicModelService
        service = LDATopicModelService()
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Model Type", "Gensim LDA")
        with col2:
            st.metric("Topics", service.model.num_topics)
        with col3:
            st.metric("Dictionary Size", f"{len(service.dictionary):,}")
        with col4:
            st.metric("Corpus Size", f"{len(service.corpus):,}")
    except Exception as e:
        st.error(f"Model loading error: {e}")
    
    # === PIPELINE HEALTH SECTION ===
    st.header("🏥 Pipeline Health")
    
    if not pipeline_df.empty:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Batches (7d)", len(pipeline_df))
        with col2:
            success_rate = (pipeline_df['status'] == 'Completed').mean() * 100
            st.metric("Success Rate", f"{success_rate:.1f}%")
        with col3:
            avg_articles = pipeline_df['raw_article_count'].mean()
            st.metric("Avg Articles/Batch", f"{avg_articles:.0f}")
        with col4:
            avg_dedup = pipeline_df['deduplication_percent'].fillna(0).mean()
            st.metric("Avg Deduplication", f"{avg_dedup:.1f}%")

    # === MODEL PERFORMANCE TRENDS ===
    st.header("📈 Model Performance Trends")
    
    if not model_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            fig = px.line(model_df, x='date', y='avg_confidence',
                         title="Average Classification Confidence",
                         markers=True)
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=model_df['date'], y=model_df['high_confidence_count'],
                               name='High Confidence (≥0.8)', marker_color='green'))
            fig.add_trace(go.Bar(x=model_df['date'], y=model_df['low_confidence_count'],
                               name='Low Confidence (<0.3)', marker_color='red'))
            fig.update_layout(title="Classification Quality Distribution", height=350,
                            barmode='group')
            st.plotly_chart(fig, use_container_width=True)

    # === PIPELINE PROCESSING TIMELINE ===
    st.header("⏱️ Pipeline Processing Timeline")
    
    if not pipeline_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            # Duration chart
            fig = go.Figure()
            fig.add_trace(go.Bar(x=pipeline_df['batch_id'], 
                               y=pipeline_df['preprocessing_duration_sec'].fillna(0).infer_objects(copy=False),
                               name='Preprocessing', marker_color='lightblue'))
            fig.add_trace(go.Bar(x=pipeline_df['batch_id'], 
                               y=pipeline_df['lda_duration_sec'].fillna(0).infer_objects(copy=False),
                               name='Topic Modeling', marker_color='orange'))
            fig.update_layout(title="Processing Duration by Batch", height=400, 
                            barmode='group', xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Articles chart
            fig = go.Figure()
            fig.add_trace(go.Bar(x=pipeline_df['batch_id'], y=pipeline_df['raw_article_count'],
                               name='Raw Articles', marker_color='lightgreen'))
            fig.add_trace(go.Bar(x=pipeline_df['batch_id'], y=pipeline_df['unique_article_count'],
                               name='Unique Articles', marker_color='darkgreen'))
            fig.update_layout(title="Articles Processed by Batch", height=400, 
                            barmode='group', xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

    # === TOPIC ANALYSIS ===
    st.header("🏷️ Topic Analysis")
    
    if not topic_dist_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            # Topic distribution
            fig = px.bar(topic_dist_df.head(8), x='topic_label', y='article_count',
                        title="Topic Distribution (Last 7 Days)")
            fig.update_layout(height=350, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Topic confidence
            fig = px.bar(topic_dist_df.head(8), x='topic_label', y='avg_confidence',
                        title="Average Confidence by Topic")
            fig.update_layout(height=350, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

    # === ERROR ANALYSIS ===
    st.header("🚨 Error Analysis")
    
    if not error_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            error_counts = error_df['error_type'].value_counts()
            fig = px.pie(values=error_counts.values, names=error_counts.index,
                        title="Batch Status Distribution")
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Recent Issues")
            failed_batches = error_df[error_df['error_type'] != 'Success'].head(5)
            if not failed_batches.empty:
                display_errors = failed_batches[['batch_id', 'error_type', 'batch_start', 'raw_article_count']]
                display_errors['batch_start'] = pd.to_datetime(display_errors['batch_start']).dt.strftime('%Y-%m-%d %H:%M')
                st.dataframe(display_errors, use_container_width=True)
            else:
                st.success("✅ No recent errors found!")

    # === DEDUPLICATION EFFECTIVENESS ===
    st.header("🔄 Deduplication & Throughput")
    
    if not pipeline_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            fig = px.line(pipeline_df, x='batch_start', y='deduplication_percent',
                         title="Deduplication Rate Over Time", markers=True)
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Calculate throughput
            pipeline_clean = pipeline_df.copy()
            pipeline_clean = pipeline_clean.copy()
            pipeline_clean.loc[:, 'preprocessing_throughput'] = pipeline_clean.apply(
                lambda x: x['unique_article_count'] / x['preprocessing_duration_sec'] 
                if pd.notna(x['preprocessing_duration_sec']) and x['preprocessing_duration_sec'] > 0 else 0, axis=1
            )
            
            fig = px.scatter(pipeline_clean, x='unique_article_count', y='preprocessing_throughput',
                           title="Processing Throughput vs Batch Size",
                           labels={'preprocessing_throughput': 'Articles/Second'})
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)

    # === BATCH SUMMARY TABLE ===
    st.header("📋 Batch Processing Summary")
    
    if not pipeline_df.empty:
        display_pipeline = pipeline_df.copy()
        display_pipeline['batch_start'] = pd.to_datetime(display_pipeline['batch_start']).dt.strftime('%Y-%m-%d %H:%M')
        display_pipeline['batch_end'] = pd.to_datetime(display_pipeline['batch_end'], errors='coerce').dt.strftime('%Y-%m-%d %H:%M')
        display_pipeline['preprocessing_duration_sec'] = display_pipeline['preprocessing_duration_sec'].fillna(0).infer_objects(copy=False).round(1)
        display_pipeline['lda_duration_sec'] = display_pipeline['lda_duration_sec'].fillna(0).infer_objects(copy=False).round(1)
        display_pipeline['deduplication_percent'] = display_pipeline['deduplication_percent'].fillna(0).infer_objects(copy=False).round(1)
        
        display_cols = ['batch_id', 'batch_start', 'status', 'raw_article_count', 
                       'unique_article_count', 'deduplication_percent',
                       'preprocessing_duration_sec', 'lda_duration_sec']
        
        st.dataframe(display_pipeline[display_cols], use_container_width=True, height=300)

else:
    st.warning("⚠️ Unable to load model and pipeline data. Please check your database connection.")

# Auto-refresh
if st.button("🔄 Refresh Analysis"):
    st.cache_data.clear()
    st.rerun()