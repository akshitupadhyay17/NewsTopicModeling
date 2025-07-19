import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from config/.env using absolute path
env_path = Path(__file__).resolve().parent.parent / "config" / ".env"
load_dotenv(dotenv_path=env_path)

try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pymysql = None

import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional
from contextlib import contextmanager
import time
import urllib.parse
from datetime import datetime
from typing import Dict
import time


# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SQLConnectionManager:
    def __init__(self,
                 server: str,
                 database: str,
                 username: str,
                 password: str,
                 driver: str = "mysql+pymysql",
                 trusted_connection: bool = False,
                 pool_size: int = 10,
                 max_overflow: int = 20,
                 pool_timeout: int = 30,
                 port: int = 3306):
        self.server = server
        self.database = database
        self.username = username
        self.password = password
        self.driver = driver
        self.port = port
        self.trusted_connection = trusted_connection

        self.connection_string = self._build_connection_string()

        self.engine = create_engine(
            self.connection_string,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_pre_ping=True,
            echo=False
        )

        self.SessionLocal = sessionmaker(bind=self.engine)
        self._test_connection()

        logger.info(f"✅ MySQL connection manager initialized for {server}/{database}")

    def _build_connection_string(self) -> str:
        if not self.username or not self.password:
            raise ValueError("❌ Missing MySQL username or password in configuration.")

        # URL encode the password and username
        username = urllib.parse.quote_plus(self.username)
        password = urllib.parse.quote_plus(self.password)

        return f"{self.driver}://{username}:{password}@{self.server}:{self.port}/{self.database}"

    def _test_connection(self):
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1 as test"))
                if result.fetchone()[0] != 1:
                    raise Exception("Connection test failed")
                logger.info("🔗 Database connection test successful")
        except Exception as e:
            logger.error(f"❌ Database connection failed: {e}")
            raise

    @contextmanager
    def get_connection(self):
        conn = None
        try:
            conn = self.engine.connect()
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"❌ Database operation failed: {e}")
            raise
        finally:
            if conn:
                conn.close()

    @contextmanager
    def get_session(self):
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"❌ Database session failed: {e}")
            raise
        finally:
            session.close()

    def execute_query(self, query: str, params: Dict = None) -> pd.DataFrame:
        try:
            with self.get_connection() as conn:
                return pd.read_sql(query, conn, params=params)
        except Exception as e:
            logger.error(f"❌ Query execution failed: {e}")
            raise

    def get_connection_info(self) -> Dict:
        return {
            'server': self.server,
            'database': self.database,
            'driver': self.driver,
            'trusted_connection': self.trusted_connection,
            'pool_size': self.engine.pool.size(),
            'checked_out_connections': self.engine.pool.checkedout(),
            'overflow_connections': self.engine.pool.overflow(),
            'checked_in_connections': self.engine.pool.checkedin()
        }

    
    def health_check(self) -> Dict:
        health_status = {
            'timestamp': datetime.now().isoformat(),
            'connection_status': 'UNKNOWN',
            'response_time_ms': None,
            'error': None,
            'server_time': None,
            'sql_version': None
        }
    
        try:
            start_time = time.time()
            with self.get_connection() as conn:
                # Step 1: Get current time
                time_result = conn.execute(text("SELECT NOW() AS `current_time`"))
                row_time = time_result.fetchone()
    
                # Step 2: Get MySQL version
                version_result = conn.execute(text("SELECT VERSION() AS `version`"))
                row_version = version_result.fetchone()
    
                # Safely parse and update
                health_status.update({
                    'connection_status': 'HEALTHY',
                    'response_time_ms': round((time.time() - start_time) * 1000, 2),
                    'server_time': row_time[0].isoformat() if row_time and row_time[0] else None,
                    'sql_version': str(row_version[0])[:100] if row_version and row_version[0] else None
                })
    
        except Exception as e:
            health_status.update({
                'connection_status': 'FAILED',
                'error': str(e)
            })
    
        return health_status

def create_connection_from_config(config_path: str = "config/database.json") -> SQLConnectionManager:
    try:
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                config = json.load(f)
        else:
            config = {
                'server': os.getenv('MYSQL_HOST', 'localhost'),
                'database': os.getenv('MYSQL_DATABASE', 'TopicModelingDB'),
                'username': os.getenv('MYSQL_USER'),
                'password': os.getenv('MYSQL_PASSWORD'),
                'port': int(os.getenv('MYSQL_PORT', 3306)),
                'trusted_connection': False
            }

        masked_config = config.copy()
        masked_config['password'] = '******' if masked_config.get('password') else None
        logger.info(f"Loaded DB config: {masked_config}")

        return SQLConnectionManager(**config)

    except Exception as e:
        logger.error(f"❌ Failed to create connection from config: {e}")
        raise


def main():
    try:
        conn_manager = create_connection_from_config()
        health = conn_manager.health_check()
        logger.info(f"🏥 Health check: {health}")

        df = conn_manager.execute_query("SELECT COUNT(*) as table_count FROM INFORMATION_SCHEMA.TABLES")
        logger.info(f"📊 Database has {df.iloc[0]['table_count']} tables")

        info = conn_manager.get_connection_info()
        logger.info(f"🔗 Connection info: {info}")

    except Exception as e:
        logger.error(f"❌ Connection test failed: {e}")


if __name__ == "__main__":
    main()
