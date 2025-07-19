import logging
from sql_connection import create_connection_from_config
from fetch_news import TimestampBasedNewsIngestion
from preprocess import run_nlp_pipeline
from topic_model import run_topic_model
from sql_exporter import SQLExporter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_topic_pipeline():
    """
    Runs the full topic modeling pipeline:
    1. Run NLP preprocessing
    2. Run topic modeling
    3. Export results to database
    """
    logger.info("🚀 Starting end-to-end topic modeling pipeline")

    # Step 1: NLP Preprocessing
    run_nlp_pipeline()

    # Step 2: Topic Modeling
    logger.info("🧠 Running topic modeling...")
    output = run_topic_model()
    if not output:
        logger.warning("⚠️ No topic modeling output found. Skipping export.")
        return

    docs, topics, probs, topic_dict = output.get("docs"), output.get("topics"), output.get("probs"), output.get("topic_dict")
    if not all([docs, topics, probs, topic_dict]):
        logger.error("❌ Incomplete topic modeling output. Aborting export.")
        return

    # Step 3: Export to Database
    conn = create_connection_from_config()
    exporter = SQLExporter(conn)

    exporter.export_topics(topic_dict)
    exporter.export_topic_results(docs, topics, probs)

    logger.info("✅ Topic modeling pipeline complete.")

if __name__ == '__main__':
    run_topic_pipeline()
