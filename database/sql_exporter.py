# database/sql_exporter.py
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class SQLExporter:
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
