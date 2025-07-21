import os
import json
import time
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from database.sql_connection import create_connection_from_config
from scripts.preprocess import AdvancedTextPreprocessor
import pickle

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LDATopicModelService:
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
        if not os.path.exists(self.model_path):
            logger.error(f"Model not found: {self.model_path}")
            return

        with open(self.model_path, 'rb') as f:
            model_bundle = pickle.load(f)

        self.model = model_bundle['model']
        self.vectorizer = model_bundle['vectorizer']
        self.topics = model_bundle.get('topics', [])
        self.model_metadata = model_bundle.get('metadata', {})
        logger.info("✅ Loaded topic model")

    def classify_articles(self, batch_id: Optional[str] = None) -> Dict[str, Any]:
        # Batch-aware query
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
                logger.info("📭 No unclassified articles found")
                return {
                    "success": True,
                    "count": 0,
                    "docs": [],
                    "topics": [],
                    "probs": [],
                    "topic_dict": {},
                    "article_ids": [],
                    "preprocessed_ids": [],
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

                vec = self.vectorizer.transform([text])
                prob_dist = self.model.transform(vec)[0]
                topic_id = int(np.argmax(prob_dist))
                confidence = float(prob_dist[topic_id])
                keywords = self._get_topic_keywords(topic_id)
                duration_sec = (time.time() - start)

                # Append to output lists
                docs.append(text)
                topics.append(topic_id)
                probs.append(confidence)
                article_ids.append(row['article_id'])
                preprocessed_ids.append(row['preprocessed_id'])
                topic_distributions.append(json.dumps(prob_dist.tolist()))
                topic_keywords_list.append(json.dumps(keywords))
                durations.append(duration_sec)

                # Prepare result for DB insertion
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

            # Bulk insert into topic_results, all required fields included!
            if results:
                result_df = pd.DataFrame(results)
                self.sql_manager.bulk_insert_dataframe(result_df, "topic_results")
                logger.info(f"✅ Inserted {len(result_df)} topic classification results")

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
            logger.error(f"❌ Classification error: {e}")
            return {"success": False, "error": str(e)}

    def _get_topic_keywords(self, topic_id: int, top_n: int = 10) -> List[str]:
        try:
            feature_names = self.vectorizer.get_feature_names_out()
            topic_weights = self.model.components_[topic_id]
            top_indices = topic_weights.argsort()[-top_n:][::-1]
            return [feature_names[i] for i in top_indices]
        except Exception as e:
            logger.error(f"❌ Failed to get topic keywords: {e}")
            return []

def run_topic_model(batch_id: Optional[str] = None):
    model_service = LDATopicModelService()
    return model_service.classify_articles(batch_id=batch_id)

if __name__ == "__main__":
    run_topic_model()
