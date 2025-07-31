# 🧪 Testing Suite for Topic Modeling Pipeline

## Quick Test Commands

From the project root directory (`topic_modelling_news_article`):

```bash
# Complete end-to-end test (recommended first)
python testing/test_complete_flow.py

# Individual component tests
python testing/test_pipeline.py
python testing/test_scheduler.py

# Database health checks
python testing/check_database.py
python testing/run_sql_queries.py
```

## Test Files Description

| File | Purpose |
|------|---------|
| `test_complete_flow.py` | **Main test** - Complete end-to-end pipeline test |
| `test_pipeline.py` | Core pipeline components (database, utils, modeling) |
| `test_scheduler.py` | Scheduler and background services |
| `check_database.py` | Database status and table counts |
| `run_sql_queries.py` | Detailed database queries and statistics |

## Expected Success Output

```
🚀 Testing Complete Pipeline Flow...

1️⃣ Testing Imports...
✅ All imports successful

2️⃣ Testing Database Connection...
✅ Database connection successful

3️⃣ Checking for Data...
✅ Found batch: batch_20241201_123456

4️⃣ Testing Topic Modeling...
✅ Topic modeling completed: 25 articles
   Success: True
   Topics: 8

5️⃣ Testing Complete Pipeline...
✅ Pipeline completed: success
   Success: True

🎉 Complete Flow Test: SUCCESS!
✅ All tests passed! Your pipeline is working correctly.
```

## Troubleshooting

- **Import errors**: Check if you're in the correct directory
- **Database errors**: Verify MySQL is running and config is correct
- **No batch found**: Run the scheduler first to create data
- **Model errors**: Ensure LDA model file exists in `models/` directory

## Next Steps After Tests Pass

1. Run the scheduler: `python schedular/schedul_task.py`
2. Launch dashboard: `streamlit run app.py`
3. Check logs in `logs/` directory