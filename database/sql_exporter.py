import pandas as pd
from typing import Dict, List
import logging
from sql_connection import SQLConnectionManager

logger = logging.getLogger(__name__)

class SQLExporter:
    def __init__(self, connection_manager: SQLConnectionManager):
        self.conn_manager = connection_manager
        self.batch_size = 1000
        logger.info("📊 SQL Exporter initialized")

    def export_topics(self, topics: Dict[int, List[str]]) -> int:
        """
        Export topic_id + top keywords to the `topics` table.
        """
        rows = []
        for topic_id, keywords in topics.items():
            topic_label = f"Topic {topic_id}"
            top_keywords = ', '.join(keywords)
            rows.append({
                'topic_id': topic_id,
                'topic_label': topic_label,
                'topic_keywords': top_keywords
            })

        df = pd.DataFrame(rows)
        return self.conn_manager.bulk_insert_dataframe(df, table_name='topics', if_exists='append')

    def export_topic_results(self, docs: List[str], topics: List[int], probs: List[float], preprocessed_ids: List[int], topic_distributions: List[str], topic_keywords_list: List[str], model_version: str = "1.0", durations: List[int] = None) -> int:
        """
        Export topic modeling results to topic_results table.
        """
        rows = []
        for i in range(len(docs)):
            rows.append({
                'article_id': None,  # Optional, populate if available
                'preprocessed_id': preprocessed_ids[i],
                'topic_id': topics[i],
                'confidence': float(probs[i]) if probs[i] is not None else 0.0,
                'topic_distribution': topic_distributions[i],
                'topic_keywords': topic_keywords_list[i],
                'model_version': model_version,
                'processing_duration_ms': durations[i] if durations else None
            })

        df = pd.DataFrame(rows)
        return self.conn_manager.bulk_insert_dataframe(df, table_name='topic_results', if_exists='append')


def main():
    import logging
    logging.basicConfig(level=logging.INFO)

    from topic_model import run_topic_model
    from sql_connection import create_connection_from_config

    conn_manager = create_connection_from_config()
    exporter = SQLExporter(conn_manager)

    result = run_topic_model()
    if not result.get("success"):
        logger.error("❌ Topic modeling failed. Aborting export.")
        return

    docs = result.get("docs", [])
    topics = result.get("topics", [])
    probs = result.get("probs", [])
    topic_dict = result.get("topic_dict", {})
    preprocessed_ids = result.get("preprocessed_ids", [])
    topic_distributions = result.get("topic_distributions", [])
    topic_keywords_list = result.get("topic_keywords_list", [])
    durations = result.get("durations", [])

    exporter.export_topics(topic_dict)
    exporter.export_topic_results(
        docs=docs,
        topics=topics,
        probs=probs,
        preprocessed_ids=preprocessed_ids,
        topic_distributions=topic_distributions,
        topic_keywords_list=topic_keywords_list,
        model_version="1.0",
        durations=durations
    )

    logger.info("✅ Topic export complete")


if __name__ == "__main__":
    main()
