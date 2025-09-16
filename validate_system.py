#!/usr/bin/env python3
"""
System Validation Script
Quick check to ensure all components are working properly
"""
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

def validate_imports():
    """Validate all critical imports"""
    print("🔍 Validating imports...")
    
    try:
        # Core imports
        from schedular.schedul_task import start_scheduler, stop_scheduler, is_scheduler_running
        from utils.file_utils import get_database_metrics, get_scheduler_status
        from database.sql_connection import create_connection_from_config
        from pipeline.pipeline_runner import run_topic_pipeline
        print("✅ Core imports successful")
        
        # Dashboard imports
        import streamlit as st
        import pandas as pd
        import plotly.express as px
        import plotly.graph_objects as go
        print("✅ Dashboard imports successful")
        
        return True
    except Exception as e:
        print(f"❌ Import error: {e}")
        return False

def validate_database():
    """Validate database connection and tables"""
    print("🗄️ Validating database...")
    
    try:
        from database.sql_connection import create_connection_from_config
        from sqlalchemy import text
        
        conn = create_connection_from_config()
        with conn.get_connection() as db_conn:
            # Test connection
            db_conn.execute(text("SELECT 1"))
            print("✅ Database connection successful")
            
            # Check required tables
            required_tables = ['raw_articles', 'preprocessed_articles', 'topic_results', 'topics', 'batch_metrics']
            for table in required_tables:
                result = db_conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.scalar()
                print(f"✅ Table {table}: {count} rows")
            
            return True
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def validate_scheduler():
    """Validate scheduler functions"""
    print("📡 Validating scheduler...")
    
    try:
        from schedular.schedul_task import load_credentials, is_scheduler_running, get_scheduler_info
        from utils.file_utils import get_scheduler_status
        
        # Check API credentials
        api_key = load_credentials()
        if api_key:
            print(f"✅ API key loaded: {api_key[:8]}***")
        else:
            print("⚠️ No API key found")
        
        # Check scheduler status functions
        status = get_scheduler_status()
        info = get_scheduler_info()
        is_running = is_scheduler_running()
        
        print(f"✅ Scheduler status: {'Running' if is_running else 'Stopped'}")
        print(f"✅ Scheduler functions working")
        
        return True
    except Exception as e:
        print(f"❌ Scheduler error: {e}")
        return False

def validate_pages():
    """Validate dashboard pages can load"""
    print("📊 Validating dashboard pages...")
    
    try:
        # Check if page files exist
        pages_dir = os.path.join(os.path.dirname(__file__), 'pages')
        required_pages = [
            'Topic_Analysis_Trends.py',
            'Model_Pipeline_Metrics.py',
            'Model_Analysis.py',
            'Performance_Metrics.py'
        ]
        
        for page in required_pages:
            page_path = os.path.join(pages_dir, page)
            if os.path.exists(page_path):
                print(f"✅ Page {page} exists")
            else:
                print(f"❌ Page {page} missing")
                return False
        
        return True
    except Exception as e:
        print(f"❌ Pages validation error: {e}")
        return False

def validate_file_structure():
    """Validate required files and directories"""
    print("📁 Validating file structure...")
    
    required_files = [
        'app.py',
        'schedular/schedul_task.py',
        'utils/file_utils.py',
        'database/sql_connection.py',
        'pipeline/pipeline_runner.py',
        'test_complete_flow.py'
    ]
    
    required_dirs = [
        'pages',
        'schedular',
        'utils',
        'database',
        'pipeline',
        'config',
        'logs',
        'models'
    ]
    
    all_good = True
    
    for file_path in required_files:
        if os.path.exists(file_path):
            print(f"✅ File {file_path}")
        else:
            print(f"❌ Missing {file_path}")
            all_good = False
    
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"✅ Directory {dir_path}/")
        else:
            print(f"❌ Missing {dir_path}/")
            all_good = False
    
    return all_good

def main():
    """Main validation function"""
    print("🔍 SYSTEM VALIDATION")
    print("=" * 50)
    
    validations = [
        ("File Structure", validate_file_structure),
        ("Imports", validate_imports),
        ("Database", validate_database),
        ("Scheduler", validate_scheduler),
        ("Dashboard Pages", validate_pages)
    ]
    
    results = {}
    for name, func in validations:
        print(f"\n{name.upper()}:")
        print("-" * 30)
        results[name] = func()
    
    print("\n" + "=" * 50)
    print("VALIDATION SUMMARY:")
    
    all_passed = True
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{name}: {status}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n🎉 ALL VALIDATIONS PASSED!")
        print("✅ System is ready to run")
        print("\n🚀 Next steps:")
        print("1. Run: streamlit run app.py")
        print("2. Use the sidebar to start the scheduler")
        print("3. Navigate to dashboard pages")
    else:
        print("\n⚠️ SOME VALIDATIONS FAILED!")
        print("❌ Please fix the issues above before running")
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)