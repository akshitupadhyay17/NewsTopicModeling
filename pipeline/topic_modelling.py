import os
import sys
import json
import time
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
import pickle

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config
from pipeline.preprocess import AdvancedTextPreprocessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LDATopicModelService:
    """
    Topic modeling service using a pretrained LDA/SKLearn model.
    Loads model + vectorizer from pickle, classifies new preprocessed articles,
    and inserts results into topic_results table.
    """

    def __init__(self, model_path: str = None):
        if model_path is None:
            # Use absolute path relative to project root
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            model_path = os.path.join(project_root, "models", "topic_modelling.pkl")
        
        self.model_path = model_path
        self.model = None
        self.vectorizer = None
        self.topics = []
        self.model_metadata = {}
        self.sql_manager = create_connection_from_config()
        self.preprocessor = AdvancedTextPreprocessor(self.sql_manager)
        self._load_model_bundle()

    def _load_model_bundle(self):
        """Load the pickled model bundle containing LDA model + vectorizer"""
        try:
            if not os.path.exists(self.model_path):
                # Create a dummy model for testing
                logger.warning(f"⚠️ Model file not found at {self.model_path}. Creating dummy model.")
                self._create_dummy_model()
                return

            with open(self.model_path, 'rb') as f:
                bundle = pickle.load(f)

            self.model = bundle.get('model')
            self.vectorizer = bundle.get('vectorizer')
            self.topics = bundle.get('topics', [])
            self.model_metadata = bundle.get('metadata', {})

            if not self.model or not self.vectorizer:
                raise ValueError("Model bundle missing required components")

            logger.info(f"✅ Loaded LDA model with {len(self.topics)} topics")

        except Exception as e:
            logger.error(f"❌ Failed to load model: {e}")
            self._create_dummy_model()

    def _create_dummy_model(self):
        """Create a dummy model for testing when real model is not available"""
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import LatentDirichletAllocation
        
        logger.info("🔧 Creating dummy model for testing...")
        
        # Create dummy components
        self.vectorizer = TfidfVectorizer(max_features=100, stop_words='english')
        self.model = LatentDirichletAllocation(n_components=5, random_state=42)
        
        # Dummy training data
        dummy_texts = [
            "technology artificial intelligence machine learning",
            "business finance market economy",
            "health medical research science",
            "sports football basketball game",
            "politics government election policy"
        ]
        
        # Fit dummy model
        X = self.vectorizer.fit_transform(dummy_texts)
        self.model.fit(X)
        
        self.topics = [f"Topic_{i}" for i in range(5)]
        self.model_metadata = {"version": "dummy_1.0", "type": "test_model"}
        
        logger.info("✅ Dummy model created successfully")

    def classify_articles(self, batch_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Classify unclassified preprocessed articles into topics.
        Returns classification statistics and optionally inserts into database.
        """
        query = """
            SELECT p.preprocessed_id, p.article_id, p.lemmatized_text
            FROM preprocessed_articles p
            LEFT JOIN topic_results t ON p.preprocessed_id = t.preprocessed_id
            WHERE t.preprocessed_id IS NULL AND p.word_count >= 50
        """
        if batch_id:
            query += f" AND p.article_id IN (SELECT article_id FROM raw_articles WHERE batch_id = '{batch_id}')"

        try:
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(query, conn)

            if df.empty:
                logger.info("📭 No unclassified articles found.")
                return {
                    "success": True, "count": 0,
                    "docs": [], "topics": [], "probs": [],
                    "topic_dict": {}, "article_ids": [], "preprocessed_ids": [],
                    "topic_distributions": [], "topic_keywords_list": [],
                    "durations": [], "batch_id": batch_id
                }

            results, docs, topics, probs = [], [], [], []
            article_ids, preprocessed_ids = [], []
            topic_distributions, topic_keywords_list, durations = [], [], []

            for _, row in df.iterrows():
                start = time.time()
                text = row['lemmatized_text'] or ""
                if not text.strip():
                    continue

                try:
                    vec = self.vectorizer.transform([text])
                    prob_dist = self.model.transform(vec)[0]
                    topic_id = int(np.argmax(prob_dist))
                    confidence = float(prob_dist[topic_id])
                    keywords = self._get_topic_keywords(topic_id)
                    duration = round(time.time() - start, 4)

                    results.append({
                        "article_id": row['article_id'],
                        "preprocessed_id": row['preprocessed_id'],
                        "topic_id": topic_id,
                        "confidence": confidence,
                        "topic_distribution": json.dumps(prob_dist.tolist()),
                        "topic_keywords": json.dumps(keywords),
                        "batch_id": batch_id,
                        "classification_timestamp": pd.Timestamp.utcnow(),
                        "model_version": self.model_metadata.get("version", "1.0"),
                        "processing_duration_sec": duration
                    })

                    # Collect for return
                    docs.append(text)
                    topics.append(topic_id)
                    probs.append(confidence)
                    article_ids.append(row['article_id'])
                    preprocessed_ids.append(row['preprocessed_id'])
                    topic_distributions.append(prob_dist.tolist())
                    topic_keywords_list.append(keywords)
                    durations.append(duration)

                except Exception as e:
                    logger.error(f"❌ Failed to classify article {row['article_id']}: {e}")
                    continue

            # Insert results into database
            if results:
                result_df = pd.DataFrame(results)
                result_df.to_sql(
                    "topic_results",
                    self.sql_manager.engine,
                    index=False,
                    if_exists="append",
                    method="multi"
                )
                logger.info(f"✅ Inserted {len(results)} topic classifications")

            # Create topic dictionary
            topic_dict = {i: {"name": topic, "keywords": self._get_topic_keywords(i)} 
                         for i, topic in enumerate(self.topics)}

            return {
                "success": True,
                "count": len(results),
                "docs": docs,
                "topics": topics,
                "probs": probs,
                "topic_dict": topic_dict,
                "article_ids": article_ids,
                "preprocessed_ids": preprocessed_ids,
                "topic_distributions": topic_distributions,
                "topic_keywords_list": topic_keywords_list,
                "durations": {"classification": durations},
                "batch_id": batch_id
            }

        except Exception as e:
            logger.exception(f"❌ Topic classification failed: {e}")
            return {"success": False, "error": str(e), "count": 0}

    def _get_topic_keywords(self, topic_id: int, top_n: int = 10) -> List[str]:
        """Return top-N keywords for a given topic ID."""
        try:
            feature_names = self.vectorizer.get_feature_names_out()
            topic_weights = self.model.components_[topic_id]
            top_indices = topic_weights.argsort()[-top_n:][::-1]
            return [feature_names[i] for i in top_indices]
        except Exception as e:
            logger.error(f"❌ Failed to extract topic keywords: {e}")
            return [f"keyword_{i}" for i in range(top_n)]

def run_topic_model(batch_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Entry point function for topic modeling pipeline.
    Enhanced with better error handling and metrics.
    """
    logger.info(f"🧠 Starting topic modeling for batch: {batch_id}")
    
    try:
        # Initialize service
        service = LDATopicModelService()
        
        # Run classification
        result = service.classify_articles(batch_id=batch_id)
        
        if result.get("success"):
            logger.info(f"✅ Topic modeling completed: {result.get('count', 0)} articles classified")
        else:
            logger.warning("⚠️ Topic modeling completed with issues")
        
        return result
        
    except Exception as e:
        logger.exception(f"❌ Topic modeling failed for batch {batch_id}")
        return {
            "success": False,
            "error": str(e),
            "count": 0,
            "batch_id": batch_id
        }

# Ensure backward compatibility
if __name__ == "__main__":
    import sys
    batch_id = sys.argv[1] if len(sys.argv) > 1 else None
    result = run_topic_model(batch_id)
    print(f"Result: {result}")
