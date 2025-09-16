"""
Database maintenance utilities for the topic modeling pipeline.
Handles cleanup, pruning, and optimization tasks.
"""

import os
import sys
import pandas as pd
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config

# Setup logging
try:
    from log_config import setup_logger
    logger = setup_logger(__name__)
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

def prune_to_latest_n_batches(
    table_name: str, 
    n_batches: int, 
    batch_column: str = "batch_id", 
    timestamp_column: str = "ingestion_timestamp"
) -> int:
    """
    Keep only the latest N batches in a table, delete older ones.
    Returns the number of rows deleted.
    """
    conn = create_connection_from_config()
    
    try:
        with conn.get_connection() as db_conn:
            # Get the latest N batch IDs
            latest_batches_query = f"""
                SELECT DISTINCT {batch_column}
                FROM (
                    SELECT {batch_column}, MAX({timestamp_column}) as latest_ts
                    FROM {table_name}
                    WHERE {batch_column} IS NOT NULL
                    GROUP BY {batch_column}
                    ORDER BY latest_ts DESC
                    LIMIT {n_batches}
                ) recent_batches
            """
            
            latest_batches_df = pd.read_sql(latest_batches_query, db_conn)
            
            if latest_batches_df.empty:
                logger.info(f"🟡 No batches found in {table_name} to prune")
                return 0
            
            latest_batch_ids = latest_batches_df[batch_column].tolist()
            
            # Count rows that will be deleted
            count_query = f"""
                SELECT COUNT(*) as count_to_delete
                FROM {table_name}
                WHERE {batch_column} NOT IN ({','.join(['%s'] * len(latest_batch_ids))})
            """
            
            count_result = pd.read_sql(count_query, db_conn, params=latest_batch_ids)
            rows_to_delete = count_result.iloc[0]['count_to_delete']
            
            if rows_to_delete == 0:
                logger.info(f"🟢 No old batches to prune from {table_name}")
                return 0
            
            # Delete old batches
            delete_query = f"""
                DELETE FROM {table_name}
                WHERE {batch_column} NOT IN ({','.join(['%s'] * len(latest_batch_ids))})
            """
            
            cursor = db_conn.execute(delete_query, latest_batch_ids)
            db_conn.commit()
            
            logger.info(f"🧹 Pruned {rows_to_delete} old rows from {table_name}, kept {n_batches} latest batches")
            return rows_to_delete
            
    except Exception as e:
        logger.exception(f"❌ Failed to prune {table_name}: {e}")
        return 0

def cleanup_orphaned_records() -> Dict[str, int]:
    """
    Clean up orphaned records across related tables.
    Returns count of cleaned records per table.
    """
    conn = create_connection_from_config()
    cleanup_counts = {}
    
    try:
        with conn.get_connection() as db_conn:
            # Clean orphaned preprocessed_articles (no corresponding raw_articles)
            orphaned_preprocessed_query = """
                DELETE pa FROM preprocessed_articles pa
                LEFT JOIN raw_articles ra ON pa.article_id = ra.article_id
                WHERE ra.article_id IS NULL
            """
            
            cursor = db_conn.execute(orphaned_preprocessed_query)
            cleanup_counts['orphaned_preprocessed'] = cursor.rowcount
            
            # Clean orphaned topic_results (no corresponding preprocessed_articles)
            orphaned_topic_results_query = """
                DELETE tr FROM topic_results tr
                LEFT JOIN preprocessed_articles pa ON tr.preprocessed_id = pa.preprocessed_id
                WHERE pa.preprocessed_id IS NULL
            """
            
            cursor = db_conn.execute(orphaned_topic_results_query)
            cleanup_counts['orphaned_topic_results'] = cursor.rowcount
            
            db_conn.commit()
            
            total_cleaned = sum(cleanup_counts.values())
            logger.info(f"🧹 Cleaned {total_cleaned} orphaned records: {cleanup_counts}")
            
    except Exception as e:
        logger.exception(f"❌ Orphaned records cleanup failed: {e}")
        cleanup_counts['error'] = str(e)
    
    return cleanup_counts

