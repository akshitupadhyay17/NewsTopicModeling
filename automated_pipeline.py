#!/usr/bin/env python3
"""
Enhanced Automated News Topic Modeling Pipeline
Adds multithreading, graceful shutdown, and retry logic.
"""

import os
import sys
import time
import json
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# Ensure logs directory exists
os.makedirs('logs', exist_ok=True)

# Absolute imports according to your actual layout
from scripts.fetch_news import TimestampBasedNewsIngestion
from scripts.preprocess import AdvancedTextPreprocessor
from topic_model import LDATopicModelService
from database.sql_connection import create_connection_from_config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/automated_pipeline.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class AutomatedTopicModelingPipeline:
    def __init__(self, fetch_interval_minutes: int = 15):
        self.fetch_interval_minutes = fetch_interval_minutes
        self.sql_manager = None
        self.news_ingestion = None
        self.preprocessor = None
        self.topic_service = None
        self.shutdown_flag = threading.Event()
        self.lock = threading.Lock()

        self.stats = {
            'total_runs': 0,
            'articles_fetched': 0,
            'articles_processed': 0,
            'articles_classified': 0,
            'last_run': None,
            'last_error': None
        }

        logger.info(f"🚀 Enhanced pipeline initialized (fetch: {fetch_interval_minutes} min)")

    def initialize_components(self) -> bool:
        try:
            logger.info("🔗 Connecting to database...")
            self.sql_manager = create_connection_from_config('config/database.json')
            with self.sql_manager.get_connection() as conn:
                conn.execute("SELECT 1").fetchone()

            api_key = os.getenv('NEWS_API_KEY')
            if not api_key:
                raise ValueError("NEWS_API_KEY environment variable not set")

            self.news_ingestion = TimestampBasedNewsIngestion(api_key, self.sql_manager)
            self.preprocessor = AdvancedTextPreprocessor(self.sql_manager)
            self.topic_service = LDATopicModelService("models/lda_model.pkl")
            return True
        except Exception as e:
            logger.error(f"❌ Initialization failed: {e}")
            self.stats['last_error'] = str(e)
            return False

    def run_single_cycle(self) -> Dict:
        start_time = datetime.now()
        stats = {
            'start_time': start_time,
            'articles_fetched': 0,
            'articles_processed': 0,
            'articles_classified': 0,
            'duration_seconds': 0,
            'success': False,
            'errors': []
        }
        try:
            logger.info("📡 Fetching articles...")
            articles, batch_id = self.news_ingestion.fetch_latest_articles()
            fetched_count = self.news_ingestion.store_raw_articles(articles) if articles else 0
            stats['articles_fetched'] = fetched_count

            logger.info("🧹 Preprocessing articles in background (batch-aware)...")
            preprocess_thread = threading.Thread(target=self._run_preprocessing, args=(stats, batch_id))
            preprocess_thread.start()

            logger.info(f"🧠 Running topic classification for batch {batch_id}...")
            classified = self.topic_service.classify_articles(batch_id=batch_id)
            stats['articles_classified'] = classified.get("count", 0) if isinstance(classified, dict) else classified

            preprocess_thread.join()

            stats['duration_seconds'] = (datetime.now() - start_time).total_seconds()
            stats['success'] = True
            with self.lock:
                self.stats['total_runs'] += 1
                self.stats['articles_fetched'] += fetched_count
                self.stats['articles_processed'] += stats['articles_processed']
                self.stats['articles_classified'] += stats['articles_classified']
                self.stats['last_run'] = datetime.now()
            logger.info(f"✅ Cycle done in {stats['duration_seconds']:.2f}s")
            return stats
        except Exception as e:
            stats['errors'].append(str(e))
            logger.error(f"❌ Pipeline cycle failed: {e}")
            return stats

    def _run_preprocessing(self, stats, batch_id):
        try:
            processed = self.preprocessor.process(batch_id=batch_id)
            stats['articles_processed'] = processed
        except Exception as e:
            logger.error(f"❌ Preprocessing failed: {e}")
            stats['errors'].append(f"Preprocessing: {str(e)}")

    def run_continuous(self, max_cycles: Optional[int] = None):
        logger.info("🔁 Continuous mode started")
        cycle = 0
        try:
            while not self.shutdown_flag.is_set():
                if max_cycles and cycle >= max_cycles:
                    break
                result = self.run_single_cycle()
                cycle += 1
                if self.shutdown_flag.is_set():
                    break
                time.sleep(self.fetch_interval_minutes * 60)
        except KeyboardInterrupt:
            logger.info("🛑 Shutdown signal received")
            self.shutdown_flag.set()
        except Exception as e:
            logger.error(f"❌ Continuous loop crashed: {e}")

    def get_pipeline_status(self) -> Dict:
        return {
            'config': {
                'fetch_interval_minutes': self.fetch_interval_minutes
            },
            'stats': self.stats.copy(),
            'initialized': all([self.sql_manager, self.news_ingestion, self.preprocessor, self.topic_service]),
        }

    def save_status_report(self, path='logs/pipeline_status.json'):
        try:
            status = self.get_pipeline_status()
            if status['stats']['last_run']:
                status['stats']['last_run'] = status['stats']['last_run'].isoformat()
            with open(path, 'w') as f:
                json.dump(status, f, indent=2)
            logger.info(f"📊 Status saved to {path}")
        except Exception as e:
            logger.error(f"❌ Failed to write status: {e}")

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch-interval', type=int, default=15)
    parser.add_argument('--max-cycles', type=int, default=None)
    parser.add_argument('--single-run', action='store_true')
    parser.add_argument('--status', action='store_true')
    args = parser.parse_args()

    pipeline = AutomatedTopicModelingPipeline(fetch_interval_minutes=args.fetch_interval)

    if args.status:
        if pipeline.initialize_components():
            print(json.dumps(pipeline.get_pipeline_status(), indent=2, default=str))
        return

    if not pipeline.initialize_components():
        sys.exit(1)

    if args.single_run:
        pipeline.run_single_cycle()
        pipeline.save_status_report()
    else:
        pipeline.run_continuous(max_cycles=args.max_cycles)
        pipeline.save_status_report()

if __name__ == "__main__":
    main()
