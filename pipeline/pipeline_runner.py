import os
import sys
import yaml
import logging
from datetime import datetime

# Ensure root directory is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.file_utils import get_last_batch_id, save_last_batch_id
from database.sql_connection import create_connection_from_config
from database.batch_manager import insert_initial_batch_metric, update_batch_metric, finalize_batch_metric
from pipeline.preprocess import run_nlp_pipeline
from pipeline.topic_modelling import run_topic_model
from database.sql_exporter import SQLExporter
from pipeline.maintenance import prune_to_latest_n_batches
from log_config import setup_logger

# --- Logging Setup ---
logger = setup_logger("pipeline_runner")

# --- Config Loader ---
def load_pipeline_params(config_path=None):
    if config_path is None:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        config_path = os.path.join(project_root, "config", "params.yaml")
    
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"⚠️ Config file issue: {e}. Using defaults.")
        return {
            "n_batches_to_keep": 72,
            "prune_after_each_batch": True,
            "model_version": "1.0",
            "topic_confidence_threshold": 0.60
        }

# --- Enhanced Pipeline Runner ---
def run_topic_pipeline(batch_id):
    logger.info(f"🚀 Starting topic modeling pipeline for batch: {batch_id}")
    params = load_pipeline_params()
    n_batches_to_keep = params.get("n_batches_to_keep", 72)
    prune_after_each_batch = params.get("prune_after_each_batch", True)
    
    # Initialize batch tracking
    batch_start = datetime.now()
    insert_initial_batch_metric(batch_id, batch_start)

    try:
        # Step 1: NLP Preprocessing
        logger.info("🧼 NLP Preprocessing...")
        preprocessing_start = datetime.now()
        processed_count = run_nlp_pipeline(batch_id=batch_id)
        preprocessing_duration = (datetime.now() - preprocessing_start).total_seconds()
        
        if not processed_count:
            logger.warning("⚠️ NLP preprocessing failed or no articles.")
            update_batch_metric(batch_id, {
                "batch_end": datetime.now(),
                "preprocessing_duration_sec": preprocessing_duration
            })
            return {"status": "skipped", "reason": "No articles to preprocess"}

        # Step 2: Topic Modeling
        logger.info("🧠 Running topic modeling...")
        modeling_start = datetime.now()
        output = run_topic_model(batch_id=batch_id)
        modeling_duration = (datetime.now() - modeling_start).total_seconds()
        
        if not output or not isinstance(output, dict) or not output.get("success"):
            logger.error("❌ Invalid topic modeling output.")
            update_batch_metric(batch_id, {
                "batch_end": datetime.now(),
                "preprocessing_duration_sec": preprocessing_duration,
                "lda_duration_sec": modeling_duration
            })
            return {"status": "failed", "reason": "Invalid topic model output"}

        # Step 3: Export Results
        logger.info("💾 Exporting results to DB...")
        try:
            conn = create_connection_from_config()
            exporter = SQLExporter(conn)
            
            # Export topics if we have them
            if output.get("topic_dict"):
                exporter.export_topics(output["topic_dict"])
            
            # Export topic results
            if output.get("article_ids"):
                exporter.export_topic_results(
                    article_ids=output["article_ids"],
                    preprocessed_ids=output["preprocessed_ids"],
                    topics=output["topics"],
                    probs=output["probs"],
                    batch_id=batch_id,
                    topic_distributions=output.get("topic_distributions"),
                    topic_keywords_list=output.get("topic_keywords_list"),
                    model_version=params.get("model_version", "1.0"),
                    durations={"total_time": modeling_duration}
                )
            
        except Exception as e:
            logger.warning(f"⚠️ Export failed: {e}")

        # Step 4: Update batch metrics
        finalize_batch_metric(batch_id, {
            "raw_article_count": output.get("count", 0),
            "unique_article_count": processed_count,
            "preprocessing_duration_sec": preprocessing_duration,
            "lda_duration_sec": modeling_duration
        })

        # Step 5: Pruning
        if prune_after_each_batch:
            logger.info("🧹 Pruning old batches...")
            try:
                for table in ["raw_articles", "preprocessed_articles"]:
                    timestamp_col = "ingestion_timestamp" if table == "raw_articles" else "preprocessing_timestamp"
                    prune_to_latest_n_batches(table, n_batches_to_keep, "batch_id", timestamp_col)
            except Exception as e:
                logger.warning(f"⚠️ Pruning failed: {e}")

        logger.info(f"🏁 Pipeline complete for batch {batch_id}")
        return {
            "status": "success", 
            "topics": output.get("count", 0),
            "batch_id": batch_id,
            "model_version": params.get("model_version", "1.0"),
            "processing_time": modeling_duration
        }

    except Exception as e:
        logger.exception("🔥 Pipeline failed")
        update_batch_metric(batch_id, {"batch_end": datetime.now()})
        return {"status": "failed", "error": str(e), "batch_id": batch_id}

# --- Entrypoint ---
if __name__ == '__main__':
    if len(sys.argv) < 2:
        logger.error("❌ No batch ID provided. Usage: python pipeline_runner.py <batch_id>")
        sys.exit(1)

    bid = sys.argv[1]
    result = run_topic_pipeline(bid)
    logger.info(f"Pipeline result: {result}")
