import os
from pathlib import Path
from contextlib import contextmanager
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
import logging
from datetime import datetime

# ------------------------ STREAMLIT MODE DETECTION ------------------------
try:
    import streamlit as st
    STREAMLIT_MODE = not os.getenv("DISABLE_STREAMLIT", "false").lower() in ("1", "true")
except ImportError:
    st = None
    STREAMLIT_MODE = False

# ------------------------ LOGGING SETUP ------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# ------------------------ SQL CONNECTION MANAGER ------------------------
class SQLConnectionManager:
    def __init__(self, server, database, username, password, driver="mysql+pymysql", port=3306,
                 pool_size=10, max_overflow=20, pool_timeout=30):
        self.server = server.strip("@").strip()
        self.database = database.strip()
        self.username = username.strip()
        self.password = password
        self.driver = driver
        self.port = self._safe_int(port)

        self.connection_string = self._build_connection_string()
        logger.info(f"Using DB connection string: {self.connection_string[:50]}...")

        self.engine = create_engine(
            self.connection_string,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_pre_ping=True,
            echo=False,
        )
        self.SessionLocal = sessionmaker(bind=self.engine)

        self._test_connection()

    def _safe_int(self, val, default=3306):
        try:
            return int(val)
        except (TypeError, ValueError):
            return default

    def _build_connection_string(self):
        import urllib.parse
        user = urllib.parse.quote_plus(self.username)
        pwd = urllib.parse.quote_plus(self.password)
        return f"{self.driver}://{user}:{pwd}@{self.server}:{self.port}/{self.database}"

    def _test_connection(self):
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("✅ Database connection test succeeded")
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
            if conn: conn.rollback()
            logger.error(f"❌ Connection error: {e}")
            raise
        finally:
            if conn: conn.close()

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
        query = "SELECT * FROM pipeline_metrics"
        if batch_time:
            query += " WHERE batch_time = %s"
            return self.execute_query(query, [batch_time])
        return self.execute_query(query)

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
                health["server_time"] = str(conn.execute(text("SELECT NOW()")).fetchone()[0])
                health["sql_version"] = str(conn.execute(text("SELECT VERSION()")).fetchone()[0])
                health["status"] = "HEALTHY"
        except Exception as e:
            health["status"] = "FAILED"
            health["error"] = str(e)
        return health

# ------------------------ CONFIG LOADER ------------------------
def create_connection_from_config(env_path=None, config_path="config/database.json") -> SQLConnectionManager:
    logger.info("🛠️ Trying to load DB config...")

    # 1. Streamlit secrets
    if STREAMLIT_MODE and st and hasattr(st, "secrets") and "database" in st.secrets:
        creds = st.secrets["database"]
        logger.info("📦 Loaded DB config from Streamlit secrets")

        print("DEBUG - STREAMLIT_MODE:", STREAMLIT_MODE)
        print("DEBUG - st.secrets keys:", list(st.secrets.keys()))
        print("DEBUG - DB keys:", list(creds.keys()))

        return SQLConnectionManager(
            server=creds.get("host", "localhost"),
            database=creds.get("database", "topicmodelingdb"),
            username=creds.get("user"),
            password=creds.get("password"),
            port=creds.get("port", 3306),
        )

    # 2. JSON config file
    if os.path.exists(config_path):
        import json
        logger.info(f"📁 Loading DB config from JSON file: {config_path}")
        with open(config_path, "r") as f:
            config = json.load(f)
        return SQLConnectionManager(**config)

    # 3. Environment or .env file
    dotenv_path = env_path or Path(__file__).resolve().parent.parent / "config" / ".env"
    try:
        from dotenv import load_dotenv
        if dotenv_path.exists():
            load_dotenv(dotenv_path=dotenv_path)
            logger.info(f"📄 Loaded .env variables from {dotenv_path}")
    except ImportError:
        logger.warning("⚠️ python-dotenv not installed; skipping .env load")

    server = os.getenv("MYSQL_HOST", "localhost")
    database = os.getenv("MYSQL_DATABASE", "topicmodelingdb")
    username = os.getenv("MYSQL_USER")
    password = os.getenv("MYSQL_PASSWORD")
    port = os.getenv("MYSQL_PORT", "3306")

    logger.info("🌐 Loaded DB config from environment variables")

    if not username or not password:
        raise ValueError("❌ DB credentials not found in env vars or secrets.")

    return SQLConnectionManager(
        server=server,
        database=database,
        username=username,
        password=password,
        port=int(port),
    )

# ------------------------ RUN FOR DEBUG ------------------------
if __name__ == "__main__":
    print("🟢 sql_connection.py is running\n")
    try:
        sql_mgr = create_connection_from_config()
        health = sql_mgr.health_check()
        print("Connection Health:", health)
        print("✅ SQLConnectionManager is working.")
    except Exception as e:
        print(f"❌ Could not connect to database: {e}")
