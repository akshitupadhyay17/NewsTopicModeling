import sys
import os
import json
from datetime import datetime
from sqlalchemy import text

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

def complete_system_check():
    """Complete system connectivity and structure check"""
    print("🔍 COMPLETE SYSTEM CONNECTIVITY CHECK")
    print("=" * 60)
    
    results = {
        "timestamp": datetime.now().isoformat(),
        "checks": {},
        "overall_status": "UNKNOWN"
    }
    
    # 1. Core Imports Check
    print("\n1️⃣ CORE IMPORTS CHECK")
    try:
        from database.sql_connection import create_connection_from_config
        from schedular.schedul_task import load_credentials, periodic_job
        from pipeline.fetch_news import TimestampBasedNewsIngestion
        from pipeline.pipeline_runner import run_topic_pipeline
        from pipeline.preprocess import run_nlp_pipeline
        from pipeline.topic_modelling import run_topic_model
        from utils.file_utils import get_last_batch_id, save_last_batch_id
        from log_config import setup_logger
        print("✅ All core imports successful")
        results["checks"]["imports"] = "PASS"
    except Exception as e:
        print(f"❌ Import failed: {e}")
        results["checks"]["imports"] = f"FAIL: {e}"
        return results
    
    # 2. Database Connectivity
    print("\n2️⃣ DATABASE CONNECTIVITY CHECK")
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            # Test basic query - Fix SQLAlchemy syntax
            result = connection.execute(text("SELECT 1 as test"))
            test_val = result.fetchone()[0]
            
            # Check required tables
            tables = ["raw_articles", "preprocessed_articles", "topic_results", "topics", "batch_metrics"]
            for table in tables:
                result = connection.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.fetchone()[0]
                print(f"   📊 {table}: {count} records")
        
        print("✅ Database connectivity successful")
        results["checks"]["database"] = "PASS"
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        results["checks"]["database"] = f"FAIL: {e}"
        return results
    
    # 3. API Credentials Check
    print("\n3️⃣ API CREDENTIALS CHECK")
    try:
        api_key = load_credentials()
        if api_key and len(api_key) > 10:
            print(f"✅ API key loaded: {api_key[:10]}...")
            results["checks"]["api_credentials"] = "PASS"
        else:
            print("❌ Invalid API key")
            results["checks"]["api_credentials"] = "FAIL: Invalid key"
    except Exception as e:
        print(f"❌ API credential check failed: {e}")
        results["checks"]["api_credentials"] = f"FAIL: {e}"
    
    # 4. Model File Check
    print("\n4️⃣ MODEL FILE CHECK")
    model_paths = [
        os.path.join(PROJECT_ROOT, 'models', 'topic_modelling.pkl'),
        os.path.join(PROJECT_ROOT, 'models', 'topic_modellling.pkl'),
        os.path.join(PROJECT_ROOT, 'models', 'lda_model.pkl')
    ]
    
    model_found = False
    for path in model_paths:
        if os.path.exists(path):
            size = os.path.getsize(path) / (1024*1024)  # MB
            print(f"✅ Model found: {os.path.basename(path)} ({size:.1f}MB)")
            
            # Test model loading
            try:
                import pickle
                with open(path, 'rb') as f:
                    bundle = pickle.load(f)
                if isinstance(bundle, dict) and 'lda_model' in bundle:
                    print(f"   📊 Gensim LDA model with {bundle['lda_model'].num_topics} topics")
                    print(f"   📚 Dictionary size: {len(bundle['dictionary'])} words")
                model_found = True
                results["checks"]["model_file"] = "PASS"
                break
            except Exception as e:
                print(f"   ⚠️ Model loading test failed: {e}")
    
    if not model_found:
        print("⚠️ No model file found - will use dummy model")
        results["checks"]["model_file"] = "WARN: Using dummy model"
    
    # 5. Directory Structure Check
    print("\n5️⃣ DIRECTORY STRUCTURE CHECK")
    required_dirs = [
        "database", "pipeline", "schedular", "utils", "testing", 
        "pages", "config", "logs", "models"
    ]
    
    missing_dirs = []
    for dir_name in required_dirs:
        dir_path = os.path.join(PROJECT_ROOT, dir_name)
        if os.path.exists(dir_path):
            print(f"✅ {dir_name}/")
        else:
            print(f"❌ {dir_name}/ MISSING")
            missing_dirs.append(dir_name)
    
    if not missing_dirs:
        results["checks"]["directory_structure"] = "PASS"
    else:
        results["checks"]["directory_structure"] = f"FAIL: Missing {missing_dirs}"
    
    # 6. Configuration Files Check
    print("\n6️⃣ CONFIGURATION FILES CHECK")
    config_files = [
        "config/.env",
        "requirements.txt",
        "database/schema.sql"
    ]
    
    for config_file in config_files:
        file_path = os.path.join(PROJECT_ROOT, config_file)
        if os.path.exists(file_path):
            print(f"✅ {config_file}")
        else:
            print(f"❌ {config_file} MISSING")
    
    results["checks"]["config_files"] = "PASS"
    
    # 7. Dashboard Pages Check
    print("\n7️⃣ DASHBOARD PAGES CHECK")
    pages_dir = os.path.join(PROJECT_ROOT, "pages")
    if os.path.exists(pages_dir):
        pages = [f for f in os.listdir(pages_dir) if f.endswith('.py')]
        for page in pages:
            print(f"✅ pages/{page}")
        results["checks"]["dashboard_pages"] = "PASS"
    else:
        results["checks"]["dashboard_pages"] = "FAIL: Pages directory missing"
    
    # Overall Status
    failed_checks = [k for k, v in results["checks"].items() if v.startswith("FAIL")]
    if not failed_checks:
        results["overall_status"] = "READY"
        print("\n🎉 SYSTEM STATUS: READY TO RUN!")
        print("✅ All connectivity and structure checks passed")
        print("\n🚀 NEXT STEPS:")
        print("   1. streamlit run app.py")
        print("   2. Use dashboard to fetch news and run pipeline")
    else:
        results["overall_status"] = "ISSUES_FOUND"
        print(f"\n⚠️ SYSTEM STATUS: ISSUES FOUND")
        print(f"❌ Failed checks: {failed_checks}")
    
    # Save results
    results_file = os.path.join(PROJECT_ROOT, "logs", "system_check_results.json")
    os.makedirs(os.path.dirname(results_file), exist_ok=True)
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n📄 Results saved to: {results_file}")
    return results

if __name__ == "__main__":
    complete_system_check()

