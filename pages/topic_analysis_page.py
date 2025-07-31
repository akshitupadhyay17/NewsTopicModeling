import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
import os

# Only import WordCloud if you're using the first fix
try:
    from wordcloud import WordCloud
    import matplotlib.pyplot as plt
    WORDCLOUD_AVAILABLE = True
except ImportError:
    WORDCLOUD_AVAILABLE = False
    st.warning("⚠️ WordCloud not available. Install with: pip install wordcloud")

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Topic Analysis", page_icon="🧠", layout="wide")

st.title("🧠 Topic Analysis Dashboard")

@st.cache_data(ttl=30)
def load_topic_data():
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            # Topic results with article details - Remove keywords column
            results_query = """
            SELECT tr.topic_id, tr.confidence,
                   ra.title, ra.description, ra.source_name,
                   tr.classification_timestamp
            FROM topic_results tr
            JOIN raw_articles ra ON tr.article_id = ra.article_id
            WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            ORDER BY tr.classification_timestamp DESC
            LIMIT 500
            """
            results_df = pd.read_sql(results_query, connection)
            
            # Topic summary - Remove keywords column
            summary_query = """
            SELECT tr.topic_id, COUNT(*) as article_count,
                   AVG(tr.confidence) as avg_confidence
            FROM topic_results tr
            WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            GROUP BY tr.topic_id
            ORDER BY article_count DESC
            """
            summary_df = pd.read_sql(summary_query, connection)
            
            # Add topic names for Gensim model
            if not summary_df.empty:
                summary_df['topic_name'] = summary_df['topic_id'].apply(lambda x: f"Topic_{x}")
            
            return results_df, summary_df
            
    except Exception as e:
        st.error(f"Error loading topic data: {e}")
        return pd.DataFrame(), pd.DataFrame()

results_df, summary_df = load_topic_data()

# Topic Summary
st.subheader("📊 Topic Summary")
if not summary_df.empty:
    col1, col2 = st.columns(2)
    
    with col1:
        fig = px.bar(summary_df, x='topic_name', y='article_count',
                    title="Articles per Topic")
        fig.update_layout(height=400, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        fig = px.bar(summary_df, x='topic_name', y='avg_confidence',
                    title="Average Confidence by Topic")
        fig.update_layout(height=400, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No topic summary data available")

# Confidence Score Distribution
st.subheader("📈 Confidence Score Distribution")
if not results_df.empty:
    fig = px.histogram(results_df, x='confidence', nbins=20,
                      title="Distribution of Topic Classification Confidence")
    fig.update_layout(height=300)
    st.plotly_chart(fig, use_container_width=True)

# Word Clouds - Get keywords from Gensim model instead of database
st.subheader("☁️ Topic Word Clouds")
if not summary_df.empty:
    selected_topic = st.selectbox("Select Topic for Word Cloud", 
                                 summary_df['topic_name'].tolist())
    
    if selected_topic:
        # Extract topic ID from topic name (e.g., "Topic_0" -> 0)
        topic_id = int(selected_topic.split('_')[1])
        
        try:
            # Get keywords from Gensim model
            from pipeline.topic_modelling import LDATopicModelService
            service = LDATopicModelService()
            
            # Get topic words from the model
            topic_words = service.model.show_topic(topic_id, topn=20)
            keywords = ' '.join([word for word, prob in topic_words])
            
            if keywords:
                try:
                    wordcloud = WordCloud(width=800, height=400, 
                                        background_color='white').generate(keywords)
                    
                    fig, ax = plt.subplots(figsize=(10, 5))
                    ax.imshow(wordcloud, interpolation='bilinear')
                    ax.axis('off')
                    st.pyplot(fig)
                    
                    # Show top words with probabilities
                    st.subheader("🔤 Top Words for this Topic")
                    words_df = pd.DataFrame(topic_words, columns=['Word', 'Probability'])
                    st.dataframe(words_df.head(10), use_container_width=True)
                    
                except Exception as e:
                    st.error(f"❌ Error generating word cloud: {e}")
            else:
                st.warning("⚠️ No keywords available for this topic")
                
        except Exception as e:
            st.error(f"❌ Error loading model keywords: {e}")
            st.info("💡 Word cloud requires the Gensim model to be loaded")
else:
    st.info("No topics available for word cloud generation")

# Topic Details Table
st.subheader("📋 Recent Topic Classifications")
if not results_df.empty:
    # Add topic names to results
    results_df['topic_name'] = results_df['topic_id'].apply(lambda x: f"Topic_{x}")
    
    # Display table with relevant columns
    display_cols = ['topic_name', 'confidence', 'title', 'source_name', 'classification_timestamp']
    display_df = results_df[display_cols].copy()
    display_df['classification_timestamp'] = pd.to_datetime(display_df['classification_timestamp']).dt.strftime('%Y-%m-%d %H:%M')
    
    st.dataframe(display_df, use_container_width=True)
    
    # Topic filter
    st.subheader("🔍 Filter by Topic")
    selected_topic = st.selectbox("Select Topic", ["All"] + list(summary_df['topic_name'].unique()))
    
    if selected_topic != "All":
        filtered_df = results_df[results_df['topic_name'] == selected_topic]
        st.write(f"**Articles in {selected_topic}:** {len(filtered_df)}")
        
        if not filtered_df.empty:
            for _, row in filtered_df.head(5).iterrows():
                with st.expander(f"📰 {row['title'][:100]}..."):
                    st.write(f"**Source:** {row['source_name']}")
                    st.write(f"**Confidence:** {row['confidence']:.3f}")
                    st.write(f"**Description:** {row['description']}")
                    st.write(f"**Time:** {row['classification_timestamp']}")
else:
    st.info("No topic classification data available for the last 24 hours")




