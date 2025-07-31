import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

def quick_status():
    """Quick system status check"""
    print('🔍 Quick System Status Check...')
    
    try:
        from database.sql_connection import create_connection_from_config
        from sqlalchemy import text
        from utils.file_utils import get_last_batch_id
        
        conn = create_connection_from_config()
        
        # 1. Check batch tracking
        batch_id = get_last_batch_id()
        print(f'📋 Last Batch ID: {batch_id}')
        
        # 2. Quick table counts
        with conn.get_connection() as db_conn:
            tables = {
                'raw_articles': 'Raw articles',
                'preprocessed_articles': 'Preprocessed', 
                'topic_results': 'Topic results',
                'topics': 'Topics'
            }
            
            for table, label in tables.items():
                result = db_conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.fetchone()[0]
                print(f'📊 {label}: {count}')
        
        print('✅ Status check complete')
        
    except Exception as e:
        print(f'❌ Status check failed: {e}')

if __name__ == "__main__":
    quick_status()

