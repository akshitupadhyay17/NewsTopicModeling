import os
import sys
import json
import pickle
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
from sqlalchemy import text as sql_text  # Rename to avoid conflict
from database.sql_connection import create_connection_from_config
from pipeline.preprocess import AdvancedTextPreprocessor
from log_config import setup_logger

logger = setup_logger("topic_modelling")

class LDATopicModelService:
    """
    Topic modeling service using a pretrained Gensim LDA model.
    """

    def __init__(self, model_path: str = None):
        if model_path is None:
            # Use your existing model file
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            model_path = os.path.join(project_root, "models", "topic_modelling.pkl")
        
        self.model_path = model_path
        self.model = None
        self.dictionary = None
        self.corpus = []
        self.tokenised_data = []
        self.result_df = None
        self.topics = []
        self.model_metadata = {}
        self.sql_manager = create_connection_from_config()
        self.preprocessor = AdvancedTextPreprocessor(self.sql_manager)
        self._load_model_bundle()

    def _load_model_bundle(self):
        """Load the pickled model bundle containing Gensim LDA model + Dictionary"""
        try:
            if not os.path.exists(self.model_path):
                logger.error(f"❌ Model file not found at {self.model_path}")
                raise FileNotFoundError(f"Model file not found: {self.model_path}")

            logger.info(f"📦 Loading model from: {self.model_path}")
            with open(self.model_path, 'rb') as f:
                bundle = pickle.load(f)

            # Handle Gensim model bundle structure
            if isinstance(bundle, dict):
                self.model = bundle.get('lda_model')
                self.dictionary = bundle.get('dictionary')
                self.corpus = bundle.get('corpus', [])
                self.tokenised_data = bundle.get('tokenised_data', [])
                self.result_df = bundle.get('result_df')
                self.model_metadata = bundle.get('metadata', {})
            else:
                raise ValueError("Expected dictionary bundle format")

            if not self.model:
                raise ValueError("Gensim LDA model not found in bundle")
            
            if not self.dictionary:
                raise ValueError("Gensim dictionary not found in bundle")

            # Generate topic names
            n_topics = getattr(self.model, 'num_topics', 8)
            self.topics = [f"Topic_{i}" for i in range(n_topics)]

            logger.info(f"✅ Loaded Gensim LDA model with {n_topics} topics")
            logger.info(f"   Model type: {type(self.model).__name__}")
            logger.info(f"   Dictionary size: {len(self.dictionary)} words")

        except Exception as e:
            logger.exception(f"❌ Failed to load model: {e}")
            raise

    def classify_article(self, text: str) -> Dict[str, Any]:
        """Classify a single article using Gensim LDA"""
        try:
            if not text or not text.strip():
                return None

            # Tokenize and preprocess text
            tokens = self._preprocess_text(text)
            
            # Convert to bag of words using dictionary
            bow = self.dictionary.doc2bow(tokens)
            
            if not bow:  # Empty bow
                logger.warning("⚠️ Empty bag of words after preprocessing")
                return {
                    "topic_id": 0,
                    "confidence": 0.1,
                    "keywords": "general",
                    "topic_distribution": [0.1] * len(self.topics)
                }
            
            # Get topic distribution
            topic_dist = self.model[bow]
            
            # Convert to numpy array format
            prob_dist = np.zeros(len(self.topics))
            for topic_id, prob in topic_dist:
                prob_dist[topic_id] = prob
            
            # Get dominant topic
            topic_id = int(np.argmax(prob_dist))
            confidence = float(prob_dist[topic_id])
            
            # Get topic keywords
            keywords = self._get_topic_keywords(topic_id)
            
            return {
                "topic_id": topic_id,
                "confidence": confidence,
                "keywords": keywords,
                "topic_distribution": prob_dist.tolist()
            }
            
        except Exception as e:
            logger.error(f"❌ Classification failed: {e}")
            return {
                "topic_id": 0,
                "confidence": 0.1,
                "keywords": "general",
                "topic_distribution": [0.1] * len(self.topics)
            }

    def _preprocess_text(self, text: str) -> list:
        """Simple text preprocessing for Gensim"""
        import re
        
        # Convert to lowercase and remove special characters
        text = re.sub(r'[^a-zA-Z\s]', '', text.lower())
        
        # Simple tokenization
        tokens = text.split()
        
        # Remove very short words
        tokens = [token for token in tokens if len(token) > 2]
        
        # Remove common stop words
        stop_words = {'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'a', 'an'}
        tokens = [token for token in tokens if token not in stop_words]
        
        return tokens

    def _get_topic_keywords(self, topic_id: int, n_words: int = 10) -> str:
        """Extract top keywords for a topic from Gensim model"""
        try:
            topic_words = self.model.show_topic(topic_id, topn=n_words)
            keywords = [word for word, prob in topic_words]
            return ", ".join(keywords)
        except Exception as e:
            logger.error(f"❌ Failed to extract keywords: {e}")
            return f"topic_{topic_id}_keywords"

class TopicModelManager:
    """Simple topic model manager for compatibility"""
    
    def __init__(self):
        self.model_path = os.path.join(os.path.dirname(__file__), "..", "models")
        os.makedirs(self.model_path, exist_ok=True)
    
    def load_or_create_model(self, texts):
        """Load existing model or create dummy model"""
        try:
            # Try to load existing model
            model_file = os.path.join(self.model_path, "topic_modelling.pkl")
            if os.path.exists(model_file):
                with open(model_file, 'rb') as f:
                    model_data = pickle.load(f)
                    return model_data.get('model'), model_data.get('vectorizer')
        except:
            pass
        
        # Create dummy model for testing
        logger.warning("⚠️ Using dummy topic model - replace with trained model")
        return self._create_dummy_model()
    
    def _create_dummy_model(self):
        """Create dummy model for testing"""
        class DummyModel:
            def transform(self, X):
                return np.random.dirichlet([1]*8, len(X))
        
        class DummyVectorizer:
            def transform(self, texts):
                return np.random.rand(len(texts), 100)
        
        return DummyModel(), DummyVectorizer()
    
    def classify_single_article(self, text, model, vectorizer):
        """Classify single article"""
        try:
            vec = vectorizer.transform([text])
            prob_dist = model.transform(vec)[0]
            topic_id = int(np.argmax(prob_dist))
            confidence = float(prob_dist[topic_id])
            keywords = f"topic_{topic_id}_keywords"
            return topic_id, confidence, keywords
        except Exception as e:
            logger.error(f"Classification error: {e}")
            return 0, 0.5, "default_keywords"

def run_topic_model(batch_id: str = None):
    """Run topic modeling using existing Gensim LDA model"""
    logger.info(f"🧠 Starting topic modeling for batch: {batch_id}")
    
    try:
        # Initialize service with your existing Gensim model
        service = LDATopicModelService()
        
        # Get connection
        conn = create_connection_from_config()
        
        # Get preprocessed articles for this batch
        with conn.get_connection() as db_conn:
            query = sql_text("""
                SELECT p.preprocessed_id, p.article_id, p.lemmatized_text
                FROM preprocessed_articles p
                JOIN raw_articles r ON p.article_id = r.article_id
                WHERE r.batch_id = :batch_id
                AND p.lemmatized_text IS NOT NULL
                AND p.word_count >= 10
                AND p.preprocessed_id NOT IN (
                    SELECT preprocessed_id FROM topic_results 
                    WHERE preprocessed_id IS NOT NULL
                )
            """)
            
            result = db_conn.execute(query, {"batch_id": batch_id})
            articles = result.fetchall()
            
            if not articles:
                logger.warning(f"⚠️ No articles found for batch {batch_id}")
                return {"status": "no_data", "batch_id": batch_id}
            
            logger.info(f"📊 Processing {len(articles)} articles for topic modeling")
            
            # Process each article
            results = []
            for row in articles:
                preprocessed_id, article_id, article_text = row
                
                # Classify article using Gensim LDA
                classification = service.classify_article(article_text)
                
                if classification:
                    results.append({
                        "preprocessed_id": preprocessed_id,
                        "article_id": article_id,
                        "topic_id": classification["topic_id"],
                        "confidence": classification["confidence"],
                        "keywords": classification["keywords"],
                        "topic_distribution": json.dumps(classification["topic_distribution"]),
                        "batch_id":batch_id
                    })
            
            # Batch insert results
            if results:
                insert_query = sql_text("""
                    INSERT INTO topic_results 
                    (preprocessed_id, article_id, topic_id, confidence, keywords, 
                     topic_distribution, batch_id,model_version, classification_timestamp)
                    VALUES 
                    (:preprocessed_id, :article_id, :topic_id, :confidence, :keywords,
                     :topic_distribution, :batch_id,'gensim_lda_v1', NOW())
                """)
                
                db_conn.execute(insert_query, results)
                db_conn.commit()
                
                logger.info(f"✅ Classified {len(results)} articles successfully")
                
                return {
                    "status": "success",
                    "batch_id": batch_id,
                    "processed": len(results),
                    "topics": len(set(r["topic_id"] for r in results))
                }
            else:
                logger.warning("⚠️ No successful classifications")
                return {"status": "no_results", "batch_id": batch_id}
                
    except Exception as e:
        logger.exception(f"❌ Topic modeling failed: {e}")
        return {"status": "error", "batch_id": batch_id, "error": str(e)}

# Ensure backward compatibility
if __name__ == "__main__":
    import sys
    batch_id = sys.argv[1] if len(sys.argv) > 1 else None
    result = run_topic_model(batch_id)
    print(f"Result: {result}")
