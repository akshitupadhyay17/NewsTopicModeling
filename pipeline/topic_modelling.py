import json
import time
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config
from pipeline.preprocess import AdvancedTextPreprocessor  # if needed, e.g. for prediction time cleaning
import pickle


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LDATopicModelService:
    """
    Topic modeling (LDA/SKLearn) service:
    - Loads vectorizer + topic model from pickle bundle
    - Classifies new preprocessed articles (for a given batch)
    - Bulk-inserts results into topic_results
    """

    def __init__(self, model_path: str = "models/lda_model.pkl"):
        self.model_path = model_path
        self.model = None
        self.vectorizer = None
        self.topics = None
        self.model_metadata = {}
        self.sql_manager = create_connection_from_config()
        self.preprocessor = AdvancedTextPreprocessor(self.sql_manager)
        self._load_model()

    def _load_model(self):
        """Loads the vectorizer and LDA/SKLearn model from pickle"""
        if not os.path.exists(self.model_path):
            logger.error(f"Model not found: {self.model_path}")
            return
        with open(self.model_path, 'rb') as f:
            model_bundle = pickle.load(f)
        self.model = model_bundle['model']
        self.vectorizer = model_bundle['vectorizer']
        self.topics = model_bundle.get('topics', [])
        self.model_metadata = model_bundle.get('metadata', {})
        logger.info("✅ Loaded topic model.")

    def classify_articles(self, batch_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Finds all preprocessed articles not yet classified, optional batch_id filter,
        and assigns topic distributions/confidence/keywords with the model.
        Returns a dictionary of results and metrics.
        """
        # Only classify unclassified articles (by preprocessed_id)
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
                    "topic_distributions": [],
                    "topic_keywords_list": [],
                    "durations": [],
                    "batch_id": batch_id
                }

            docs, topics, probs = [], [], []
            article_ids, preprocessed_ids = [], []
            topic_distributions, topic_keywords_list, durations = [], [], []
            results = []

            for _, row in df.iterrows():
                start = time.time()
                text = row['lemmatized_text'] or ""
                if not text.strip():
                    continue

                # Vectorize and classify
                vec = self.vectorizer.transform([text])
                prob_dist = self.model.transform(vec)[0]
                topic_id = int(np.argmax(prob_dist))
                confidence = float(prob_dist[topic_id])
                keywords = self._get_topic_keywords(topic_id)
                duration_sec = (time.time() - start)

                # Tracking for potential dashboards
                docs.append(text)
                topics.append(topic_id)
                probs.append(confidence)
                article_ids.append(row['article_id'])
                preprocessed_ids.append(row['preprocessed_id'])
                topic_distributions.append(json.dumps(prob_dist.tolist()))
                topic_keywords_list.append(json.dumps(keywords))
                durations.append(duration_sec)

                # Prepare for DB insertion
                results.append({
                    "article_id": row['article_id'],
                    "preprocessed_id": row['preprocessed_id'],
                    "topic_id": topic_id,
                    "confidence": confidence,
                    "topic_distribution": json.dumps(prob_dist.tolist()),
                    "topic_keywords": json.dumps(keywords),
                    "batch_id": batch_id,
                    "classification_timestamp": time.strftime('%Y-%m-%d %H:%M:%S'),
                    "model_version": self.model_metadata.get("version", "1.0"),
                    "processing_duration_sec": duration_sec
                })

            # Bulk insert results
            if results:
                result_df = pd.DataFrame(results)
                # Use bulk insert, fallback to pandas if not present
                if hasattr(self.sql_manager, "bulk_insert_dataframe"):
                    self.sql_manager.bulk_insert_dataframe(result_df, "topic_results")
                else:
                    result_df.to_sql(
                        "topic_results",
                        self.sql_manager.engine,
                        index=False,
                        if_exists="append",
                        method="multi"
                    )
                logger.info(f"✅ Inserted {len(result_df)} topic classification results.")

            # Topic "dictionary" for dashboard or further audit
            topic_dict = {i: self._get_topic_keywords(i) for i in range(len(self.model.components_))}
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
                "durations": durations,
                "batch_id": batch_id
            }
        except Exception as e:
            logger.exception("❌ Classification error:")
            return {"success": False, "error": str(e)}

    def _get_topic_keywords(self, topic_id: int, top_n: int = 10) -> List[str]:
        """Returns top-N keywords for a topic."""
        try:
            feature_names = self.vectorizer.get_feature_names_out()
            topic_weights = self.model.components_[topic_id]
            top_indices = topic_weights.argsort()[-top_n:][::-1]
            return [feature_names[i] for i in top_indices]
        except Exception as e:
            logger.error(f"❌ Failed to get topic keywords: {e}")
            return []

def run_topic_model(batch_id: Optional[str] = None):
    """
    Entrypoint for use in pipeline. Returns output dict for export step.
    """
    model_service = LDATopicModelService()
    return model_service.classify_articles(batch_id=batch_id)

if __name__ == "__main__":
    run_topic_model()
