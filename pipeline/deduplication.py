"""
Deduplication utilities for news article ingestion.
Deduplication is performed within a rolling window of the latest N batches for efficiency.
"""
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import hashlib
import pandas as pd
from typing import List
from database.sql_connection import create_connection_from_config


def compute_article_hash(row: pd.Series, fields: List[str] = ["title", "content"]) -> str:
    """Create a stable hash from selected fields (e.g., title+content)."""
    concat_data = ''.join(str(row[field]) for field in fields if pd.notnull(row[field]))
    return hashlib.md5(concat_data.encode("utf-8")).hexdigest()

def mark_duplicates(df: pd.DataFrame, hash_column="article_hash", hash_fields: List[str] = None) -> pd.DataFrame:
    """
    Adds a hash column (if missing), and a 'is_duplicate' column (True/False) based on the hash.
    - hash_fields: which columns to use (default: ['title', 'content'])
    """
    if hash_fields is None:
        hash_fields = ["title", "content"]
    if hash_column not in df.columns:
        df[hash_column] = df.apply(lambda row: compute_article_hash(row, hash_fields), axis=1)
    df["is_duplicate"] = df.duplicated(subset=[hash_column], keep="first")
    return df

def filter_unique_articles(df: pd.DataFrame, hash_column="article_hash", hash_fields: List[str] = None) -> pd.DataFrame:
    """
    Return only unique articles (dropping duplicates, keeping first occurrence) within the DataFrame.
    """
    if hash_fields is None:
        hash_fields = ["title", "content"]
    if hash_column not in df.columns:
        df[hash_column] = df.apply(lambda row: compute_article_hash(row, hash_fields), axis=1)
    return df.drop_duplicates(subset=[hash_column], keep="first").reset_index(drop=True)

def get_recent_article_hashes(n_batches: int = 72, table: str = "raw_articles") -> set:
    """
    Get article_hashes in the latest N batches from the DB for windowed deduplication.
    """
    conn = create_connection_from_config()
    with conn.get_connection() as db_conn:
        # Find latest N batch_ids (by timestamp/order)
        recent_batches = pd.read_sql(
            f"SELECT DISTINCT batch_id, MAX(ingestion_timestamp) as ts FROM {table} "
            f"GROUP BY batch_id ORDER BY ts DESC LIMIT {n_batches}",
            db_conn,
        )["batch_id"].tolist()
        if not recent_batches:
            return set()
        batch_list = "','".join(str(b) for b in recent_batches)
        # Collect all hashes in these batches
        hashes = pd.read_sql(
            f"SELECT article_hash FROM {table} WHERE batch_id IN ('{batch_list}')",
            db_conn,
        )["article_hash"].tolist()
        return set(hashes)

def deduplicate_against_recent_batches(articles_df: pd.DataFrame, n_batches: int = 72, table: str = "raw_articles", hash_fields: List[str] = None) -> pd.DataFrame:
    """
    Deduplicate articles_df against all article_hashes observed in the latest N batches in DB.
    """
    if hash_fields is None:
        hash_fields = ["title", "content"]
    # Compute hash for incoming articles if missing
    if "article_hash" not in articles_df.columns:
        articles_df["article_hash"] = articles_df.apply(lambda row: compute_article_hash(row, hash_fields), axis=1)
    # Get hashes from DB
    previous_hashes = get_recent_article_hashes(n_batches=n_batches, table=table)
    deduped_df = articles_df[~articles_df["article_hash"].isin(previous_hashes)].copy()
    return deduped_df.reset_index(drop=True)

# Example usage
if __name__ == "__main__":
    sample = pd.DataFrame({
        "title": ["Article 1", "Article 2", "Article 1", "Article 3"],
        "content": [
            "This is the first article.",
            "Second news story goes here.",
            "This is the first article.",  # duplicate
            "Another unique article."
        ]
    })
    deduped = filter_unique_articles(sample)
    print("In-memory dedup:\n", deduped)
    # For real workflow: deduplicate_against_recent_batches(sample, n_batches=72)