def cleanup_old_logs(log_dir: str = "logs", days_to_keep: int = 30) -> int:
    """
    Clean up old log files older than specified days.
    Returns number of files deleted.
    """
    if not os.path.exists(log_dir):
        logger.info(f"📁 Log directory {log_dir} does not exist")
        return 0
    
    try:
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        deleted_count = 0
        
        for filename in os.listdir(log_dir):
            file_path = os.path.join(log_dir, filename)
            
            if os.path.isfile(file_path):
                file_modified = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                if file_modified < cutoff_date:
                    try:
                        os.remove(file_path)
                        deleted_count += 1
                        logger.debug(f"🗑️ Deleted old log file: {filename}")
                    except OSError as e:
                        logger.warning(f"⚠️ Could not delete {filename}: {e}")
        
        logger.info(f"🧹 Cleaned {deleted_count} old log files (older than {days_to_keep} days)")
        return deleted_count
        
    except Exception as e:
        logger.exception(f"❌ Log cleanup failed: {e}")
        return 0

def optimize_database_tables() -> Dict[str, str]:
    """
    Run database optimization on main tables.
    Returns optimization status for each table.
    """
    conn = create_connection_from_config()
    optimization_results = {}
    
    tables_to_optimize = [
        "raw_articles",
        "preprocessed_articles", 
        "topic_results",
        "topics"
    ]
    
    try:
        with conn.get_connection() as db_conn:
            for table in tables_to_optimize:
                try:
                    # MySQL OPTIMIZE TABLE command
                    optimize_query = f"OPTIMIZE TABLE {table}"
                    result = db_conn.execute(optimize_query)
                    optimization_results[table] = "success"
                    logger.info(f"✅ Optimized table: {table}")
                    
                except Exception as e:
                    optimization_results[table] = f"failed: {str(e)}"
                    logger.warning(f"⚠️ Failed to optimize {table}: {e}")
            
            db_conn.commit()
            
    except Exception as e:
        logger.exception(f"❌ Database optimization failed: {e}")
        optimization_results['general_error'] = str(e)
    
    return optimization_results

def get_database_stats() -> Dict[str, Any]:
    """
    Get database statistics for monitoring.
    """
    conn = create_connection_from_config()
    
    try:
        with conn.get_connection() as db_conn:
            stats = {}
            
            # Table row counts
            tables = ["raw_articles", "preprocessed_articles", "topic_results", "topics"]
            for table in tables:
                try:
                    count_query = f"SELECT COUNT(*) as count FROM {table}"
                    result = pd.read_sql(count_query, db_conn)
                    stats[f"{table}_count"] = int(result.iloc[0]['count'])
                except Exception as e:
                    stats[f"{table}_count"] = f"error: {e}"
            
            # Recent batch info
            try:
                recent_batches_query = """
                    SELECT COUNT(DISTINCT batch_id) as batch_count,
                           MAX(ingestion_timestamp) as latest_ingestion
                    FROM raw_articles
                    WHERE ingestion_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
                """
                recent_result = pd.read_sql(recent_batches_query, db_conn)
                stats['recent_batches_24h'] = int(recent_result.iloc[0]['batch_count'])
                stats['latest_ingestion'] = str(recent_result.iloc[0]['latest_ingestion'])
            except Exception as e:
                stats['recent_batches_24h'] = f"error: {e}"
            
            # Database size (MySQL specific)
            try:
                size_query = """
                    SELECT 
                        ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS db_size_mb
                    FROM information_schema.tables 
                    WHERE table_schema = DATABASE()
                """
                size_result = pd.read_sql(size_query, db_conn)
                stats['database_size_mb'] = float(size_result.iloc[0]['db_size_mb'])
            except Exception as e:
                stats['database_size_mb'] = f"error: {e}"
            
            stats['stats_timestamp'] = datetime.now().isoformat()
            
    except Exception as e:
        logger.exception(f"❌ Failed to get database stats: {e}")
        stats = {"error": str(e)}
    
    return stats

