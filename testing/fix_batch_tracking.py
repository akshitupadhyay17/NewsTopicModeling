import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

print('🔧 Fixing Batch Tracking...')

def fix_batch_tracking():
    """Fix batch ID tracking and create proper test data"""
    
    try:
        from database.sql_connection import create_connection_from_config
        from sqlalchemy import text
        from utils.file_utils import save_last_batch_id
        
        conn = create_connection_from_config()
        
        # Find the most recent batch with data
        with conn.get_connection() as db_conn:
            result = db_conn.execute(text("""
                SELECT batch_id, COUNT(*) as article_count
                FROM raw_articles
                GROUP BY batch_id
                ORDER BY MAX(ingestion_timestamp) DESC
                LIMIT 1
            """))
            
            row = result.fetchone()
            if row:
                latest_batch = row[0]
                article_count = row[1]
                print(f'✅ Found latest batch: {latest_batch} ({article_count} articles)')
                
                # Save this as the last batch ID
                save_last_batch_id(latest_batch)
                print(f'✅ Updated last_batch_id to: {latest_batch}')
                
                return latest_batch
            else:
                print('❌ No batches found in database')
                return None
                
    except Exception as e:
        print(f'❌ Batch tracking fix failed: {e}')
        return None

if __name__ == "__main__":
    batch_id = fix_batch_tracking()
    if batch_id:
        print(f'\n✅ Batch tracking fixed! Latest batch: {batch_id}')
        print('\nNow run: python testing/test_pipeline.py')
    else:
        print('\n❌ Could not fix batch tracking')