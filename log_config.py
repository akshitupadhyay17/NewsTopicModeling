import logging
import os
import json
from logging.handlers import RotatingFileHandler

# --- Custom Formatter for JSON Logs --- #
class JSONFormatter(logging.Formatter):
    def format(self, record):
        if hasattr(record, "json"):
            return json.dumps(record.json, ensure_ascii=False)
        return super().format(record)

# --- Logger Setup --- #
def setup_logger(name: str, level=logging.INFO):
    os.makedirs("logs", exist_ok=True)

    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if logger already exists
    if logger.hasHandlers():
        return logger

    logger.setLevel(level)
    logger.propagate = False  # Prevent duplicate logs in root handlers

    # --- Text Log Handler (Rotating) --- #
    file_handler = RotatingFileHandler(
        "logs/pipeline.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    ))

    # --- JSON Log Handler (Rotating) --- #
    json_handler = RotatingFileHandler(
        "logs/pipeline_log.json", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    json_handler.setFormatter(JSONFormatter())

    # --- Console Log Handler --- #
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(
        "%(levelname)s - %(message)s"
    ))

    # --- Add Handlers --- #
    logger.addHandler(file_handler)
    logger.addHandler(json_handler)
    logger.addHandler(console_handler)

    return logger
