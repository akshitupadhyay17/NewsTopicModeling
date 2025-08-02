import datetime
from typing import Dict, Any, Optional
from database.sql_connection import create_connection_from_config, SQLConnectionManager
from sqlalchemy import text
from log_config import setup_logger

logger = setup_logger('batch_manager')


def insert_initial_batch_metric(batch_id: str, batch_start: datetime.datetime) -> str:
    """
    Insert or update initial batch metric record.
    Uses INSERT ... ON DUPLICATE KEY UPDATE syntax to insert or update batch_start if batch_id exists.
    """
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics.")
        return False

    try:
        with conn_manager.get_connection() as connection:
            sql = text("""
                INSERT INTO batch_metrics (
                    batch_id, batch_start, batch_end,
                    raw_article_count, unique_article_count,
                    deduplication_percent, preprocessing_duration_sec, lda_duration_sec
                ) VALUES (
                    :batch_id, :batch_start, NULL,
                    0, 0, 0.0, NULL, NULL
                )
                ON DUPLICATE KEY UPDATE
                    batch_start = VALUES(batch_start)
            """)
            connection.execute(sql, {"batch_id": batch_id, "batch_start": batch_start})
            connection.commit()
        logger.info(f"✅ Inserted/Updated batch metric for batch_id: {batch_id}")
        return batch_id

    except Exception as e:
        logger.error(f"❌ Error inserting/updating batch metric for batch_id {batch_id}: {e}", exc_info=True)
        return False


def update_batch_metric(batch_id: str, updates: Dict[str, Any]) -> bool:
    """
    Update fields in the batch_metrics record for the given batch_id.
    Only keys in allowed list will be updated.
    """
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch_metrics update.")
        return False

    try:
        with conn_manager.get_connection() as connection:
            valid_keys = {
                "batch_end", "raw_article_count", "unique_article_count",
                "deduplication_percent", "preprocessing_duration_sec", "lda_duration_sec"
            }
            set_clauses = []
            params = {"batch_id": batch_id}

            for key, value in updates.items():
                if key in valid_keys:
                    set_clauses.append(f"{key} = :{key}")
                    params[key] = value
                else:
                    logger.warning(f"⚠️ Invalid update key skipped: {key}")

            if not set_clauses:
                logger.warning(f"⚠️ No valid update fields provided to update for batch_id: {batch_id}")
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
                logger.warning(f"⚠️ No batch_metric row found with batch_id: {batch_id}")
                return False

    except Exception as e:
        logger.error(f"❌ Error updating batch metric for batch_id {batch_id}: {e}", exc_info=True)
        return False


def get_batch_status(batch_id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve all the batch metrics info for a given batch_id.
    Returns dict with keys matching columns or None if not found.
    """
    conn_manager: SQLConnectionManager = create_connection_from_config()
    if conn_manager is None:
        logger.error("❌ Failed to create DB connection manager for batch status.")
        return None

    try:
        with conn_manager.get_connection() as connection:
            sql = text("""
                SELECT
                    batch_id, batch_start, batch_end,
                    raw_article_count, unique_article_count,
                    deduplication_percent, preprocessing_duration_sec, lda_duration_sec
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
                    "lda_duration_sec": row[7],
                }
            else:
                logger.warning(f"⚠️ No batch found for batch_id: {batch_id}")
                return None
    except Exception as e:
        logger.error(f"❌ Error getting batch status for batch_id {batch_id}: {e}", exc_info=True)
        return None


def finalize_batch_metric(batch_id: str, final_stats: Dict[str, Any] = None) -> bool:
    """
    Finalize batch by setting batch_end = now and updating other final stats.
    final_stats should be a dict with keys in update_batch_metric's valid keys.
    """
    final_updates = {
        "batch_end": datetime.datetime.now()
    }
    
    if final_stats:
        final_updates.update(final_stats)
    
    return update_batch_metric(batch_id, final_updates)


def cleanup_old_batches(days_to_keep: int = 7) -> int:
    """
    Delete batch metrics older than days_to_keep.
    Returns count of deleted rows.
    """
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
            logger.info(f"✅ Cleaned up {result.rowcount} batch_metrics older than {days_to_keep} days")
            return result.rowcount

    except Exception as e:
        logger.error(f"❌ Error cleaning up old batch_metrics: {e}", exc_info=True)
        return 0
