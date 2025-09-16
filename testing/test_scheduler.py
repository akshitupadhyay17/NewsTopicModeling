import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

print('🕐 Testing Scheduler Components...')

# Test scheduler imports
try:
    from schedular.schedul_task import fetch_news, run_modeling, bootstrap_if_needed
    print('✅ Scheduler imports: SUCCESS')
except Exception as e:
    print(f'❌ Scheduler imports: FAILED - {e}')

# Test news fetching capability
try:
    from pipeline.fetch_news import TimestampBasedNewsIngestion
    print('✅ News fetching service: SUCCESS')
except Exception as e:
    print(f'❌ News fetching service: FAILED - {e}')

# Test maintenance
try:
    from pipeline.maintenance import run_full_maintenance
    print('✅ Maintenance service: SUCCESS')
except Exception as e:
    print(f'❌ Maintenance service: FAILED - {e}')

# Test Streamlit dashboard (without importing main)
try:
    import streamlit as st
    print('✅ Streamlit: Available')
    
    # Check if app.py exists instead of importing main
    app_path = os.path.join(PROJECT_ROOT, 'app.py')
    if os.path.exists(app_path):
        print('✅ Dashboard app file: EXISTS')
    else:
        print('❌ Dashboard app file: NOT FOUND')
except Exception as e:
    print(f'❌ Streamlit test: FAILED - {e}')

print('\n✅ Scheduler Test Complete!')

