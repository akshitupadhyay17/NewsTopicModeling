import logging
from database.sql_connection import create_connection_from_config
from scripts.fetch_news import TimestampBasedNewsIngestion
from scripts.preprocess import run_nlp_pipeline
from scripts.topic_model import run_topic_model  # Adjust for your project!
from database.sql_exporter import SQLExporter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_topic_pipeline(batch_id=None):
    """
    Runs the full topic modeling pipeline for a specified batch.
        1. Run NLP preprocessing
        2. Run topic modeling
        3. Export results to database
    """
    logger.info(f"🚀 Starting end-to-end topic modeling pipeline for batch {batch_id if batch_id else '[ALL]'}")

    # Step 1: NLP Preprocessing (for this batch only)
    run_nlp_pipeline(batch_id=batch_id)

    # Step 2: Topic Modeling
    logger.info("🧠 Running topic modeling...")
    output = run_topic_model(batch_id=batch_id)
    if not output or not isinstance(output, dict):
        logger.warning("⚠️ No topic modeling output found. Skipping export.")
        return

    docs = output.get("docs")
    topics = output.get("topics")
    probs = output.get("probs")
    topic_dict = output.get("topic_dict")
    preprocessed_ids = output.get("preprocessed_ids")
    article_ids = output.get("article_ids")
    topic_distributions = output.get("topic_distributions", [])
    topic_keywords_list = output.get("topic_keywords_list", [])
    durations = output.get("durations", [])

    # Check required fields
    required = [docs, topics, probs, topic_dict, preprocessed_ids, article_ids]
    if not all(required):
        logger.error("❌ Incomplete topic modeling output. Aborting export.")
        return

    # Step 3: Export to Database
    conn = create_connection_from_config()
    exporter = SQLExporter(conn)

    inserted_topics = exporter.export_topics(topic_dict)
    inserted_results = exporter.export_topic_results(
        article_ids=article_ids,
        preprocessed_ids=preprocessed_ids,
        topics=topics,
        probs=probs,
        batch_id=batch_id,
        topic_distributions=topic_distributions,
        topic_keywords_list=topic_keywords_list,
        model_version="1.0",
        durations=durations
    )

    logger.info(f"✅ Topic modeling pipeline complete. Exported {inserted_topics} topics, {inserted_results} topic_results.")

if __name__ == '__main__':
    run_topic_pipeline()   # optionally pass batch_id
