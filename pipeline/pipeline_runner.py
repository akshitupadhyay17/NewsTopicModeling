import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import yaml

import logging
from database.sql_connection import create_connection_from_config
from pipeline.preprocess import run_nlp_pipeline
from pipeline.topic_modelling import run_topic_model
from database.sql_exporter import SQLExporter



# Import the pruning utility
from pipeline.maintenance import prune_to_latest_n_batches

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_pipeline_params():
    # Get the absolute path of the current script
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # Go up one level and enter the config directory
    config_path = os.path.join(current_dir, "..", "config", "params.yaml")

    if not os.path.exists(config_path):
        raise FileNotFoundError(f"❌ params.yaml not found at {config_path}")

    with open(config_path, "r") as f:
        params = yaml.safe_load(f)

    return params


def run_topic_pipeline(batch_id=None):
    """
    Runs the full topic modeling pipeline for a given batch:
        1. NLP preprocessing
        2. Topic modeling
        3. Export results to database
        4. Prune raw/preprocessed tables to rolling window
    """
    params = load_pipeline_params()
    n_batches_to_keep = params.get("n_batches_to_keep", 72)
    prune_after_each_batch = params.get("prune_after_each_batch", True)

    logger.info(f"🚀 Starting topic modeling pipeline for batch {batch_id or '[ALL]'}")

    # Step 1: NLP Preprocessing
    try:
        preprocessing_success = run_nlp_pipeline(batch_id=batch_id)
        if not preprocessing_success:
            logger.error("❌ NLP preprocessing failed or returned no output.")
            return
        logger.info("✅ NLP preprocessing complete.")
    except Exception as e:
        logger.exception("❌ Exception during NLP preprocessing.")
        return

    # Step 2: Topic Modeling
    try:
        logger.info("🧠 Running topic modeling...")
        output = run_topic_model(batch_id=batch_id)
        if not output or not isinstance(output, dict):
            logger.error("❌ Topic modeling returned no output. Skipping export.")
            return
    except Exception as e:
        logger.exception("❌ Exception during topic modeling.")
        return

    # Check required fields from topic modeling
    docs               = output.get("docs")
    topics             = output.get("topics")
    probs              = output.get("probs")
    topic_dict         = output.get("topic_dict")
    preprocessed_ids   = output.get("preprocessed_ids")
    article_ids        = output.get("article_ids")
    topic_distributions = output.get("topic_distributions", [])
    topic_keywords_list = output.get("topic_keywords_list", [])
    durations          = output.get("durations", {})

    if not all([docs, topics, probs, topic_dict, preprocessed_ids, article_ids]):
        logger.error("❌ Incomplete output from topic modeling step. Aborting export.")
        return

    # Step 3: Export to Database
    try:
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
            model_version=params.get("model_version", "1.0"),
            durations=durations
        )
        logger.info(f"✅ Exported {inserted_topics} topics, {inserted_results} topic results to DB for batch {batch_id}.")
    except Exception as e:
        logger.exception("❌ Exception during export to database.")
        return

    # Step 4: Prune raw and preprocessed tables to last N batches (rolling window)
    if prune_after_each_batch:
        try:
            prune_to_latest_n_batches(
                table_name="raw_articles",
                n_batches_to_keep=n_batches_to_keep,
                batch_id_column="batch_id",
                timestamp_column="ingestion_timestamp"
            )
            prune_to_latest_n_batches(
                table_name="preprocessed_articles",
                n_batches_to_keep=n_batches_to_keep,
                batch_id_column="batch_id",
                timestamp_column="preprocessing_timestamp"
            )
            logger.info(f"🧹 Pruned to latest {n_batches_to_keep} batches in raw and preprocessed tables.")
        except Exception as e:
            logger.exception("❌ Exception during table pruning.")

    logger.info(f"🏁 Topic modeling pipeline complete for batch {batch_id}.")


if __name__ == '__main__':
    # Optionally support CLI: pass a --batch_id argument (for local manual run)
    import sys
    batch_id = sys.argv[1] if len(sys.argv) > 1 else None
    run_topic_pipeline(batch_id)
