<<<<<<< HEAD
# database/sql_exporter.py
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

=======
import pandas as pd
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
import logging

logger = logging.getLogger(__name__)

class SQLExporter:
<<<<<<< HEAD
    def __init__(self, conn):
        """
        Initialize the SQLExporter with an active database connection.
        """
        self.conn = conn

    def export_topics(self, topic_dict):
        """
        Inserts or updates topics in the `topics` table.

        Args:
            topic_dict (dict): Dictionary of topic_id to topic_label.
        
        Returns:
            int: Number of topics successfully inserted or updated.
        """
        cursor = self.conn.cursor()
        inserted = 0

        for topic_id, label in topic_dict.items():
            try:
                cursor.execute("""
                    INSERT INTO topics (topic_id, topic_label)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE topic_label = VALUES(topic_label)
                """, (topic_id, label))
                inserted += 1
            except Exception as e:
                logger.warning(f"⚠️ Failed to insert topic {topic_id}: {e}")
        
        self.conn.commit()
        return inserted

    def export_topic_results(self, article_ids, preprocessed_ids, topics, probs, batch_id,
                             topic_distributions=None, topic_keywords_list=None,
                             model_version="1.0", durations=None):
        """
        Inserts topic classification results for each article into the `topic_results` table.

        Args:
            article_ids (list): List of article IDs.
            preprocessed_ids (list): List of preprocessed article IDs.
            topics (list): List of assigned topic IDs.
            probs (list): List of topic probabilities/confidences.
            batch_id (str): Batch identifier.
            topic_distributions (list): Optional list of full topic distribution per article.
            topic_keywords_list (list): Optional list of top topic keywords per article.
            model_version (str): Version of the topic model used.
            durations (dict): Optional dict with preprocessing and modeling duration.

        Returns:
            int: Number of results successfully inserted.
        """
        cursor = self.conn.cursor()
        inserted = 0

        for i, article_id in enumerate(article_ids):
            try:
                cursor.execute("""
                    INSERT INTO topic_results (
                        article_id,
                        preprocessed_id,
                        topic_id,
                        confidence,
                        topic_distribution,
                        topic_keywords,
                        batch_id,
                        classification_timestamp,
                        model_version,
                        processing_duration_sec
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s)
                """, (
                    article_id,
                    preprocessed_ids[i],
                    topics[i],
                    probs[i],
                    topic_distributions[i] if topic_distributions else None,
                    topic_keywords_list[i] if topic_keywords_list else None,
                    batch_id,
                    model_version,
                    durations.get("topic_modeling", None) if durations else None
                ))
                inserted += 1
            except Exception as e:
                logger.warning(f"⚠️ Skipped topic result for article {article_id}: {e}")
        
        self.conn.commit()
        return inserted
=======
    def __init__(self, engine):
        self.engine = engine

    def export_topics(self, topic_dict):
        """
        Exports topic definitions (topic_id, topic_label, topic_keywords) to the `topics` table.
        topic_dict format: {topic_id: {"label": "Climate", "keywords": "climate,weather,heat"}}
        """
        if not topic_dict:
            logger.warning("No topics to export.")
            return 0

        records = []
        for topic_id, topic_data in topic_dict.items():
            records.append({
                "topic_id": topic_id,
                "topic_label": topic_data.get("label", f"Topic {topic_id}"),
                "topic_keywords": topic_data.get("keywords", "")
            })

        df = pd.DataFrame(records)
        try:
            df.to_sql(
                "topics",
                self.engine,
                if_exists="append",
                index=False,
                method="multi"
            )
            logger.info(f"✅ Exported {len(df)} topics to 'topics' table.")
            return len(df)
        except Exception as e:
            logger.exception("❌ Failed to export topics.")
            return 0

    def export_topic_results(
        self,
        article_ids,
        preprocessed_ids,
        topics,
        probs,
        batch_id,
        topic_distributions=None,
        topic_keywords_list=None,
        model_version="1.0",
        durations=None
    ):
        """
        Exports topic classification results to `topic_results` table.
        """
        if not all([article_ids, preprocessed_ids, topics, probs]):
            logger.error("❌ Missing required fields for exporting topic results.")
            return 0

        records = []
        for i in range(len(article_ids)):
            records.append({
                "article_id": article_ids[i],
                "preprocessed_id": preprocessed_ids[i],
                "topic_id": topics[i],
                "confidence": round(probs[i], 6),
                "topic_distribution": str(topic_distributions[i]) if topic_distributions else None,
                "topic_keywords": topic_keywords_list[i] if topic_keywords_list else None,
                "batch_id": batch_id,
                "model_version": model_version,
                "processing_duration_sec": durations.get("total_time") if durations else None
            })

        df = pd.DataFrame(records)
        try:
            df.to_sql(
                "topic_results",
                self.engine,
                if_exists="append",
                index=False,
                method="multi"
            )
            logger.info(f"✅ Exported {len(df)} topic results to 'topic_results' table.")
            return len(df)
        except Exception as e:
            logger.exception("❌ Failed to export topic results.")
            return 0
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
