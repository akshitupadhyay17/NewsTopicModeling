import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from database.sql_connection import create_connection_from_config
from sqlalchemy import text

def run_database_queries():
    print('🗄️ Running Database Queries...')
    
    try:
        conn = create_connection_from_config()
        
        queries = [
            ("Raw Articles Count", "SELECT COUNT(*) as raw_articles FROM raw_articles"),
            ("Preprocessed Count", "SELECT COUNT(*) as preprocessed FROM preprocessed_articles"), 
            ("Topic Results Count", "SELECT COUNT(*) as topic_results FROM topic_results"),
            ("Topics Count", "SELECT COUNT(*) as topics FROM topics"),
            ("Recent Batches", """
                SELECT batch_id, raw_article_count, batch_start 
                FROM batch_metrics 
                ORDER BY batch_start DESC 
                LIMIT 5
            """),
            ("Topic Distribution", """
                SELECT t.topic_label, COUNT(*) as article_count, AVG(tr.confidence) as avg_confidence
                FROM topic_results tr
                JOIN topics t ON tr.topic_id = t.topic_id
                GROUP BY t.topic_label
                ORDER BY article_count DESC
                LIMIT 10
            """)
        ]
        
        with conn.get_connection() as db_conn:
            for query_name, query in queries:
                print(f"\n--- {query_name} ---")
                try:
                    result = db_conn.execute(text(query))
                    rows = result.fetchall()
                    if rows:
                        for row in rows:
                            print(f"   {row}")
                    else:
                        print("   No results found")
                except Exception as e:
                    print(f"   Query failed: {e}")
    
    except Exception as e:
        print(f'❌ Database connection failed: {e}')

if __name__ == "__main__":
    run_database_queries()
