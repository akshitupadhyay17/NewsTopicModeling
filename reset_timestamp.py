import os
from datetime import datetime, timezone, timedelta

# Delete timestamp file to trigger bootstrap
timestamp_file = "last_processed_timestamp.txt"
if os.path.exists(timestamp_file):
    os.remove(timestamp_file)
    print("🗑️ Deleted timestamp file - next run will bootstrap fresh data")

# Also delete batch ID file
batch_file = "last_processed_batchid.txt"
if os.path.exists(batch_file):
    os.remove(batch_file)
    print("🗑️ Deleted batch ID file")

print("✅ Reset complete - restart your scheduler!")