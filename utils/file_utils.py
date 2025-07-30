import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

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

def save_last_batch_id(batch_id: str, path: str = "pipeline/last_processed_batchid.txt"):
    """Writes the latest batch ID to a fixed path with error handling"""
    
def get_last_batch_id(path: str = "pipeline/last_processed_batchid.txt") -> Optional[str]:
    """Reads the latest batch ID from a fixed path"""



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
