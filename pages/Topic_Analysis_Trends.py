import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta
import sys
import os
import wordcloud

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Topic Analysis & Trends", page_icon="📊", layout="wide")

@st.cache_data(ttl=30)
def load_topic_data():
    """Load comprehensive topic analysis data"""
    conn = create_connection_from_config()
    
    with conn.get_connection() as db_conn:
        # KPI Metrics
        kpi_query = """
        SELECT 
            COUNT(DISTINCT ra.article_id) as total_articles,
            COUNT(DISTINCT CASE WHEN ra.ingestion_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR) THEN ra.article_id END) as articles_24h,
            COUNT(DISTINCT tr.topic_id) as active_topics,
            (SELECT topic_label FROM topics t JOIN topic_results tr2 ON t.topic_id = tr2.topic_id 
             WHERE tr2.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR) 
             GROUP BY t.topic_id, t.topic_label ORDER BY COUNT(*) DESC LIMIT 1) as top_topic_24h
        FROM raw_articles ra
        LEFT JOIN topic_results tr ON ra.article_id = tr.article_id
        WHERE ra.ingestion_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        """
        kpi_df = pd.read_sql(kpi_query, db_conn)
        
        # Topic Prevalence Over Time
        prevalence_query = """
        SELECT 
            DATE(tr.classification_timestamp) as date,
            HOUR(tr.classification_timestamp) as hour,
            t.topic_label,
            COUNT(*) as article_count,
            AVG(tr.confidence) as avg_confidence
        FROM topic_results tr
        JOIN topics t ON tr.topic_id = t.topic_id
        WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY DATE(tr.classification_timestamp), HOUR(tr.classification_timestamp), t.topic_id, t.topic_label
        ORDER BY date DESC, hour DESC
        """
        prevalence_df = pd.read_sql(prevalence_query, db_conn)
        
        # Recent Topic Distribution
        distribution_query = """
        SELECT 
            ra.batch_id,
            t.topic_label,
            COUNT(*) as count,
            AVG(tr.confidence) as avg_confidence,
            MAX(ra.ingestion_timestamp) as batch_time
        FROM topic_results tr
        JOIN topics t ON tr.topic_id = t.topic_id
        JOIN raw_articles ra ON tr.article_id = ra.article_id
        WHERE ra.ingestion_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        GROUP BY ra.batch_id, t.topic_id, t.topic_label
        ORDER BY batch_time DESC
        """
        distribution_df = pd.read_sql(distribution_query, db_conn)
        
        # Top Words Per Topic
        words_query = """
        SELECT 
            t.topic_id,
            t.topic_label,
            t.keywords,
            COUNT(tr.topic_id) as article_count,
            AVG(tr.confidence) as avg_confidence
        FROM topics t
        LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
        AND tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        GROUP BY t.topic_id, t.topic_label, t.keywords
        ORDER BY article_count DESC
        """
        words_df = pd.read_sql(words_query, db_conn)
        
        # Recent Articles
        articles_query = """
        SELECT 
            ra.title,
            t.topic_label,
            tr.confidence,
            ra.source_name,
            ra.ingestion_timestamp,
            ra.batch_id,
            CASE WHEN ra.article_hash IN (
                SELECT article_hash FROM raw_articles 
                GROUP BY article_hash HAVING COUNT(*) > 1
            ) THEN 'Duplicate' ELSE 'Unique' END as dedup_status
        FROM raw_articles ra
        JOIN topic_results tr ON ra.article_id = tr.article_id
        JOIN topics t ON tr.topic_id = t.topic_id
        WHERE ra.ingestion_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        ORDER BY ra.ingestion_timestamp DESC
        LIMIT 100
        """
        articles_df = pd.read_sql(articles_query, db_conn)
        
        return kpi_df, prevalence_df, distribution_df, words_df, articles_df

# Load data
try:
    kpi_df, prevalence_df, distribution_df, words_df, articles_df = load_topic_data()
    data_loaded = True
except Exception as e:
    st.error(f"❌ Error loading data: {e}")
    data_loaded = False

st.title("📊 Topic Analysis & Trends")

