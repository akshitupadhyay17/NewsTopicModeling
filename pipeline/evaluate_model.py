"""
Model evaluation utilities for topic modeling.
Calculate coherence, perplexity, topic distinctiveness, topic distribution, and other key metrics.
"""

import pandas as pd
from typing import List, Optional, Dict, Any

# Optional: Uncomment if you use Gensim for LDA
# from gensim.models import LdaModel, CoherenceModel
# from gensim.corpora import Dictionary

def calculate_perplexity(lda_model, corpus) -> float:
    """
    Compute model perplexity. Lower is better.
    """
    return lda_model.log_perplexity(corpus)

def calculate_coherence(
    lda_model,
    texts: List[List[str]],
    dictionary,
    coherence: str = "c_v"
) -> float:
    """
    Compute topic coherence using Gensim's CoherenceModel.
    Coherence types: 'u_mass', 'c_v', 'c_uci', 'c_npmi'
    """
    from gensim.models import CoherenceModel
    cm = CoherenceModel(
        model=lda_model,
        texts=texts,
        dictionary=dictionary,
        coherence=coherence
    )
    return cm.get_coherence()

def get_topic_word_distributions(
    lda_model,
    dictionary,
    top_n: int = 10
) -> Dict[int, List[str]]:
    """
    Get top-N words per topic as a dict: {topic_id: [words...]}.
    """
    topic_terms = {}
    for topic_id in range(lda_model.num_topics):
        terms = lda_model.show_topic(topic_id, topn=top_n)
        topic_terms[topic_id] = [dictionary[int(term_id)] if isinstance(term_id, int) else term_id for term_id, _ in terms]
    return topic_terms

def topic_distribution(df: pd.DataFrame, topic_col: str = "topic_id") -> pd.Series:
    """
    Return distribution/counts for topics in a batch/results DataFrame.
    """
    return df[topic_col].value_counts()

def topic_uniqueness_score(
    lda_model,
    dictionary,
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
    unique_top_words = set(all_top_words)
    return len(unique_top_words) / (lda_model.num_topics * top_n)

def summarize_batch_results(
    df_results: pd.DataFrame
) -> Dict[str, Any]:
    """
    Compute batch-level stats, e.g. #articles, topic diversity, min/max confidence.
    """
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


# Example usage for Gensim LDA
if __name__ == "__main__":
    # Dummy code to demonstrate usage, fill in with your LDA model/corpus/text/preprocess pipeline
    from gensim.models import LdaModel
    from gensim.corpora import Dictionary

    # Let's suppose these came from your pipeline
    example_texts = [["cat", "sat", "mat"], ["dog", "barked"], ["cat", "dog", "run"]]
    dictionary = Dictionary(example_texts)
    corpus = [dictionary.doc2bow(text) for text in example_texts]
    lda_model = LdaModel(corpus=corpus, id2word=dictionary, num_topics=2)

    # Calculate coherence
    coh = calculate_coherence(lda_model, example_texts, dictionary)
    print("Coherence:", coh)

    # Calculate perplexity
    perp = calculate_perplexity(lda_model, corpus)
    print("Perplexity:", perp)

    # Show topic words
    topic_words = get_topic_word_distributions(lda_model, dictionary)
    print("Top topic words:", topic_words)

    # Uniqueness score
    uniq_score = topic_uniqueness_score(lda_model, dictionary)
    print("Topic uniqueness:", uniq_score)
