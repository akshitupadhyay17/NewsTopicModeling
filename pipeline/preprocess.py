<<<<<<< HEAD
import os
import sys
=======
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
import re
import json
import time
import logging
import pandas as pd
import numpy as np
<<<<<<< HEAD

from typing import Optional
from bs4 import BeautifulSoup
=======
from typing import List, Dict, Optional, Set
import logging
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

import nltk
import spacy

from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from database.sql_connection import create_connection_from_config

# --------------------------- Setup Logging --------------------------- #
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --------------------------- NLTK Downloads --------------------------- #
def safe_nltk_download(pkg: str):
    try:
        nltk.data.find(f'corpora/{pkg}')
    except LookupError:
        nltk.download(pkg)

for pkg in ['punkt', 'stopwords', 'wordnet', 'averaged_perceptron_tagger']:
    safe_nltk_download(pkg)

# --------------------------- Preprocessor Class --------------------------- #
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
        self.nlp = None
        if self.use_spacy:
            try:
                self.nlp = spacy.load("en_core_web_sm", disable=["parser", "ner"])
                logger.info("✅ spaCy loaded successfully.")
            except Exception as e:
                logger.warning(f"⚠️ spaCy load failed: {e}. Falling back to NLTK.")
                self.use_spacy = False

    def preprocess_text(self, text: str) -> str:
        if not text or not isinstance(text, str):
            return ""

        text = BeautifulSoup(text, "html.parser").get_text()
        text = self.url_pattern.sub('', text)
        text = self.email_pattern.sub('', text)
        text = self.special_chars.sub('', text)
        text = re.sub(r'(.)\1{2,}', r'\1\1', text)  # collapse repeated characters
        text = self.whitespace.sub(' ', text).strip()

        if self.use_spacy and self.nlp:
            return ' '.join([
                token.lemma_.lower()
                for token in self.nlp(text)
                if token.is_alpha and not token.is_stop
            ])
        else:
            tokens = word_tokenize(text.lower())
            tokens = [t for t in tokens if t.isalpha() and t not in self.stopwords]
            return ' '.join(self.lemmatizer.lemmatize(t) for t in tokens)

    def process(self, batch_id: Optional[str] = None) -> int:
        query = """
            SELECT article_id, title, description, content, batch_id
            FROM raw_articles
            WHERE article_id NOT IN (
                SELECT article_id FROM preprocessed_articles
            )
        """
        query_params = ()
        if batch_id:
            query += " AND batch_id = %s"
            query_params = (batch_id,)

        try:
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(query, conn, params=query_params)

            logger.info(f"🔍 Retrieved {len(df)} articles for batch={batch_id}")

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
            else:
                logger.warning("⚠️ No cleaned text generated.")
                return 0

        except Exception as e:
            logger.exception(f"❌ Preprocessing failed: {e}")
            return 0

# --------------------------- Entry Point --------------------------- #
def run_nlp_pipeline(batch_id: Optional[str] = None):
    conn = create_connection_from_config()
    processor = AdvancedTextPreprocessor(conn)
    count = processor.process(batch_id=batch_id)
    logger.info(f"🧠 NLP pipeline complete for batch={batch_id}: {count} articles processed.")
    return count > 0
if __name__ == '__main__':
    batch_id = sys.argv[1] if len(sys.argv) > 1 else None
    run_nlp_pipeline(batch_id)
