import os
from pathlib import Path
from contextlib import contextmanager
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
import logging
from datetime import datetime
import time

# Try to import Streamlit safely (for dashboard usage)
try:
    import streamlit as st
    STREAMLIT_MODE = True
except ImportError:
    st = None
    STREAMLIT_MODE = False

# Logging setup
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

class SQLConnectionManager:
    def __init__(self,
                 server: str,
                 database: str,
                 username: str,
                 password: str,
                 driver: str = "mysql+pymysql",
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

    def _build_connection_string(self) -> str:
        import urllib.parse
        username = urllib.parse.quote_plus(self.username)
        password = urllib.parse.quote_plus(self.password)
        return f"{self.driver}://{username}:{password}@{self.server}:{self.port}/{self.database}"

    def _test_connection(self):
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
        except Exception as e:
            logger.error(f"❌ DB connection test failed: {e}")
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
            logger.error(f"❌ Database error: {e}")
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
            logger.error(f"❌ Session error: {e}")
            raise
        finally:
            session.close()

    def execute_query(self, query: str, params: dict = None) -> pd.DataFrame:
        with self.get_connection() as conn:
            return pd.read_sql(query, conn, params=params)

    def write_df(self, df: pd.DataFrame, table_name: str, if_exists="append"):
        df.to_sql(table_name, self.engine, if_exists=if_exists, index=False)

    def get_metrics(self, batch_time=None):
        """Fetch pipeline metrics (optionally filter by batch_time)."""
        query = "SELECT * FROM pipeline_metrics"
        if batch_time is not None:
            query += " WHERE batch_time=%s"
            params = [batch_time]
        else:
            params = None
        return self.execute_query(query, params)

    def health_check(self):
        health = {
            "timestamp": datetime.now().isoformat(),
            "status": "UNKNOWN",
            "error": None,
            "server_time": None,
            "sql_version": None,
        }
        try:
            with self.get_connection() as conn:
                res1 = conn.execute(text("SELECT NOW()"))
                health["server_time"] = str(res1.fetchone()[0])
                res2 = conn.execute(text("SELECT VERSION()"))
                health["sql_version"] = str(res2.fetchone()[0])
                health["status"] = "HEALTHY"
        except Exception as e:
            health["status"] = "FAILED"
            health["error"] = str(e)
        return health

# ------ Connection Factory Pattern ------

def create_connection_from_config(
    env_path: str = None,
    config_path: str = "config/database.json"
) -> SQLConnectionManager:
    """
    - If called from Streamlit (st.secrets present), uses secrets.
    - If CLI or batch, uses config JSON, then .env, then os.environ (fallback).
    """
    # 1. Streamlit's secrets
    if STREAMLIT_MODE and st.secrets.get("database", None):
        creds = st.secrets["database"]
        return SQLConnectionManager(
            server=creds["host"],
            database=creds["database"],
            username=creds["user"],
            password=creds["password"],
            port=int(creds.get("port", 3306))
        )

    # 2. JSON config (when running as CLI, service, or cron)
    if os.path.exists(config_path):
        import json
        with open(config_path, "r") as f:
            config = json.load(f)
        return SQLConnectionManager(**config)

    # 3. .env or environment
    dotenv_path = None
    if env_path is None:
        dotenv_path = Path(__file__).resolve().parent.parent / "config" / ".env"
    else:
        dotenv_path = env_path
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=dotenv_path)
    except ImportError:
        pass  # fine if not using dotenv

    # Still attempt to get creds from env vars
    return SQLConnectionManager(
        server=os.getenv("MYSQL_HOST", "localhost"),
        database=os.getenv("MYSQL_DATABASE", "topicdb"),
        username=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
    )

# ------- Optional: simple test main -------
if __name__ == "__main__":
    try:
        sql_mgr = create_connection_from_config()
        info = sql_mgr.health_check()
        print("Connection health:", info)
        print("✅ SQLConnectionManager is working.")
    except Exception as e:
        print("❌ Could not connect to database:", e)
