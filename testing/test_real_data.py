import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

print('🔍 Testing with Real Data...')

def test_with_real_data():
    """Test pipeline with actual data in database"""
    
    try:
        from database.sql_connection import create_connection_from_config
        from sqlalchemy import text
        from pipeline.pipeline_runner import run_topic_pipeline
        
        conn = create_connection_from_config()
        
        # Find a real batch with data
        with conn.get_connection() as db_conn:
            result = db_conn.execute(text("""
                SELECT DISTINCT r.batch_id, COUNT(*) as article_count
                FROM raw_articles r
                LEFT JOIN preprocessed_articles p ON r.article_id = p.article_id
                WHERE p.article_id IS NULL
                GROUP BY r.batch_id
                ORDER BY article_count DESC
                LIMIT 1
            """))
            
            row = result.fetchone()
            if not row:
                print('❌ No unprocessed articles found')
                return False
            
            batch_id = row[0]
            article_count = row[1]
            print(f'✅ Found batch with {article_count} unprocessed articles: {batch_id}')
        
        # Run preprocessing and topic modeling
        print(f'\n🧠 Running pipeline for batch: {batch_id}')
        result = run_topic_pipeline(batch_id=batch_id)
        
        print(f'✅ Pipeline result: {result.get("status", "unknown")}')
        print(f'   Articles processed: {result.get("topics", 0)}')
        
        # Check results
        with conn.get_connection() as db_conn:
            result = db_conn.execute(text("""
                SELECT COUNT(*) as classified_count
                FROM topic_results tr
                JOIN raw_articles r ON tr.article_id = r.article_id
                WHERE r.batch_id = :batch_id
            """), {"batch_id": batch_id})
            
            classified_count = result.fetchone()[0]
            print(f'   Topic results created: {classified_count}')
        
        return True
        
    except Exception as e:
        print(f'❌ Real data test failed: {e}')
        return False

if __name__ == "__main__":
    success = test_with_real_data()
    if success:
        print('\n✅ Real data test completed!')
    else:
        print('\n❌ Real data test failed!')