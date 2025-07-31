import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import datetime
from database.sql_connection import create_connection_from_config, SQLConnectionManager
from sqlalchemy import text
import logging
import traceback
from typing import Dict, Any, Optional
from log_config import setup_logger


logger = logging.getLogger(__name__)

def insert_initial_batch_metric(batch_id: str, batch_start: datetime.datetime) -> bool:
    """Insert initial batch metric with UPSERT logic"""
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics.")
        return False
    
    try:
        with conn_manager.get_connection() as connection:
            # Use INSERT ... ON DUPLICATE KEY UPDATE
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
                ON DUPLICATE KEY UPDATE
                    batch_start = VALUES(batch_start)
            """)
            connection.execute(sql, {
                "batch_id": batch_id,
                "batch_start": batch_start
            })
            connection.commit()
        logger.info(f"✅ Inserted/Updated batch metric for batch_id: {batch_id}")
        return True
    except Exception as e:
        logger.error(f"❌ Error with batch metric for batch_id {batch_id}: {e}")
        return False

def update_batch_metric(batch_id: str, updates: Dict[str, Any]) -> bool:
    """Update batch metrics with validation and proper error handling"""
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics update.")
        return False
    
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
                return False

            sql = text(f"""
                UPDATE batch_metrics 
                SET {', '.join(set_clauses)}
                WHERE batch_id = :batch_id
            """)
            
            result = connection.execute(sql, params)
            connection.commit()
            
            if result.rowcount > 0:
                logger.info(f"✅ Updated batch metric for batch_id: {batch_id}")
                return True
            else:
                logger.warning(f"⚠️ No batch found with batch_id: {batch_id}")
                return False
                
    except Exception as e:
        logger.error(f"❌ Error updating batch metric for batch_id {batch_id}: {e}")
        logger.debug(traceback.format_exc())
        return False

def get_batch_status(batch_id: str) -> Optional[Dict[str, Any]]:
    """Get current status of a batch"""
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch status.")
        return None
    
    try:
        with conn_manager.get_connection() as connection:
            sql = text("""
                SELECT batch_id, batch_start, batch_end, raw_article_count,
                       unique_article_count, deduplication_percent,
                       preprocessing_duration_sec, lda_duration_sec
                FROM batch_metrics 
                WHERE batch_id = :batch_id
            """)
            result = connection.execute(sql, {"batch_id": batch_id})
            row = result.fetchone()
            
            if row:
                return {
                    "batch_id": row[0],
                    "batch_start": row[1],
                    "batch_end": row[2],
                    "raw_article_count": row[3],
                    "unique_article_count": row[4],
                    "deduplication_percent": row[5],
                    "preprocessing_duration_sec": row[6],
                    "lda_duration_sec": row[7]
                }
            return None
            
    except Exception as e:
        logger.error(f"❌ Error getting batch status for {batch_id}: {e}")
        return None

def finalize_batch_metric(batch_id: str, final_stats: Dict[str, Any]) -> bool:
    """Finalize batch with end timestamp and final statistics"""
    final_updates = {
        "batch_end": datetime.datetime.now(),
        **final_stats
    }
    return update_batch_metric(batch_id, final_updates)

def cleanup_old_batches(days_to_keep: int = 7) -> int:
    """Clean up batch metrics older than specified days"""
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for cleanup.")
        return 0
    
    try:
        cutoff_date = datetime.datetime.now() - datetime.timedelta(days=days_to_keep)
        
        with conn_manager.get_connection() as connection:
            sql = text("""
                DELETE FROM batch_metrics 
                WHERE batch_start < :cutoff_date
            """)
            result = connection.execute(sql, {"cutoff_date": cutoff_date})
            connection.commit()
            
            deleted_count = result.rowcount
            logger.info(f"✅ Cleaned up {deleted_count} old batch metrics")
            return deleted_count
            
    except Exception as e:
        logger.error(f"❌ Error during batch cleanup: {e}")
        return 0
