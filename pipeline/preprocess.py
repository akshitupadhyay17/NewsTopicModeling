import os
import sys
import json
import time
import logging
import pandas as pd
from typing import Optional
import re
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Safe NLTK downloads without timeout parameter
def safe_nltk_download(package):
    try:
        nltk.data.find(f'tokenizers/{package}')
        logger.info(f"✅ NLTK package {package} already available")
        return True
    except LookupError:
        try:
            logger.info(f"📥 Downloading NLTK package: {package}")
            nltk.download(package, quiet=True)
            logger.info(f"✅ NLTK package {package} downloaded")
            return True
        except Exception as e:
            logger.warning(f"⚠️ Failed to download {package}: {e}")
            return False

# Download required NLTK packages with error handling
required_packages = ['punkt', 'stopwords', 'wordnet', 'averaged_perceptron_tagger']
for pkg in required_packages:
    safe_nltk_download(pkg)

# Preprocessing Class
class AdvancedTextPreprocessor:
    def __init__(self, sql_connection_manager, use_spacy: bool = True):
        self.sql_manager = sql_connection_manager
        self.use_spacy = use_spacy
        self.stopwords = set(stopwords.words('english'))
        self.lemmatizer = WordNetLemmatizer()
        self._compile_patterns()
        self._init_spacy()

    def _compile_patterns(self):
        self.url_pattern = re.compile(r'https?://\S+')
        self.email_pattern = re.compile(r'\S+@\S+')
        self.special_chars = re.compile(r'[^\w\s]')
        self.whitespace = re.compile(r'\s+')

    def _init_spacy(self):
        if self.use_spacy:
            try:
                import spacy
                self.nlp = spacy.load("en_core_web_sm")
                logger.info("✅ SpaCy model loaded successfully")
            except (ImportError, OSError):
                logger.warning("⚠️ SpaCy not available, falling back to NLTK")
                self.use_spacy = False
                self.nlp = None
        else:
            self.nlp = None

    def preprocess_text(self, text: str) -> str:
        if not text or not isinstance(text, str):
            return ""
        
        # Basic cleaning
        text = self.url_pattern.sub('', text)
        text = self.email_pattern.sub('', text)
        text = self.special_chars.sub(' ', text)
        text = text.lower()
        text = self.whitespace.sub(' ', text).strip()
        
        if self.use_spacy and self.nlp:
            return self._preprocess_with_spacy(text)
        else:
            return self._preprocess_with_nltk(text)

    def _preprocess_with_spacy(self, text: str) -> str:
        doc = self.nlp(text)
        tokens = [
            token.lemma_ for token in doc
            if not token.is_stop and not token.is_punct and len(token.text) > 2
        ]
        return ' '.join(tokens)

    def _preprocess_with_nltk(self, text: str) -> str:
        tokens = word_tokenize(text)
        tokens = [
            self.lemmatizer.lemmatize(token) for token in tokens
            if token not in self.stopwords and len(token) > 2 and token.isalpha()
        ]
        return ' '.join(tokens)

    def process(self, batch_id: Optional[str] = None) -> int:
        query = """
            SELECT article_id, title, description, content, batch_id
            FROM raw_articles
            WHERE article_id NOT IN (
                SELECT article_id FROM preprocessed_articles
            )
        """
        if batch_id:
            query += " AND batch_id = %s"
            query_params = (batch_id,)
        else:
            query_params = ()

        try:
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(query, conn, params=query_params)

            if df.empty:
                logger.info(f"No new articles to preprocess for batch={batch_id}.")
                return 0

            results = []
            for _, row in df.iterrows():
                full_text = f"{row['title']} {row['description']} {row['content']}"
                start_time = time.time()
                cleaned = self.preprocess_text(full_text)
                duration = round(time.time() - start_time, 3)

                if cleaned:
                    tokens = cleaned.split()
                    results.append({
                        "article_id": row["article_id"],
                        "cleaned_text": cleaned,
                        "tokens": json.dumps(tokens),
                        "lemmatized_text": cleaned,
                        "word_count": len(tokens),
                        "preprocessing_timestamp": pd.Timestamp.utcnow(),
                        "preprocessing_duration_sec": duration
                    })

            if results:
                result_df = pd.DataFrame(results)
                result_df.to_sql(
                    "preprocessed_articles",
                    self.sql_manager.engine,
                    index=False,
                    if_exists="append",
                    method="multi"
                )
                logger.info(f"✅ Inserted {len(result_df)} preprocessed articles for batch={batch_id}")
                return len(result_df)

            return 0

        except Exception as e:
            logger.exception(f"❌ Preprocessing failed: {e}")
            return 0

# Entry point
def run_nlp_pipeline(batch_id: Optional[str] = None):
    conn = create_connection_from_config()
    processor = AdvancedTextPreprocessor(conn)
    count = processor.process(batch_id=batch_id)
    logger.info(f"🧠 NLP pipeline complete for batch={batch_id}: {count} articles processed.")
    return count > 0

if __name__ == "__main__":
    run_nlp_pipeline()