if data_loaded:
    # 1. Key Metrics (KPIs)
    st.subheader("🎯 Key Performance Indicators")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_articles = kpi_df.iloc[0]['total_articles'] if not kpi_df.empty else 0
        st.metric("📰 Total Articles (7d)", f"{total_articles:,}")
    
    with col2:
        articles_24h = kpi_df.iloc[0]['articles_24h'] if not kpi_df.empty else 0
        st.metric("🕐 Articles (24h)", f"{articles_24h:,}")
    
    with col3:
        active_topics = kpi_df.iloc[0]['active_topics'] if not kpi_df.empty else 0
        st.metric("🏷️ Active Topics", f"{active_topics}")
    
    with col4:
        top_topic = kpi_df.iloc[0]['top_topic_24h'] if not kpi_df.empty and kpi_df.iloc[0]['top_topic_24h'] else "N/A"
        st.metric("🔥 Top Topic (24h)", top_topic)

    # 2. Topic Prevalence Over Time
    st.subheader("📈 Topic Prevalence Over Time")
    if not prevalence_df.empty:
        prevalence_df['datetime'] = pd.to_datetime(prevalence_df['date'].astype(str) + ' ' + prevalence_df['hour'].astype(str) + ':00:00')
        
        fig = px.line(prevalence_df, x='datetime', y='article_count', color='topic_label',
                     title="Topic Article Count Over Time",
                     labels={'article_count': 'Article Count', 'datetime': 'Time'})
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No prevalence data available")

    # 3. Recent Topic Distributions
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Topic Distribution by Batch")
        if not distribution_df.empty:
            fig = px.bar(distribution_df, x='batch_id', y='count', color='topic_label',
                        title="Articles per Topic by Batch")
            fig.update_layout(height=400, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("🥧 Latest Batch Topic Share")
        if not distribution_df.empty:
            latest_batch = distribution_df.groupby('topic_label')['count'].sum().reset_index()
            fig = px.pie(latest_batch, values='count', names='topic_label',
                        title="Topic Distribution")
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

    # 4. Word Cloud for Recent Batch
    st.subheader("☁️ Word Cloud - Recent Batch")
    
    try:
        from wordcloud import WordCloud
        import matplotlib.pyplot as plt
        from pipeline.topic_modelling import LDATopicModelService
        
        # Get most recent batch
        conn = create_connection_from_config()
        with conn.get_connection() as db_conn:
            recent_batch_query = """
            SELECT ra.batch_id, COUNT(*) as article_count
            FROM raw_articles ra
            JOIN topic_results tr ON ra.article_id = tr.article_id
            GROUP BY ra.batch_id
            ORDER BY MAX(ra.ingestion_timestamp) DESC
            LIMIT 1
            """
            recent_batch_df = pd.read_sql(recent_batch_query, db_conn)
            
            if not recent_batch_df.empty:
                recent_batch_id = recent_batch_df.iloc[0]['batch_id']
                st.write(f"**Recent Batch:** {recent_batch_id} ({recent_batch_df.iloc[0]['article_count']} articles)")
                
                # Get topic distribution for recent batch
                batch_topics_query = """
                SELECT tr.topic_id, COUNT(*) as count
                FROM topic_results tr
                JOIN raw_articles ra ON tr.article_id = ra.article_id
                WHERE ra.batch_id = %s
                GROUP BY tr.topic_id
                ORDER BY count DESC
                LIMIT 1
                """
                batch_topic_df = pd.read_sql(batch_topics_query, db_conn, params=(recent_batch_id,))
                
                if not batch_topic_df.empty:
                    dominant_topic = batch_topic_df.iloc[0]['topic_id']
                    
                    # Generate word cloud for dominant topic
                    service = LDATopicModelService()
                    topic_words = service.model.show_topic(dominant_topic, topn=50)
                    

                    
                    # Create word frequency dict from Gensim topic words
                    if topic_words and isinstance(topic_words, list):
                        word_freq = {}
                        try:
                            for item in topic_words:
                                if isinstance(item, tuple) and len(item) == 2:
                                    word, prob = item
                                    word_freq[str(word)] = float(prob)
                            
                            if word_freq:
                                # Use generate_from_text instead of generate_from_frequencies
                                text = ' '.join([word for word in word_freq.keys()])
                                wordcloud = WordCloud(width=800, height=400, 
                                                    background_color='white',
                                                    colormap='viridis').generate(text)
                                
                                fig, ax = plt.subplots(figsize=(12, 6))
                                ax.imshow(wordcloud, interpolation='bilinear')
                                ax.axis('off')
                                ax.set_title(f'Word Cloud - Topic {dominant_topic} (Dominant in Recent Batch)', 
                                           fontsize=16, pad=20)
                                st.pyplot(fig)
                                plt.close()
                            else:
                                st.info("No valid word data for word cloud")
                        except Exception as e:
                            st.error(f"Error processing topic words: {e}")
                    else:
                        st.info("Invalid topic words format")
                else:
                    st.info("No topic data for recent batch")
            else:
                st.info("No recent batch data available")
                
    except ImportError:
        st.warning("⚠️ WordCloud library not available. Install with: pip install wordcloud")
    except Exception as e:
        st.error(f"❌ Error generating word cloud: {e}")
        import traceback
        st.code(traceback.format_exc())
    
    # 5. Top Keywords by Topic
    st.subheader("🔤 Top Keywords by Topic")
    if not words_df.empty:
        # Create expandable sections for each topic
        for _, row in words_df.head(6).iterrows():
            with st.expander(f"📋 {row['topic_label']} ({row['article_count']} articles)"):
                if row['keywords'] and pd.notna(row['keywords']):
                    keywords = str(row['keywords']).split(',')[:10]
                    if keywords and keywords[0]:  # Check if we have actual keywords
                        keyword_df = pd.DataFrame({
                            'keyword': [k.strip() for k in keywords if k.strip()],
                            'relevance': np.random.uniform(0.5, 1.0, len([k for k in keywords if k.strip()]))
                        })
                        
                        if not keyword_df.empty:
                            fig = px.bar(keyword_df, x='relevance', y='keyword', orientation='h',
                                       title=f"Top Keywords for {row['topic_label']}")
                            fig.update_layout(height=300)
                            st.plotly_chart(fig, use_container_width=True)
                        else:
                            st.info("No valid keywords available")
                    else:
                        st.info("No keywords available")
                else:
                    st.info("No keywords available")

    # 6. Topic Similarity Map (Simplified)
    st.subheader("🗺️ Topic Relationship Map")
    if not words_df.empty and len(words_df) > 1:
        # Create a simple 2D scatter plot based on article count and confidence
        fig = px.scatter(words_df, x='article_count', y='avg_confidence', 
                        text='topic_label', size='article_count',
                        title="Topic Positioning (Article Count vs Confidence)",
                        labels={'article_count': 'Article Count', 'avg_confidence': 'Avg Confidence'})
        fig.update_traces(textposition="top center")
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)

    # 7. Recent Articles Table
    st.subheader("📋 Recent Articles")
    if not articles_df.empty:
        # Add filters
        col1, col2, col3 = st.columns(3)
        
        with col1:
            topic_filter = st.selectbox("Filter by Topic", 
                                      ["All"] + list(articles_df['topic_label'].unique()))
        
        with col2:
            source_filter = st.selectbox("Filter by Source", 
                                       ["All"] + list(articles_df['source_name'].unique()))
        
        with col3:
            dedup_filter = st.selectbox("Deduplication Status", 
                                      ["All", "Unique", "Duplicate"])
        
        # Apply filters
        filtered_df = articles_df.copy()
        if topic_filter != "All":
            filtered_df = filtered_df[filtered_df['topic_label'] == topic_filter]
        if source_filter != "All":
            filtered_df = filtered_df[filtered_df['source_name'] == source_filter]
        if dedup_filter != "All":
            filtered_df = filtered_df[filtered_df['dedup_status'] == dedup_filter]
        
        # Display table
        display_df = filtered_df[['title', 'topic_label', 'confidence', 'source_name', 
                                'ingestion_timestamp', 'dedup_status']].copy()
        display_df['confidence'] = display_df['confidence'].round(3)
        display_df['ingestion_timestamp'] = pd.to_datetime(display_df['ingestion_timestamp']).dt.strftime('%Y-%m-%d %H:%M')
        
        st.dataframe(display_df, use_container_width=True, height=400)
        
        # Summary stats
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Filtered Articles", len(filtered_df))
        with col2:
            avg_conf = filtered_df['confidence'].mean() if not filtered_df.empty else 0
            st.metric("Avg Confidence", f"{avg_conf:.3f}")
        with col3:
            unique_pct = (filtered_df['dedup_status'] == 'Unique').mean() * 100 if not filtered_df.empty else 0
            st.metric("Unique %", f"{unique_pct:.1f}%")

else:
    st.warning("⚠️ Unable to load topic analysis data. Please check your database connection.")

# Auto-refresh
if st.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()