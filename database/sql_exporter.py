# database/sql_exporter.py
import pandas as pd
import logging
from sqlalchemy import text
from datetime import datetime

logger = logging.getLogger(__name__)

class SQLExporter:
    def __init__(self, connection_manager):
        """
        Initialize with SQLConnectionManager instead of raw engine
        """
        self.connection_manager = connection_manager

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
            with self.connection_manager.get_connection() as conn:
                df.to_sql(
                    "topics",
                    conn,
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
                "processing_duration_sec": durations.get("total_time") if durations else None,
                "classification_timestamp": datetime.now()
            })

        df = pd.DataFrame(records)
        try:
            with self.connection_manager.get_connection() as conn:
                df.to_sql(
                    "topic_results",
                    conn,
                    if_exists="append",
                    index=False,
                    method="multi"
                )
            logger.info(f"✅ Exported {len(df)} topic results to 'topic_results' table.")
            return len(df)
        except Exception as e:
            logger.exception("❌ Failed to export topic results.")
            return 0

    def check_existing_topics(self):
        """Check if topics already exist in database"""
        try:
            with self.connection_manager.get_connection() as conn:
                result = conn.execute(text("SELECT COUNT(*) as count FROM topics"))
                count = result.fetchone()[0]
                return count > 0
        except Exception as e:
            logger.exception("❌ Failed to check existing topics.")
            return False

    def export_batch_summary(self, batch_id, summary_data):
        """Export batch processing summary for monitoring"""
        try:
            with self.connection_manager.get_connection() as conn:
                conn.execute(text("""
                    INSERT INTO batch_summary (
                        batch_id, articles_processed, topics_assigned, 
                        avg_confidence, processing_time, created_at
                    ) VALUES (
                        :batch_id, :articles_processed, :topics_assigned,
                        :avg_confidence, :processing_time, NOW()
                    )
                """), {
                    "batch_id": batch_id,
                    "articles_processed": summary_data.get("articles_processed", 0),
                    "topics_assigned": summary_data.get("topics_assigned", 0),
                    "avg_confidence": summary_data.get("avg_confidence", 0.0),
                    "processing_time": summary_data.get("processing_time", 0.0)
                })
            logger.info(f"✅ Exported batch summary for {batch_id}")
        except Exception as e:
            logger.exception(f"❌ Failed to export batch summary for {batch_id}")
