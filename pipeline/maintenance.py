import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import logging
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def prune_to_latest_n_batches(
    table_name: str,
    n_batches_to_keep: int = 72,
    batch_id_column: str = "batch_id",
    timestamp_column: str = "ingestion_timestamp"
):
    """
    Keeps only the latest N batches in a given table, based on ingestion timestamp.

    Args:
        table_name (str): The name of the table to prune (e.g., 'raw_articles').
        n_batches_to_keep (int): Number of recent batches to keep.
        batch_id_column (str): The column containing batch identifiers.
        timestamp_column (str): Timestamp column used to determine recency.
    """
    conn = create_connection_from_config()

    try:
        with conn.engine.connect() as db_conn:
            logger.info(f"🔍 Checking latest {n_batches_to_keep} batches from {table_name}...")

            # Step 1: Get latest N batch IDs based on timestamp
            query = f"""
                SELECT {batch_id_column}, MAX({timestamp_column}) AS ts
                FROM {table_name}
                GROUP BY {batch_id_column}
                ORDER BY ts DESC
                LIMIT {n_batches_to_keep}
            """
            latest_batches_df = pd.read_sql(query, db_conn)

            if latest_batches_df.empty:
                logger.warning(f"⚠️ No batch data found in {table_name}. Skipping prune.")
                return

            keep_batches = latest_batches_df[batch_id_column].tolist()
            batches_for_sql = ",".join(f"'{b}'" for b in keep_batches)

            # Step 2: Delete all rows not in recent batches (inside a transaction)
            delete_sql = f"""
                DELETE FROM {table_name}
                WHERE {batch_id_column} NOT IN ({batches_for_sql})
            """

            with db_conn.begin():  # Start a transaction
                result = db_conn.execute(delete_sql)
                deleted_rows = result.rowcount or 0

            logger.info(f"🧹 Pruned {table_name}: Kept {len(keep_batches)} batches, deleted {deleted_rows} rows.")

    except Exception as e:
        logger.error(f"❌ Error pruning table {table_name}: {e}")
