import sys
import os

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

def test_complete_flow():
    """Test the complete pipeline flow"""
    print("🚀 Testing Complete Pipeline Flow...")
    
    try:
        # 1. Test imports
        print("\n1️⃣ Testing Imports...")
        from database.sql_connection import create_connection_from_config
        from pipeline.fetch_news import TimestampBasedNewsIngestion
        from pipeline.pipeline_runner import run_topic_pipeline
        from pipeline.topic_modelling import run_topic_model, LDATopicModelService
        from utils.file_utils import get_last_batch_id
        print("✅ All imports successful")
        
        # 2. Test database connection
        print("\n2️⃣ Testing Database Connection...")
        conn = create_connection_from_config()
        with conn.get_connection():
            print("✅ Database connection successful")
        
        # 3. Test model loading
        print("\n3️⃣ Testing Model Loading...")
        try:
            service = LDATopicModelService()
            print(f"✅ Gensim LDA model loaded with {len(service.topics)} topics")
        except Exception as e:
            print(f"❌ Model loading failed: {e}")
            return False
        
        # 4. Check for existing data
        print("\n4️⃣ Checking for Data...")
        batch_id = get_last_batch_id()
        if not batch_id:
            print("⚠️ No batch found, creating test data...")
            # You might want to create some test data here
            return False
        
        print(f"✅ Found batch: {batch_id}")
        
        # 5. Test topic modeling
        print("\n5️⃣ Testing Topic Modeling...")
        try:
            result = run_topic_model(batch_id=batch_id)
            
            if result and result.get("status") == "success":
                print(f"✅ Topic modeling completed: {result.get('processed', 0)} articles")
                print(f"   Success: {result.get('status') == 'success'}")
                print(f"   Topics: {result.get('topics', 0)}")
            elif result and result.get("status") == "no_data":
                print("⚠️ No data available for topic modeling")
                return True  # This is OK for testing
            else:
                print(f"❌ Topic modeling failed: {result}")
                return False
        except Exception as e:
            print(f"❌ Topic modeling exception: {e}")
            return False
        
        # 6. Test complete pipeline (skip if no data)
        print("\n6️⃣ Testing Complete Pipeline...")
        try:
            pipeline_result = run_topic_pipeline(batch_id=batch_id)
            
            if pipeline_result and pipeline_result.get("status") in ["success", "no_data"]:
                print(f"✅ Pipeline completed: {pipeline_result.get('status')}")
                print(f"   Success: {pipeline_result.get('status') in ['success', 'no_data']}")
            else:
                print(f"❌ Pipeline failed: {pipeline_result}")
                return False
        except Exception as e:
            print(f"❌ Pipeline exception: {e}")
            return False
        
        print("\n🎉 COMPLETE FLOW TEST: SUCCESS!")
        print("✅ All tests passed! Your pipeline is working correctly.")
        return True
        
    except Exception as e:
        print(f"\n❌ COMPLETE FLOW TEST: FAILED!")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_complete_flow()
    if not success:
        print("\nCheck the logs above for errors")
        exit(1)



