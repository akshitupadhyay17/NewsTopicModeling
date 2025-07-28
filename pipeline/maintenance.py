import pandas as pd
import logging
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config


logger = logging.getLogger(__name__)

def prune_to_latest_n_batches(table_name: str, n_batches_to_keep: int = 72, batch_id_column: str = "batch_id", timestamp_column: str = "ingestion_timestamp"):
    """
    Prunes the input table to keep only the latest N (e.g., 72) batches by timestamp.

    Args:
        table_name (str): Name of table to prune (e.g., 'raw_articles').
        n_batches_to_keep (int): Number of recent batches (20min each) to keep.
        batch_id_column (str): Column name for batch IDs.
        timestamp_column (str): Column capturing ingest time.
    """
    conn = create_connection_from_config()
    with conn.get_connection() as db_conn:
        # Get the N most recent batch_ids
        batch_q = (
            f"SELECT {batch_id_column}, MAX({timestamp_column}) as ts "
            f"FROM {table_name} "
            f"GROUP BY {batch_id_column} "
            f"ORDER BY ts DESC LIMIT {n_batches_to_keep}"
        )
        latest_batches_df = pd.read_sql(batch_q, db_conn)
        if latest_batches_df.empty:
            logger.warning(f"No batches found in {table_name} to prune.")
            return
        keep_batches = latest_batches_df[batch_id_column].tolist()
        batches_for_sql = ",".join(f"'{b}'" for b in keep_batches)
        del_sql = (
            f"DELETE FROM {table_name} "
            f"WHERE {batch_id_column} NOT IN ({batches_for_sql})"
        )
        db_conn.execute(del_sql)
        logger.info(f"🧹 Pruned {table_name} to keep only the latest {n_batches_to_keep} batches (batch_ids: {keep_batches[:5]}...).")

# Example manual use:
# prune_to_latest_n_batches('raw_articles')
# prune_to_latest_n_batches('preprocessed_articles')
