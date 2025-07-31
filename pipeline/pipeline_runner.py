import os
import sys
import yaml
import logging
import time
from datetime import datetime
from sqlalchemy import text
from typing import Dict, Any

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
def run_topic_pipeline(batch_id: str = None) -> Dict[str, Any]:
    """Enhanced pipeline runner with proper error handling"""
    if not batch_id:
        logger.error("❌ No batch_id provided to pipeline")
        return {"status": "error", "error": "No batch_id provided"}
    
    logger.info(f"🚀 Starting topic pipeline for batch: {batch_id}")
    
    try:
        # Initialize batch tracking
        conn = create_connection_from_config()
        batch_metric_id = insert_initial_batch_metric(batch_id, datetime.now())
        
        # Step 1: Check if we have articles for this batch
        with conn.get_connection() as db_conn:
            from sqlalchemy import text
            result = db_conn.execute(text("SELECT COUNT(*) FROM raw_articles WHERE batch_id = :batch_id"), 
                                   {"batch_id": batch_id})
            article_count = result.fetchone()[0]
            
        if article_count == 0:
            logger.warning(f"⚠️ No articles found for batch {batch_id}")
            return {"status": "no_data", "batch_id": batch_id, "article_count": 0}
        
        logger.info(f"📊 Found {article_count} articles for batch {batch_id}")
        
        # Step 2: Preprocessing
        logger.info("🔄 Step 1: Running NLP preprocessing...")
        preprocessing_start = time.time()
        preprocessed_count = run_nlp_pipeline(batch_id=batch_id)
        preprocessing_duration = time.time() - preprocessing_start
        
        if preprocessed_count == 0:
            logger.warning("⚠️ No articles preprocessed")
            return {"status": "preprocessing_failed", "batch_id": batch_id}
        
        # Step 3: Topic Modeling
        logger.info("🧠 Step 2: Running topic modeling...")
        modeling_start = time.time()
        modeling_result = run_topic_model(batch_id=batch_id)
        modeling_duration = time.time() - modeling_start
        
        # Update and finalize batch metrics safely
        try:
            # Import and check function signatures
            import inspect
            from database.batch_manager import update_batch_metric, finalize_batch_metric
            
            # Get function signature for update_batch_metric
            update_sig = inspect.signature(update_batch_metric)
            update_params = list(update_sig.parameters.keys())
            
            # Build update arguments based on available parameters
            update_args = {"batch_metric_id": batch_metric_id}
            
            if "preprocessing_duration_sec" in update_params:
                update_args["preprocessing_duration_sec"] = preprocessing_duration
            elif "preprocessing_duration" in update_params:
                update_args["preprocessing_duration"] = preprocessing_duration
                
            if "lda_duration_sec" in update_params:
                update_args["lda_duration_sec"] = modeling_duration
            elif "lda_duration" in update_params:
                update_args["lda_duration"] = modeling_duration
                
            if "article_count" in update_params:
                update_args["article_count"] = preprocessed_count
            
            # Call update function
            update_batch_metric(**update_args)
            
            # Handle finalize function
            finalize_sig = inspect.signature(finalize_batch_metric)
            finalize_params = list(finalize_sig.parameters.keys())
            
            if len(finalize_params) == 1:
                # Only batch_metric_id required
                finalize_batch_metric(batch_metric_id)
            else:
                # Requires final_stats
                final_stats = {
                    "total_articles": preprocessed_count,
                    "topics_generated": modeling_result.get("topics", 0),
                    "status": "completed"
                }
                finalize_batch_metric(batch_metric_id, final_stats)
                
        except Exception as e:
            logger.warning(f"⚠️ Batch metrics update failed: {e}")
            # Continue without failing the pipeline
        
        logger.info(f"✅ Pipeline completed successfully for batch: {batch_id}")
        return {
            "status": "success",
            "batch_id": batch_id,
            "preprocessed": preprocessed_count,
            "topics": modeling_result.get("classified_count", 0),
            "duration": {
                "preprocessing": preprocessing_duration,
                "modeling": modeling_duration
            }
        }
        
    except Exception as e:
        logger.exception(f"❌ Pipeline failed for batch {batch_id}: {e}")
        return {"status": "error", "batch_id": batch_id, "error": str(e)}

# --- Entrypoint ---
if __name__ == '__main__':
    if len(sys.argv) < 2:
        logger.error("❌ No batch ID provided. Usage: python pipeline_runner.py <batch_id>")
        sys.exit(1)

    bid = sys.argv[1]
    result = run_topic_pipeline(bid)
    logger.info(f"Pipeline result: {result}")
