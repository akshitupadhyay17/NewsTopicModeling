<<<<<<< HEAD
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

=======
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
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
from pipeline.preprocess import AdvancedTextPreprocessor
import pickle


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LDATopicModelService:
    """
    Topic modeling service using a pretrained LDA/SKLearn model.
    Loads model + vectorizer from pickle, classifies new preprocessed articles,
    and inserts results into topic_results table.
    """

    def __init__(self, model_path: str = "models/lda_model.pkl"):
        self.model_path = model_path
        self.model = None
        self.vectorizer = None
        self.topics = []
        self.model_metadata = {}
        self.sql_manager = create_connection_from_config()
        self.preprocessor = AdvancedTextPreprocessor(self.sql_manager)
        self._load_model_bundle()

    def _load_model_bundle(self):
        """
        Loads a saved model bundle (model, vectorizer, optional topics and metadata)
        from the specified pickle file.
        """
        if not os.path.exists(self.model_path):
            logger.error(f"❌ Model file not found: {self.model_path}")
            return

        try:
            with open(self.model_path, 'rb') as f:
                model_bundle = pickle.load(f)

            self.model = model_bundle['model']
            self.vectorizer = model_bundle['vectorizer']
            self.topics = model_bundle.get('topics', [])
            self.model_metadata = model_bundle.get('metadata', {})
            logger.info(f"✅ Topic model loaded from {self.model_path}")
        except Exception as e:
            logger.exception(f"❌ Failed to load model bundle: {e}")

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

                # For metrics
                docs.append(text)
                topics.append(topic_id)
                probs.append(confidence)
                article_ids.append(row['article_id'])
                preprocessed_ids.append(row['preprocessed_id'])
                topic_distributions.append(json.dumps(prob_dist.tolist()))
                topic_keywords_list.append(json.dumps(keywords))
                durations.append(duration)

            # Insert into DB
            if results:
                result_df = pd.DataFrame(results)
                if hasattr(self.sql_manager, "bulk_insert_dataframe"):
                    self.sql_manager.bulk_insert_dataframe(result_df, "topic_results")
                else:
                    result_df.to_sql("topic_results", self.sql_manager.engine, index=False, if_exists="append", method="multi")

                logger.info(f"✅ Inserted {len(result_df)} topic classification results.")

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
            logger.exception("❌ Error in article classification:")
            return {"success": False, "error": str(e)}

    def _get_topic_keywords(self, topic_id: int, top_n: int = 10) -> List[str]:
        """
        Return top-N keywords for a given topic ID.
        """
        try:
            feature_names = self.vectorizer.get_feature_names_out()
            topic_weights = self.model.components_[topic_id]
            top_indices = topic_weights.argsort()[-top_n:][::-1]
            return [feature_names[i] for i in top_indices]
        except Exception as e:
            logger.error(f"❌ Failed to extract topic keywords: {e}")
            return []

def run_topic_model(batch_id: Optional[str] = None):
    """
    Entry point for pipeline usage.
    """
    service = LDATopicModelService()
    return service.classify_articles(batch_id=batch_id)
    if isinstance(result, dict) and result.get("success") and result.get("count", 0) > 0:
        logger.info(f"🧠 Topic modeling completed for batch={batch_id}.")
        return True
    else:
        logger.warning(f"⚠️ Topic modeling did not classify any new articles for batch={batch_id}.")
        return False
if __name__ == "__main__":
    run_topic_model()
