import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import datetime
from database.sql_connection import create_connection_from_config, SQLConnectionManager
from sqlalchemy import text
import logging
import traceback
from log_config import setup_logger


logger = logging.getLogger(__name__)

def insert_initial_batch_metric(batch_id, batch_start):
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics.")
        return
    
    try:
        with conn_manager.get_connection() as connection:
            sql = text("""
                INSERT INTO batch_metrics (
                    batch_id, batch_start, batch_end,
                    raw_article_count, unique_article_count,
                    deduplication_percent, preprocessing_duration_sec, lda_duration_sec
                )
                VALUES (
                    :batch_id, :batch_start, NULL,
                    0, 0, 0.0, NULL, NULL
                )
            """)
            connection.execute(sql, {
                "batch_id": batch_id,
                "batch_start": batch_start
            })
        logger.info(f"✅ Inserted initial batch metric for batch_id: {batch_id}")
    except Exception as e:
        logger.error(f"❌ Error inserting batch metric for batch_id {batch_id}: {e}")
        logger.debug(traceback.format_exc())


def update_batch_metric(batch_id, updates):
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics update.")
        return
    
    try:
        with conn_manager.get_connection() as connection:
            valid_keys = [
                "batch_end", "raw_article_count", "unique_article_count",
                "deduplication_percent", "preprocessing_duration_sec", "lda_duration_sec"
            ]
            set_clauses = []
            params = {"batch_id": batch_id}

            for key in updates:
                if key in valid_keys:
                    set_clauses.append(f"{key} = :{key}")
                    params[key] = updates[key]
                else:
                    logger.warning(f"⚠️ Invalid field skipped in update: {key}")

            if not set_clauses:
                logger.warning(f"⚠️ No valid update fields for batch_id {batch_id}")
                return

            sql = text(f"""
                UPDATE batch_metrics
                SET {', '.join(set_clauses)}
                WHERE batch_id = :batch_id
            """)
            connection.execute(sql, params)
        logger.info(f"✅ Updated batch metric for batch_id: {batch_id}")
    except Exception as e:
        logger.error(f"❌ Error updating batch metric for batch_id {batch_id}: {e}")
        logger.debug(traceback.format_exc())
