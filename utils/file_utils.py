import os

def get_last_timestamp(file_path: str) -> str:
    """Reads the timestamp from the file."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"{file_path} does not exist")
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read().strip()

def save_last_timestamp(file_path: str, timestamp_str: str):
    """Writes the timestamp to the file."""
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(timestamp_str)

def save_last_batch_id(batch_id: str, path="pipeline/last_processed_batchid.txt"):
    """Writes the latest batch ID to a fixed path."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(batch_id)

def get_last_batch_id(path="pipeline/last_processed_batchid.txt") -> str:
    """Reads the latest batch ID from a fixed path."""
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()
