import logging
import os
import json
import sys
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional

# --- Custom Formatter for JSON Logs --- #
class JSONFormatter(logging.Formatter):
    def format(self, record):
        # Create structured log entry
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": getattr(record, 'module', record.name),
            "function": getattr(record, 'funcName', ''),
            "line": getattr(record, 'lineno', 0)
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add custom fields if present
        if hasattr(record, "json"):
            log_entry.update(record.json)
        
        return json.dumps(log_entry, ensure_ascii=False)

# --- Enhanced Logger Setup --- #
def setup_logger(name: str, level=logging.INFO, log_dir: str = "logs"):
    """
    Enhanced logger setup with better file handling and error recovery
    """
    # Ensure log directory exists
    os.makedirs(log_dir, exist_ok=True)
    
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if logger already exists
    if logger.hasHandlers():
        return logger

    logger.setLevel(level)
    logger.propagate = False  # Prevent duplicate logs in root handlers

    try:
        # --- Text Log Handler (Rotating) --- #
        text_log_path = os.path.join(log_dir, "pipeline.log")
        file_handler = RotatingFileHandler(
            text_log_path, 
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=5, 
            encoding="utf-8"
        )
        file_handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(file_handler)

        # --- JSON Log Handler (Rotating) --- #
        json_log_path = os.path.join(log_dir, "pipeline_log.json")
        json_handler = RotatingFileHandler(
            json_log_path, 
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=5, 
            encoding="utf-8"
        )
        json_handler.setFormatter(JSONFormatter())
        logger.addHandler(json_handler)

        # --- Console Handler (for development) --- #
        if os.getenv("LOG_TO_CONSOLE", "false").lower() == "true":
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            ))
            logger.addHandler(console_handler)

        # --- Error Handler (separate file for errors) --- #
        error_log_path = os.path.join(log_dir, "errors.log")
        error_handler = RotatingFileHandler(
            error_log_path,
            maxBytes=2 * 1024 * 1024,  # 2MB
            backupCount=3,
            encoding="utf-8"
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s\n%(pathname)s:%(lineno)d",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(error_handler)

    except Exception as e:
        # Fallback to basic console logging if file setup fails
        print(f"Warning: Failed to setup file logging for {name}: {e}")
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        ))
        logger.addHandler(console_handler)

    return logger

def get_log_stats(log_dir: str = "logs") -> dict:
    """Get statistics about log files"""
    stats = {}
    
    if not os.path.exists(log_dir):
        return stats
    
    try:
        for filename in os.listdir(log_dir):
            if filename.endswith(('.log', '.json')):
                file_path = os.path.join(log_dir, filename)
                if os.path.isfile(file_path):
                    stats[filename] = {
                        "size_mb": round(os.path.getsize(file_path) / (1024 * 1024), 2),
                        "modified": datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()
                    }
    except Exception as e:
        print(f"Error getting log stats: {e}")
    
    return stats

def cleanup_old_logs(log_dir: str = "logs", days_to_keep: int = 30) -> int:
    """Clean up old log files"""
    from datetime import timedelta
    
    if not os.path.exists(log_dir):
        return 0
    
    try:
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        deleted_count = 0
        
        for filename in os.listdir(log_dir):
            if filename.endswith(('.log', '.json')):
                file_path = os.path.join(log_dir, filename)
                
                if os.path.isfile(file_path):
                    file_modified = datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_modified < cutoff_date:
                        try:
                            os.remove(file_path)
                            deleted_count += 1
                        except OSError:
                            pass  # Skip files that can't be deleted
        
        return deleted_count
        
    except Exception:
        return 0

# --- Module-level logger for this file --- #
logger = setup_logger(__name__)
