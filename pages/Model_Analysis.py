import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Model Analysis", page_icon="🤖", layout="wide")

st.title("🤖 Gensim LDA Model Analysis")

# Load model information
try:
    from pipeline.topic_modelling import LDATopicModelService
    service = LDATopicModelService()
    
    # Model Overview
    st.subheader("📊 Model Overview")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Model Type", "Gensim LDA")
    with col2:
        st.metric("Number of Topics", service.model.num_topics)
    with col3:
        st.metric("Dictionary Size", f"{len(service.dictionary):,}")
    with col4:
        st.metric("Corpus Size", f"{len(service.corpus):,}")
    
    # Topic Keywords Analysis
    st.subheader("🏷️ Topic Keywords")
    
    topic_data = []
    for topic_id in range(service.model.num_topics):
        try:
            topic_words = service.model.show_topic(topic_id, topn=10)
            keywords = [word for word, prob in topic_words]
            probabilities = [prob for word, prob in topic_words]
            
            topic_data.append({
                'topic_id': topic_id,
                'keywords': ', '.join(keywords[:5]),
                'top_word': keywords[0] if keywords else 'N/A',
                'top_word_prob': probabilities[0] if probabilities else 0
            })
        except Exception as e:
            st.error(f"Error loading topic {topic_id}: {e}")
    
    if topic_data:
        topic_df = pd.DataFrame(topic_data)
        st.dataframe(topic_df, use_container_width=True)
        
        # Topic word probability visualization
        fig = px.bar(topic_df, x='topic_id', y='top_word_prob',
                    title="Top Word Probability by Topic",
                    labels={'topic_id': 'Topic ID', 'top_word_prob': 'Probability'})
        st.plotly_chart(fig, use_container_width=True)
    
    # Recent Classifications with Database Data
    st.subheader("📈 Recent Classifications")
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            recent_query = """
            SELECT topic_id, COUNT(*) as count, AVG(confidence) as avg_confidence
            FROM topic_results 
            WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            GROUP BY topic_id
            ORDER BY count DESC
            """
            recent_df = pd.read_sql(recent_query, connection)
            
            if not recent_df.empty:
                # Add topic names
                recent_df['topic_name'] = recent_df['topic_id'].apply(lambda x: f"Topic_{x}")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    fig = px.pie(recent_df, values='count', names='topic_name',
                               title="Topic Distribution (Last 24h)")
                    st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    fig = px.bar(recent_df, x='topic_name', y='avg_confidence',
                               title="Average Confidence by Topic")
                    fig.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)
                    
                # Classification details table
                st.subheader("📋 Classification Summary")
                st.dataframe(recent_df, use_container_width=True)
            else:
                st.info("No recent classifications found")
                
    except Exception as e:
        st.error(f"Error loading recent classifications: {e}")
        
    # Model Performance Over Time
    st.subheader("📈 Model Performance Trends")
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            trend_query = """
            SELECT DATE(classification_timestamp) as date,
                   COUNT(*) as daily_classifications,
                   AVG(confidence) as avg_confidence,
                   COUNT(DISTINCT topic_id) as topics_used
            FROM topic_results 
            WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY DATE(classification_timestamp)
            ORDER BY date
            """
            trend_df = pd.read_sql(trend_query, connection)
            
            if not trend_df.empty:
                col1, col2 = st.columns(2)
                
                with col1:
                    fig = px.line(trend_df, x='date', y='daily_classifications',
                                title="Daily Classifications")
                    st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    fig = px.line(trend_df, x='date', y='avg_confidence',
                                title="Daily Average Confidence")
                    st.plotly_chart(fig, use_container_width=True)
                    
    except Exception as e:
        st.error(f"Error loading performance trends: {e}")
        
except Exception as e:
    st.error(f"Failed to load model: {e}")
    st.info("Make sure your Gensim LDA model is properly loaded")
