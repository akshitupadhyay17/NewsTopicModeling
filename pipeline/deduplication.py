"""
Deduplication utilities for news article ingestion.
Performs rolling deduplication against latest N batches stored in DB.
"""
<<<<<<< HEAD
import sys
import os
=======
import os
import sys
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import hashlib
import pandas as pd
from typing import List, Set
from database.sql_connection import create_connection_from_config
from log_config import setup_logger

<<<<<<< HEAD
logger = setup_logger(__name__)
=======

def compute_article_hash(row: pd.Series, fields: List[str] = ["title", "content"]) -> str:
    """Create a stable hash from selected fields (e.g., title+content)."""
    concat_data = ''.join(str(row[field]) for field in fields if pd.notnull(row[field]))
    return hashlib.md5(concat_data.encode("utf-8")).hexdigest()
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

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
    with conn.get_connection() as db_conn:
        logger.info(f"🗂️ Fetching article hashes from last {n_batches} batches...")
        recent_batches = pd.read_sql(
            f"""
            SELECT DISTINCT batch_id 
            FROM (
                SELECT batch_id, MAX(ingestion_timestamp) as ts 
                FROM {table}
                GROUP BY batch_id 
                ORDER BY ts DESC 
                LIMIT {n_batches}
            ) recent
            """,
            db_conn
        )["batch_id"].tolist()

        if not recent_batches:
            logger.warning("⚠️ No recent batches found.")
            return set()

        batch_placeholders = ",".join(f"'{b}'" for b in recent_batches)
        hashes_df = pd.read_sql(
            f"SELECT article_hash FROM {table} WHERE batch_id IN ({batch_placeholders})",
            db_conn
        )

        hash_set = set(hashes_df["article_hash"].dropna().unique())
        logger.info(f"🧠 Loaded {len(hash_set)} recent article hashes from DB.")
        return hash_set

def deduplicate_against_recent_batches(
    articles_df: pd.DataFrame,
    n_batches: int = 72,
    table: str = "raw_articles",
    hash_fields: List[str] = DEFAULT_HASH_FIELDS
) -> pd.DataFrame:
    """
    Deduplicate incoming articles_df against article_hashes seen in latest N batches in DB.
    Keeps only new, unseen articles.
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
