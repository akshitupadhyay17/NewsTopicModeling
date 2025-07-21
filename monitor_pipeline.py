import os
import json
import logging
import shutil
from datetime import datetime, timedelta
import smtplib
from email.message import EmailMessage
import pandas as pd
from database.sql_connection import create_connection_from_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PipelineMonitor:
    def __init__(self, config):
        self.email_config = config.get("email")
        self.model_path = config.get("model_path", "models/lda_model.pkl")
        self.log_path = config.get("log_path", "logs/automated_pipeline.log")  # <-- UPDATE HERE
        self.status_path = config.get("status_path", "logs/pipeline_status.json")
        self.sql_manager = create_connection_from_config()

    def run_all_checks(self):
        self.check_data_freshness()
        self.check_model_output_quality()
        self.check_storage_usage()
        self.check_pipeline_status_file()
        self.check_log_file_growth()
        self.check_component_health()

    def check_data_freshness(self):
        logger.info("📅 Checking data ingestion freshness...")
        try:
            sql = "SELECT MAX(ingestion_timestamp) as last_ingested FROM raw_articles"
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(sql, conn)
            if not df.empty and df.iloc[0]['last_ingested']:
                last_ingest = pd.to_datetime(df.iloc[0]['last_ingested'])
                age_minutes = (datetime.utcnow() - last_ingest.to_pydatetime()).total_seconds() / 60
                logger.info(f"🕒 Last data ingest: {last_ingest} ({age_minutes:.1f} minutes ago)")
                if age_minutes > 60:
                    logger.warning("⚠️ No new data ingested in the last hour")
            else:
                logger.warning("⚠️ No ingestion data found")
        except Exception as e:
            logger.error(f"❌ Failed to check data freshness: {e}")

    def check_model_output_quality(self):
        logger.info("📊 Checking model classification output...")
        try:
            sql = (
                "SELECT confidence FROM topic_results "
                "WHERE classification_timestamp > datetime('now','-3 hours')"
            )
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(sql, conn)
            if df.empty:
                logger.warning("⚠️ No topic classification found in last 3 hours")
                return
            avg_conf = df["confidence"].mean()
            logger.info(f"🔍 Avg confidence: {avg_conf:.3f}")
            if avg_conf < 0.5:
                logger.warning("⚠️ Confidence scores seem low")
        except Exception as e:
            logger.error(f"❌ Failed model output check: {e}")

    def check_storage_usage(self):
        logger.info("💾 Checking disk usage...")
        try:
            total, used, free = shutil.disk_usage(".")
            percent_free = 100 * free / total
            logger.info(f"💽 Free space: {percent_free:.1f}%")
            if percent_free < 15:
                logger.warning("⚠️ Low disk space")
        except Exception as e:
            logger.error(f"❌ Failed disk space check: {e}")

    def check_pipeline_status_file(self):
        logger.info("📋 Checking pipeline_status.json...")
        try:
            if not os.path.exists(self.status_path):
                logger.warning("⚠️ pipeline_status.json missing")
                return
            with open(self.status_path) as f:
                status = json.load(f)
            # Change key here if your JSON root uses 'statistics'
            last_run = datetime.fromisoformat(status['stats']['last_run'])
            mins_since = (datetime.utcnow() - last_run).total_seconds() / 60
            logger.info(f"📈 Last pipeline run: {last_run} ({mins_since:.1f} minutes ago)")
            if mins_since > 40:
                logger.warning("⚠️ Pipeline has not run recently")
        except Exception as e:
            logger.error(f"❌ Failed status file check: {e}")

    def check_log_file_growth(self):
        logger.info("📜 Checking log growth...")
        try:
            if os.path.exists(self.log_path):
                last_modified = datetime.fromtimestamp(os.path.getmtime(self.log_path))
                age = (datetime.utcnow() - last_modified).total_seconds() / 60
                logger.info(f"📄 Log file last updated: {last_modified} ({age:.1f} minutes ago)")
                if age > 30:
                    logger.warning("⚠️ Log not updated recently")
            else:
                logger.warning("⚠️ Log file missing")
        except Exception as e:
            logger.error(f"❌ Failed log file check: {e}")

    def check_component_health(self):
        logger.info("🔧 Checking component health...")
        if not os.path.exists(self.model_path):
            logger.error("❌ LDA model file missing")
        if not os.getenv("NEWS_API_KEY"):
            logger.warning("⚠️ NEWS_API_KEY not found in environment")

    def send_alert_email(self, subject: str, body: str):
        if not self.email_config:
            logger.warning("✉️ Email config not provided")
            return
        try:
            msg = EmailMessage()
            msg.set_content(body)
            msg["Subject"] = subject
            msg["From"] = self.email_config["from"]
            msg["To"] = self.email_config["to"]

            with smtplib.SMTP(self.email_config["smtp_server"], self.email_config.get("port", 587)) as server:
                server.starttls()
                server.login(self.email_config["from"], self.email_config["password"])
                server.send_message(msg)
                logger.info("📧 Alert email sent")
        except Exception as e:
            logger.error(f"❌ Failed to send alert email: {e}")

if __name__ == "__main__":
    CONFIG = {
        "email": {
            "from": os.getenv("ALERT_EMAIL_FROM"),
            "to": os.getenv("ALERT_EMAIL_TO"),
            "password": os.getenv("ALERT_EMAIL_PASSWORD"),
            "smtp_server": os.getenv("SMTP_SERVER", "smtp.gmail.com"),
            "port": int(os.getenv("SMTP_PORT", 587))
        },
        "model_path": "models/lda_model.pkl",
        "log_path": "logs/automated_pipeline.log",  # <--- Match your real logfile name
        "status_path": "logs/pipeline_status.json"
    }
    monitor = PipelineMonitor(CONFIG)
    monitor.run_all_checks()
