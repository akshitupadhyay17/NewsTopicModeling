import logging
import os
import sys
import json
from logging.handlers import RotatingFileHandler

# --- Add parent directory to path for imports ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# --- Create logs directory if it doesn't exist ---
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# --- Default log paths ---
DEFAULT_PLAIN_LOG = os.path.join(LOG_DIR, "pipeline.log")
DEFAULT_JSON_LOG = os.path.join(LOG_DIR, "pipeline_log.json")

# --- Time format for all logs ---
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S"

# --- Environment flag for controlling dev/prod behavior ---
ENV = os.getenv("ENV", "DEV").upper()


# --- JSON Formatter ---
class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        return json.dumps(log_record, ensure_ascii=False)


# --- Optional: Filter to Exclude Test Modules ---
class ExcludeModulesFilter(logging.Filter):
    def __init__(self, excluded_modules):
        self.excluded_modules = excluded_modules

    def filter(self, record):
        return record.module not in self.excluded_modules


# --- Logger Setup ---
def setup_logger(name=__name__,
                 log_file=DEFAULT_PLAIN_LOG,
                 json_log_file=DEFAULT_JSON_LOG,
                 level=None,
                 exclude_modules=None):
    logger = logging.getLogger(name)
    logger.setLevel(level or os.getenv("LOG_LEVEL", "INFO").upper())
    logger.handlers.clear()
    logger.propagate = False

    # --- Optional Filter ---
    if exclude_modules is None:
        exclude_modules = ["test_logging"]

    filter_modules = ExcludeModulesFilter(exclude_modules)

    # --- Plain text log handler ---
    text_handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    text_handler.setFormatter(logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(module)s | %(message)s",
        datefmt=TIME_FORMAT
    ))
    logger.addHandler(text_handler)

    # --- JSON log handler ---
    json_handler = RotatingFileHandler(json_log_file, maxBytes=1_000_000, backupCount=5 , encoding="utf-8")
    json_handler.setFormatter(JsonFormatter(datefmt=TIME_FORMAT))
    json_handler.addFilter(filter_modules)
    logger.addHandler(json_handler)

    # --- Console handler (optional for dev only) ---
    if ENV == "DEV":
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(message)s",
            datefmt=TIME_FORMAT
        ))
        console_handler.addFilter(filter_modules)
        logger.addHandler(console_handler)

    return logger
