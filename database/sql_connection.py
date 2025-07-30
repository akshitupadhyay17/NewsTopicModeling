import os
import sys
import json
import logging
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool
from typing import Optional, Dict, Any
import streamlit as st
from sqlalchemy.engine import URL

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from log_config import setup_logger

logger = setup_logger("sql_connection")

class SQLConnectionManager:
    def __init__(self, config_path: str = None):
        if config_path is None:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            config_path = os.path.join(project_root, "config", "database.json")
        
        self.config_path = config_path
        self.engine = None
        self._load_config()
        self._create_engine()

    def _load_config(self):
        """Load database configuration with error handling"""
        try:
            with open(self.config_path, 'r') as f:
                self.config = json.load(f)
            logger.debug("✅ Database config loaded successfully")
        except FileNotFoundError:
            logger.error(f"❌ Database config file not found: {self.config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON in database config: {e}")
            raise

    def _create_engine(self):
        """Create SQLAlchemy engine with connection pooling"""
        try:
            connection_string = (
                f"{self.config['driver']}://"
                f"{self.config['username']}:{self.config['password']}@"
                f"{self.config['server']}:{self.config['port']}/"
                f"{self.config['database']}"
            )
            
            self.engine = create_engine(
                connection_string,
                poolclass=QueuePool,
                pool_size=10,
                max_overflow=20,
                pool_timeout=30,
                pool_pre_ping=True,
                echo=False
            )
            
            # Test connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            logger.info("✅ Database engine created and tested successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to create database engine: {e}")
            raise

    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        connection = None
        try:
            connection = self.engine.connect()
            yield connection
        except Exception as e:
            if connection:
                connection.rollback()
            logger.error(f"❌ Database connection error: {e}")
            raise
        finally:
            if connection:
                connection.close()

    def test_connection(self) -> bool:
        """Test database connectivity"""
        try:
            with self.get_connection() as conn:
                result = conn.execute(text("SELECT 1 as test"))
                return result.fetchone()[0] == 1
        except Exception as e:
            logger.error(f"❌ Connection test failed: {e}")
            return False

    def get_table_info(self, table_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific table"""
        try:
            with self.get_connection() as conn:
                # Check if table exists
                result = conn.execute(text("""
                    SELECT COUNT(*) as count 
                    FROM information_schema.tables 
                    WHERE table_schema = :db_name AND table_name = :table_name
                """), {"db_name": self.config['database'], "table_name": table_name})
                
                if result.fetchone()[0] == 0:
                    return None
                
                # Get row count
                count_result = conn.execute(text(f"SELECT COUNT(*) as count FROM {table_name}"))
                row_count = count_result.fetchone()[0]
                
                return {
                    "table_name": table_name,
                    "row_count": row_count,
                    "exists": True
                }
                
        except Exception as e:
            logger.error(f"❌ Error getting table info for {table_name}: {e}")
            return None

def create_connection_from_config():
    """Create database connection using Streamlit secrets or config fallback"""
    try:
        # Try Streamlit secrets first
        db_config = st.secrets["database"]
        logger.info("📦 Loaded DB config from Streamlit secrets")
        
        url = URL.create(
            drivername="mysql+pymysql",
            username=db_config["user"],
            password=db_config["password"],
            host=db_config["host"],
            port=db_config.get("port", 3306),
            database=db_config["database"]
        )
        
    except Exception as e:
        # Fallback to config file
        logger.info("📁 Falling back to config/database.json")
        config_path = os.path.join(os.path.dirname(__file__), "..", "config", "database.json")
        
        with open(config_path, 'r') as f:
            db_config = json.load(f)
        
        url = URL.create(
            drivername=db_config["driver"],
            username=db_config["username"],
            password=db_config["password"],
            host=db_config["server"],
            port=db_config["port"],
            database=db_config["database"]
        )
    
    engine = create_engine(url, pool_pre_ping=True)
    
    # Create a simple connection manager without config file dependency
    class SimpleConnectionManager:
        def __init__(self, engine):
            self.engine = engine
        
        def get_connection(self):
            return self.engine.connect()
        
        def test_connection(self):
            try:
                with self.engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                return True
            except Exception as e:
                logger.error(f"Connection test failed: {e}")
                return False
        
        def get_table_info(self, table_name):
            try:
                with self.engine.connect() as conn:
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count = result.scalar()
                    return {"row_count": count}
            except Exception:
                return None
    
    return SimpleConnectionManager(engine)


# ------------------------ DEBUG STANDALONE RUN ------------------------
if __name__ == "__main__":
    logger.info("🟢 sql_connection.py is running standalone for test")
    try:
        sql_mgr = create_connection_from_config()
        health = sql_mgr.health_check()
        logger.info(f"✅ DB Health Check: {health}")
        print("✅ SQLConnectionManager is working.")
        sql_mgr.dispose()
    except Exception as e:
        logger.exception("❌ Could not connect to database during standalone run")
        print(f"❌ Error occurred:\n{e}")
