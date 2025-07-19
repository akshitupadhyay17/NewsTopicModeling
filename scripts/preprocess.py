#!/usr/bin/env python3
"""
Advanced Text Preprocessing Module integrated with topic modeling pipeline.
"""
import os
import re
import json
import time
import pandas as pd
import numpy as np
from typing import List, Dict, Optional, Set
import logging

# NLP libraries
import nltk
import spacy
from bs4 import BeautifulSoup
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize, sent_tokenize
from nltk.stem import WordNetLemmatizer
from nltk.tag import pos_tag

# Download required NLTK data
nltk.download('punkt')
nltk.download('stopwords')
nltk.download('wordnet')
nltk.download('averaged_perceptron_tagger')

from sql_connection import create_connection_from_config

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedTextPreprocessor:
    def __init__(self, sql_connection_manager, use_spacy: bool = True):
        self.sql_manager = sql_connection_manager
        self.use_spacy = use_spacy
        self.lemmatizer = WordNetLemmatizer()
        self.stopwords = set(stopwords.words('english'))
        self._compile_patterns()
        self.nlp = None
        if use_spacy:
            try:
                self.nlp = spacy.load('en_core_web_sm', disable=['parser', 'ner'])
                logger.info("✅ spaCy model loaded")
            except Exception as e:
                logger.warning(f"spaCy load failed: {e}, falling back to NLTK")
                self.use_spacy = False

    def _compile_patterns(self):
        self.url_pattern = re.compile(r'https?://\S+')
        self.email_pattern = re.compile(r'\S+@\S+')
        self.special_chars = re.compile(r'[^\w\s]')
        self.whitespace = re.compile(r'\s+')

    def preprocess_text(self, text: str) -> str:
        if not text:
            return ""
        text = BeautifulSoup(text, "html.parser").get_text()
        text = self.url_pattern.sub('', text)
        text = self.email_pattern.sub('', text)
        text = self.special_chars.sub('', text)
        text = self.whitespace.sub(' ', text).strip()
        if self.use_spacy and self.nlp:
            return ' '.join([token.lemma_.lower() for token in self.nlp(text)
                             if not token.is_stop and token.is_alpha])
        else:
            tokens = word_tokenize(text.lower())
            tokens = [t for t in tokens if t.isalpha() and t not in self.stopwords]
            return ' '.join([self.lemmatizer.lemmatize(t) for t in tokens])

    def process(self):
        query = """
        SELECT article_id, title, description, content
        FROM raw_articles
        WHERE article_id NOT IN (SELECT article_id FROM preprocessed_articles)
        """
        try:
            with self.sql_manager.get_connection() as conn:
                df = pd.read_sql(query, conn)
                logger.info(f"🧾 {len(df)} articles to preprocess")
                if df.empty:
                    return 0
                results = []
                for _, row in df.iterrows():
                    full_text = f"{row['title']} {row['description']} {row['content']}"
                    cleaned = self.preprocess_text(full_text)
                    if cleaned:
                        results.append({
                            'article_id': row['article_id'],
                            'cleaned_text': cleaned,
                            'tokens': json.dumps(cleaned.split()),
                            'lemmatized_text': cleaned,
                            'word_count': len(cleaned.split()),
                            'preprocessing_duration_ms': 0  # placeholder
                        })
                result_df = pd.DataFrame(results)
                if not result_df.empty:
                    result_df['preprocessing_timestamp'] = pd.Timestamp.utcnow()
                    self.sql_manager.bulk_insert_dataframe(
                        result_df,
                        table_name='preprocessed_articles',
                        if_exists='append'
                    )
                    logger.info(f"✅ {len(result_df)} preprocessed articles inserted")
                    return len(result_df)
                return 0
        except Exception as e:
            logger.error(f"❌ Preprocessing failed: {e}")
            return 0

def run_nlp_pipeline():
    conn = create_connection_from_config()
    processor = AdvancedTextPreprocessor(conn)
    processor.process()

if __name__ == '__main__':
    run_nlp_pipeline()