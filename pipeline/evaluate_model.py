"""
Model evaluation utilities for topic modeling.
Calculate coherence, perplexity, topic distinctiveness, topic distribution, and other key metrics.
"""
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
from typing import List, Optional, Dict, Any, Union

from gensim.models import LdaModel  # Required if used in main
from gensim.corpora import Dictionary  # Required if used in main
from gensim.models.coherencemodel import CoherenceModel


def calculate_perplexity(lda_model: LdaModel, corpus: List[List[tuple]]) -> float:
    """
    Compute model perplexity. Lower is better.
    """
    return lda_model.log_perplexity(corpus)


def calculate_coherence(
    lda_model: LdaModel,
    texts: List[List[str]],
    dictionary: Dictionary,
    coherence: str = "c_v"
) -> float:
    """
    Compute topic coherence using Gensim's CoherenceModel.
    Coherence types: 'u_mass', 'c_v', 'c_uci', 'c_npmi'
    """
    cm = CoherenceModel(
        model=lda_model,
        texts=texts,
        dictionary=dictionary,
        coherence=coherence
    )
    return cm.get_coherence()


def get_topic_word_distributions(
    lda_model: LdaModel,
    dictionary: Dictionary,
    top_n: int = 10
) -> Dict[int, List[str]]:
    """
    Get top-N words per topic as a dict: {topic_id: [words...]}.
    """
    topic_terms = {}
    for topic_id in range(lda_model.num_topics):
        terms = lda_model.show_topic(topic_id, topn=top_n)
        words = []
        for term, _ in terms:
            if isinstance(term, str):
                words.append(term)
            else:
                try:
                    words.append(dictionary[int(term)])
                except (KeyError, ValueError):
                    continue
        topic_terms[topic_id] = words
    return topic_terms


def topic_distribution(df: pd.DataFrame, topic_col: str = "topic_id") -> pd.Series:
    """
    Return distribution/counts for topics in a batch/results DataFrame.
    """
    if topic_col not in df.columns:
        raise ValueError(f"Column '{topic_col}' not found in DataFrame.")
    return df[topic_col].value_counts()


def topic_uniqueness_score(
    lda_model: LdaModel,
    dictionary: Dictionary,
    top_n: int = 10
) -> float:
    """
    A simple metric: proportion of unique top-N words across topics.
    1.0 = all topic keywords are different; 0.0 = all overlap.
    """
    all_top_words = []
    for topic_id in range(lda_model.num_topics):
        words = [word for word, _ in lda_model.show_topic(topic_id, topn=top_n)]
        all_top_words.extend(words)
    total_words = lda_model.num_topics * top_n
    if total_words == 0:
        return 0.0
    unique_top_words = set(all_top_words)
    return len(unique_top_words) / total_words


def summarize_batch_results(
    df_results: pd.DataFrame
) -> Dict[str, Any]:
    """
    Compute batch-level stats, e.g. #articles, topic diversity, min/max confidence.
    """
    required_cols = ["article_id", "topic_id", "confidence"]
    for col in required_cols:
        if col not in df_results.columns:
            raise ValueError(f"Missing column '{col}' in results DataFrame")

    n_articles = df_results["article_id"].nunique()
    n_topics = df_results["topic_id"].nunique()
    avg_conf = df_results["confidence"].mean()
    min_conf = df_results["confidence"].min()
    max_conf = df_results["confidence"].max()
    topic_counts = df_results["topic_id"].value_counts().to_dict()

    return dict(
        n_articles=n_articles,
        n_topics=n_topics,
        avg_topic_confidence=avg_conf,
        min_confidence=min_conf,
        max_confidence=max_conf,
        topic_counts=topic_counts
    )


# ====================
# Example usage
# ====================
if __name__ == "__main__":
    example_texts = [["cat", "sat", "mat"], ["dog", "barked"], ["cat", "dog", "run"]]
    dictionary = Dictionary(example_texts)
    corpus = [dictionary.doc2bow(text) for text in example_texts]

    lda_model = LdaModel(corpus=corpus, id2word=dictionary, num_topics=2)

    # Coherence
    coh = calculate_coherence(lda_model, example_texts, dictionary)
    print("Coherence:", round(coh, 4))

    # Perplexity
    perp = calculate_perplexity(lda_model, corpus)
    print("Perplexity:", round(perp, 4))

    # Top-N words per topic
    topic_words = get_topic_word_distributions(lda_model, dictionary)
    print("Topic words per topic:")
    for topic_id, words in topic_words.items():
        print(f"  Topic {topic_id}: {words}")

    # Topic uniqueness score
    uniq_score = topic_uniqueness_score(lda_model, dictionary)
    print("Topic uniqueness score:", round(uniq_score, 4))
