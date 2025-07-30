"""
Deduplication utilities for news article ingestion.
Performs rolling deduplication against latest N batches stored in DB.
"""

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import hashlib
import pandas as pd
from typing import List, Set
from database.sql_connection import create_connection_from_config

# Setup logging
try:
    from log_config import setup_logger
    logger = setup_logger(__name__)
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

# Fields to consider for deduplication (can be extended)
DEFAULT_HASH_FIELDS = ["title", "content"]

def compute_article_hash(row: pd.Series, fields: List[str] = DEFAULT_HASH_FIELDS) -> str:
    """
    Create a stable MD5 hash based on specified fields (e.g., title + content).
    Handles null fields safely.
    """
    try:
        concat_data = ''.join(str(row[field]) for field in fields if pd.notnull(row[field]))
        return hashlib.md5(concat_data.encode("utf-8")).hexdigest()
    except Exception as e:
        logger.error(f"Error computing hash for row: {e}")
        return ""

def add_article_hash_column(df: pd.DataFrame, hash_fields: List[str] = DEFAULT_HASH_FIELDS) -> pd.DataFrame:
    """Adds 'article_hash' column to a DataFrame if not present."""
    if "article_hash" not in df.columns:
        logger.debug("🔑 Computing article_hash for DataFrame")
        df["article_hash"] = df.apply(lambda row: compute_article_hash(row, hash_fields), axis=1)
    return df

def mark_duplicates(df: pd.DataFrame, hash_fields: List[str] = DEFAULT_HASH_FIELDS) -> pd.DataFrame:
    """
    Mark duplicates using article_hash. Keeps first occurrence.
    Adds `article_hash` and `is_duplicate` columns.
    """
    df = add_article_hash_column(df, hash_fields)
    df["is_duplicate"] = df.duplicated(subset=["article_hash"], keep="first")
    logger.info(f"🟠 Marked {df['is_duplicate'].sum()} duplicates out of {len(df)} articles in batch")
    return df

def filter_unique_articles(df: pd.DataFrame, hash_fields: List[str] = DEFAULT_HASH_FIELDS) -> pd.DataFrame:
    """
    Returns only unique rows based on article_hash (in-memory deduplication).
    """
    df = add_article_hash_column(df, hash_fields)
    unique_df = df.drop_duplicates(subset=["article_hash"], keep="first").reset_index(drop=True)
    logger.info(f"🟢 Filtered down to {len(unique_df)} unique articles from {len(df)}")
    return unique_df

def get_recent_article_hashes(n_batches: int = 72, table: str = "raw_articles") -> Set[str]:
    """
    Fetch all article_hashes from the latest N batches from the DB.
    """
    conn = create_connection_from_config()
    try:
        with conn.get_connection() as db_conn:
            logger.info(f"🗂️ Fetching article hashes from last {n_batches} batches...")
            
            # Get recent batch IDs first
            recent_batches_query = f"""
                SELECT DISTINCT batch_id 
                FROM (
                    SELECT batch_id, MAX(ingestion_timestamp) as ts 
                    FROM {table}
                    WHERE batch_id IS NOT NULL
                    GROUP BY batch_id 
                    ORDER BY ts DESC 
                    LIMIT {n_batches}
                ) recent
            """
            recent_batches = pd.read_sql(recent_batches_query, db_conn)
            
            if recent_batches.empty:
                logger.warning("⚠️ No recent batches found.")
                return set()

            batch_list = recent_batches["batch_id"].tolist()
            batch_placeholders = ",".join(f"'{b}'" for b in batch_list)
            
            # Get hashes from those batches
            hashes_query = f"""
                SELECT DISTINCT article_hash 
                FROM {table} 
                WHERE batch_id IN ({batch_placeholders}) 
                AND article_hash IS NOT NULL
            """
            hashes_df = pd.read_sql(hashes_query, db_conn)

            hash_set = set(hashes_df["article_hash"].dropna().unique())
            logger.info(f"🧠 Loaded {len(hash_set)} recent article hashes from DB.")
            return hash_set
            
    except Exception as e:
        logger.error(f"❌ Failed to get recent hashes: {e}")
        return set()

def deduplicate_against_recent_batches(
    articles_df: pd.DataFrame,
    n_batches: int = 72,  # Last 72 batches (24 hours)
    table: str = "raw_articles",
    hash_fields: List[str] = DEFAULT_HASH_FIELDS
) -> pd.DataFrame:
    """
    Deduplicate incoming articles_df against article_hashes seen in latest N batches in DB.
    """
    if articles_df.empty:
        logger.warning("🚫 No articles provided for deduplication.")
        return articles_df

    logger.info("🚿 Starting cross-batch deduplication...")
    articles_df = add_article_hash_column(articles_df, hash_fields)
    existing_hashes = get_recent_article_hashes(n_batches=n_batches, table=table)

    before = len(articles_df)
    filtered_df = articles_df[~articles_df["article_hash"].isin(existing_hashes)].copy()
    after = len(filtered_df)

    logger.info(f"✅ Removed {before - after} duplicates from incoming data ({after} remain).")
    return filtered_df.reset_index(drop=True)

# Test
if __name__ == "__main__":
    test_df = pd.DataFrame({
        "title": ["A", "B", "A", "C"],
        "content": ["x", "y", "x", "z"]
    })
    deduped = filter_unique_articles(test_df)
    print("Result:\n", deduped)
