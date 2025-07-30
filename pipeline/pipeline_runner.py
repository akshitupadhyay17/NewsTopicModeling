import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import yaml

import logging
<<<<<<< HEAD
import sys
import yaml
import os
from utils.file_utils import get_last_batch_id, save_last_batch_id
=======
from database.sql_connection import create_connection_from_config
from pipeline.preprocess import run_nlp_pipeline
from pipeline.topic_modelling import run_topic_model
from database.sql_exporter import SQLExporter


>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3


# --- Ensure Root Directory is in sys.path ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PIPELINE_DIR = os.path.dirname(__file__)  # Directory containing this script

if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

# --- Local Imports ---
from database.sql_connection import create_connection_from_config
from pipeline.preprocess import run_nlp_pipeline
from pipeline.topic_modelling import run_topic_model
from database.sql_exporter import SQLExporter
from pipeline.maintenance import prune_to_latest_n_batches

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("pipeline_runner")

<<<<<<< HEAD
# --- Config Loader ---
def load_pipeline_params(config_path=os.path.join(PROJECT_ROOT, "config", "params.yaml")):
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"⚠️ Config file issue: {e}. Using defaults.")
        return {}

# --- Pipeline Runner ---
def run_topic_pipeline(batch_id):
    logger.info(f"🚀 Starting topic modeling pipeline for batch: {batch_id}")

=======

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
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
    params = load_pipeline_params()
    n_batches_to_keep = params.get("n_batches_to_keep", 72)
    prune_after_each_batch = params.get("prune_after_each_batch", True)

    try:
        logger.info("🧼 NLP Preprocessing...")
        if not run_nlp_pipeline(batch_id=batch_id):
            logger.warning("⚠️ NLP preprocessing failed or no articles.")
            return {"status": "skipped", "reason": "No articles"}

        logger.info("🧠 Running topic modeling...")
        output = run_topic_model(batch_id=batch_id)
        if not output or not isinstance(output, dict):
            logger.error("❌ Invalid topic modeling output.")
            return {"status": "failed", "reason": "Invalid topic model output"}

        logger.info("💾 Exporting results to DB...")
        exporter = SQLExporter(create_connection_from_config())
        exporter.export_topics(output["topic_dict"])
        exporter.export_topic_results(
            article_ids=output["article_ids"],
            preprocessed_ids=output["preprocessed_ids"],
            topics=output["topics"],
            probs=output["probs"],
            batch_id=batch_id,
            topic_distributions=output.get("topic_distributions", []),
            topic_keywords_list=output.get("topic_keywords_list", []),
            model_version=params.get("model_version", "1.0"),
            durations=output.get("durations", {})
        )

        if prune_after_each_batch:
            logger.info("🧹 Pruning old batches...")
            for table in ["raw_articles", "preprocessed_articles"]:
                prune_to_latest_n_batches(table, n_batches_to_keep, "batch_id", table.split("_")[0] + "_timestamp")

        logger.info(f"🏁 Pipeline complete for batch {batch_id}")
        return {"status": "success", "topics": len(output["topics"])}

    except Exception as e:
        logger.exception("🔥 Pipeline failed")
        return {"status": "failed", "error": str(e)}
# pipeline_runner.py


# def get_last_batch_id(batch_file_path="last_processed_batchid.txt"):
#     """Reads the last processed batch ID from file."""
#     if os.path.exists(batch_file_path):
#         with open(batch_file_path, "r", encoding="utf-8") as f:
#             return f.read().strip()
#     return None

# --- Entrypoint ---
if __name__ == '__main__':
    if len(sys.argv) < 2:
        logger.error("❌ No batch ID provided. Usage: python pipeline_runner.py <batch_id>")
        sys.exit(1)

    bid = sys.argv[1]
    run_topic_pipeline(bid)
