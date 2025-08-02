import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

# Setup logger properly
try:
    from log_config import setup_logger
    logger = setup_logger(__name__)
except ImportError:
    logger = logging.getLogger(__name__)

def get_last_timestamp(file_path: str) -> str:
    """Reads the timestamp from the file with fallback to default"""
    if not os.path.exists(file_path):
        # Return a default timestamp (30 minutes ago) if file doesn't exist
        default_time = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=30)
        logger.info(f"📅 Timestamp file not found, using default: {default_time.isoformat()}")
        return default_time.isoformat()
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            timestamp = f.read().strip()
            if not timestamp:
                logger.warning(f"⚠️ Empty timestamp file: {file_path}")
                default_time = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=30)
                return default_time.isoformat()
            return timestamp
    except Exception as e:
        logger.error(f"❌ Error reading timestamp from {file_path}: {e}")
        default_time = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=30)
        return default_time.isoformat()

def save_last_timestamp(file_path: str, timestamp: str):
    """Writes the timestamp to the file with error handling"""
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(timestamp)
        logger.debug(f"💾 Saved timestamp: {timestamp}")
    except Exception as e:
        logger.error(f"❌ Failed to save timestamp to {file_path}: {e}")

def save_last_batch_id(batch_id: str, path: str = None) -> bool:
    """Writes the latest batch ID to a fixed path with error handling"""
    if path is None:
        # Use project root for the batch ID file
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        path = os.path.join(project_root, "last_processed_batchid.txt")
    
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(batch_id)
        logger.debug(f"💾 Saved batch ID: {batch_id}")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to save batch ID to {path}: {e}")
        return False

def get_last_batch_id(path: str = None) -> Optional[str]:
    """Reads the latest batch ID from a fixed path"""
    if path is None:
        # Use project root for the batch ID file
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        path = os.path.join(project_root, "last_processed_batchid.txt")
    
    if not os.path.exists(path):
        logger.info(f"📄 Batch ID file not found: {path}")
        return None
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            batch_id = f.read().strip()
            if not batch_id:
                logger.warning(f"⚠️ Empty batch ID file: {path}")
                return None
            return batch_id
    except Exception as e:
        logger.error(f"❌ Error reading batch ID from {path}: {e}")
        return None



def get_scheduler_status() -> Dict[str, Any]:
    """Get current scheduler status from state file"""
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    status_file = os.path.join(project_root, "scheduler_status.json")
    
    default_status = {
        "running": False,
        "last_cycle": None,
        "cycle_count": 0,
        "last_error": None,
        "pid": None
    }
    
    if not os.path.exists(status_file):
        return default_status
    
    try:
        with open(status_file, 'r', encoding='utf-8') as f:
            status = json.load(f)
            return {**default_status, **status}
    except Exception as e:
        logger.error(f"❌ Error reading scheduler status: {e}")
        return default_status

def save_scheduler_status(status: Dict[str, Any]) -> bool:
    """Save scheduler status to state file"""
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    status_file = os.path.join(project_root, "scheduler_status.json")
    
    try:
        with open(status_file, 'w', encoding='utf-8') as f:
            json.dump(status, f, indent=2, default=str)
        return True
    except Exception as e:
        logger.error(f"❌ Error saving scheduler status: {e}")
        return False

def get_log_stats(log_dir: str = "logs") -> Dict[str, Dict[str, Any]]:
    """Get statistics about log files"""
    log_stats = {}
    
    if not os.path.exists(log_dir):
        logger.warning(f"⚠️ Log directory not found: {log_dir}")
        return log_stats
    
    try:
        for filename in os.listdir(log_dir):
            if filename.endswith(('.log', '.json')):
                file_path = os.path.join(log_dir, filename)
                try:
                    stat = os.stat(file_path)
                    log_stats[filename] = {
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                        "size_bytes": stat.st_size
                    }
                except Exception as e:
                    logger.warning(f"⚠️ Error getting stats for {filename}: {e}")
                    
    except Exception as e:
        logger.error(f"❌ Error reading log directory {log_dir}: {e}")
    
    return log_stats

def cleanup_old_files(directory: str, max_age_days: int = 7, pattern: str = "*.log") -> int:
    """Clean up old files in a directory"""
    if not os.path.exists(directory):
        return 0
    
    deleted_count = 0
    cutoff_time = datetime.now() - timedelta(days=max_age_days)
    
    try:
        import glob
        files = glob.glob(os.path.join(directory, pattern))
        
        for file_path in files:
            try:
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_time < cutoff_time:
                    os.remove(file_path)
                    deleted_count += 1
                    logger.debug(f"🗑️ Deleted old file: {file_path}")
            except Exception as e:
                logger.warning(f"⚠️ Error deleting {file_path}: {e}")
                
    except Exception as e:
        logger.error(f"❌ Error during cleanup in {directory}: {e}")
    
    return deleted_count

def ensure_directory_exists(directory: str) -> bool:
    """Ensure a directory exists, create if it doesn't"""
    try:
        os.makedirs(directory, exist_ok=True)
        return True
    except Exception as e:
        logger.error(f"❌ Failed to create directory {directory}: {e}")
        return False

def read_json_file(file_path: str) -> Optional[Dict[str, Any]]:
    """Safely read a JSON file"""
    if not os.path.exists(file_path):
        return None
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"❌ Error reading JSON file {file_path}: {e}")
        return None

def write_json_file(file_path: str, data: Dict[str, Any]) -> bool:
    """Safely write a JSON file"""
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"❌ Error writing JSON file {file_path}: {e}")
        return False

def get_database_metrics() -> Dict[str, Any]:
    """Get current database metrics for dashboard"""
    try:
        from database.sql_connection import create_connection_from_config
        from sqlalchemy import text
        
        conn = create_connection_from_config()
        metrics = {
            "raw_articles": 0,
            "preprocessed_articles": 0,
            "topic_results": 0,
            "total_topics": 0,
            "last_batch_id": get_last_batch_id(),
            "connection_status": "disconnected"
        }
        
        with conn.get_connection() as db_conn:
            # Test connection
            db_conn.execute(text("SELECT 1"))
            metrics["connection_status"] = "connected"
            
            # Get raw articles count
            result = db_conn.execute(text("SELECT COUNT(*) FROM raw_articles"))
            metrics["raw_articles"] = result.scalar() or 0
            
            # Get preprocessed articles count
            result = db_conn.execute(text("SELECT COUNT(*) FROM preprocessed_articles"))
            metrics["preprocessed_articles"] = result.scalar() or 0
            
            # Get topic results count
            result = db_conn.execute(text("SELECT COUNT(*) FROM topic_results"))
            metrics["topic_results"] = result.scalar() or 0
            
            # Get unique topics count
            result = db_conn.execute(text("SELECT COUNT(DISTINCT topic_id) FROM topic_results"))
            metrics["total_topics"] = result.scalar() or 0
            
        return metrics
        
    except Exception as e:
        logger.error(f"❌ Error getting database metrics: {e}")
        return {
            "raw_articles": 0,
            "preprocessed_articles": 0,
            "topic_results": 0,
            "total_topics": 0,
            "last_batch_id": None,
            "connection_status": "error",
            "error": str(e)
        }