def run_full_maintenance(
    n_batches_to_keep: int = 72,
    cleanup_logs: bool = True,
    optimize_db: bool = False
) -> Dict[str, Any]:
    """
    Run complete maintenance routine.
    """
    logger.info("🧹 Starting full maintenance routine...")
    
    maintenance_results = {
        "start_time": datetime.now().isoformat(),
        "tasks": {}
    }
    
    # 1. Prune old batches
    try:
        tables_to_prune = [
            ("raw_articles", "batch_id", "ingestion_timestamp"),
            ("preprocessed_articles", "batch_id", "preprocessing_timestamp")
        ]
        
        for table, batch_col, ts_col in tables_to_prune:
            deleted = prune_to_latest_n_batches(table, n_batches_to_keep, batch_col, ts_col)
            maintenance_results["tasks"][f"prune_{table}"] = {"deleted_rows": deleted}
            
    except Exception as e:
        maintenance_results["tasks"]["pruning"] = {"error": str(e)}
    
    # 2. Clean orphaned records
    try:
        cleanup_counts = cleanup_orphaned_records()
        maintenance_results["tasks"]["cleanup_orphaned"] = cleanup_counts
    except Exception as e:
        maintenance_results["tasks"]["cleanup_orphaned"] = {"error": str(e)}
    
    # 3. Clean old logs
    if cleanup_logs:
        try:
            deleted_logs = cleanup_old_logs()
            maintenance_results["tasks"]["cleanup_logs"] = {"deleted_files": deleted_logs}
        except Exception as e:
            maintenance_results["tasks"]["cleanup_logs"] = {"error": str(e)}
    
    # 4. Optimize database
    if optimize_db:
        try:
            optimization_results = optimize_database_tables()
            maintenance_results["tasks"]["optimize_db"] = optimization_results
        except Exception as e:
            maintenance_results["tasks"]["optimize_db"] = {"error": str(e)}
    
    # 5. Get final stats
    try:
        final_stats = get_database_stats()
        maintenance_results["final_stats"] = final_stats
    except Exception as e:
        maintenance_results["final_stats"] = {"error": str(e)}
    
    maintenance_results["end_time"] = datetime.now().isoformat()
    
    logger.info("✅ Full maintenance routine completed")
    return maintenance_results

# CLI interface
if __name__ == "__main__":
    import argparse
    import json
    
    parser = argparse.ArgumentParser(description="Database maintenance utilities")
    parser.add_argument("--prune", type=int, help="Prune to keep N latest batches")
    parser.add_argument("--cleanup-orphaned", action="store_true", help="Clean orphaned records")
    parser.add_argument("--cleanup-logs", action="store_true", help="Clean old log files")
    parser.add_argument("--optimize", action="store_true", help="Optimize database tables")
    parser.add_argument("--stats", action="store_true", help="Show database statistics")
    parser.add_argument("--full", action="store_true", help="Run full maintenance")
    
    args = parser.parse_args()
    
    if args.prune:
        for table in ["raw_articles", "preprocessed_articles"]:
            ts_col = "ingestion_timestamp" if table == "raw_articles" else "preprocessing_timestamp"
            deleted = prune_to_latest_n_batches(table, args.prune, "batch_id", ts_col)
            print(f"{table}: {deleted} rows deleted")
    
    elif args.cleanup_orphaned:
        results = cleanup_orphaned_records()
        print(json.dumps(results, indent=2))
    
    elif args.cleanup_logs:
        deleted = cleanup_old_logs()
        print(f"Deleted {deleted} old log files")
    
    elif args.optimize:
        results = optimize_database_tables()
        print(json.dumps(results, indent=2))
    
    elif args.stats:
        stats = get_database_stats()
        print(json.dumps(stats, indent=2))
    
    elif args.full:
        results = run_full_maintenance()
        print(json.dumps(results, indent=2))
    
    else:
        parser.print_help()
