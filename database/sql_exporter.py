import pandas as pd
from typing import Dict, List, Optional
import logging
from sql_connection import SQLConnectionManager
from datetime import datetime

logger = logging.getLogger(__name__)

class SQLExporter:
    def __init__(self, connection_manager: SQLConnectionManager):
        self.conn_manager = connection_manager
        self.batch_size = 1000
        logger.debug("SQL Exporter initialized")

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
                'topic_keywords': top_keywords,
                'created_at': datetime.now()
            })

        df = pd.DataFrame(rows)
        # Use SQLAlchemy .to_sql with if_exists='append'
        inserted = df.to_sql('topics', self.conn_manager.engine, index=False, if_exists='append', method='multi')
        return inserted

    def export_topic_results(self, *,
                             article_ids: Optional[List[str]],
                             preprocessed_ids: List[int],
                             topics: List[int],
                             probs: List[float],
                             batch_id: str,
                             topic_distributions: List[str],
                             topic_keywords_list: List[str],
                             model_version: str = "1.0",
                             durations: Optional[List[float]] = None
    ) -> int:
        """
        Export topic modeling results (one row per article) to topic_results.
        All arrays must have equal length. durations in seconds.
        """
        n = len(preprocessed_ids)
        assert all(len(l) == n for l in [topics, probs, topic_distributions, topic_keywords_list]), "Length mismatch in topic results arrays"
        if article_ids is not None:
            assert len(article_ids) == n, "Length of article_ids does not match other arrays"
        else:
            logger.warning("article_ids not provided, setting them to NULL (will violate NOT NULL if enforced)")
            article_ids = [None] * n

        rows = []
        now = datetime.now()
        for i in range(n):
            rows.append({
                'article_id': article_ids[i],
                'preprocessed_id': preprocessed_ids[i],
                'topic_id': topics[i],
                'confidence': float(probs[i]) if probs[i] is not None else 0.0,
                'topic_distribution': topic_distributions[i],
                'topic_keywords': topic_keywords_list[i],
                'batch_id': batch_id,
                'classification_timestamp': now,
                'model_version': model_version,
                'processing_duration_sec': durations[i] if durations else None
            })

        df = pd.DataFrame(rows)
        inserted = df.to_sql('topic_results', self.conn_manager.engine, index=False, if_exists='append', method='multi')
        return inserted

def main():
    import logging
    logging.basicConfig(level=logging.WARNING)
    from topic_model import run_topic_model
    from sql_connection import create_connection_from_config

    conn_manager = create_connection_from_config()
    exporter = SQLExporter(conn_manager)

    result = run_topic_model()
    if not result.get("success"):
        logger.error("❌ Topic modeling failed. Aborting export.")
        return

    # EXTRACT all arrays from result, ensure batch_id and article_ids are included!
    docs = result.get("docs", [])
    topics = result.get("topics", [])
    probs = result.get("probs", [])
    topic_dict = result.get("topic_dict", {})
    preprocessed_ids = result.get("preprocessed_ids", [])
    topic_distributions = result.get("topic_distributions", [])
    topic_keywords_list = result.get("topic_keywords_list", [])
    durations = result.get("durations", [])
    article_ids = result.get("article_ids", [None] * len(docs))          # <-- Must be provided by pipeline!
    batch_id = result.get("batch_id", None)   # <-- CRUCIAL for new schema; pipeline must return it!

    exporter.export_topics(topic_dict)
    exporter.export_topic_results(
        article_ids=article_ids,
        preprocessed_ids=preprocessed_ids,
        topics=topics,
        probs=probs,
        topic_distributions=topic_distributions,
        topic_keywords_list=topic_keywords_list,
        batch_id=batch_id,
        model_version="1.0",
        durations=durations
    )
    print("✅ Topic export complete")


if __name__ == "__main__":
    main()
