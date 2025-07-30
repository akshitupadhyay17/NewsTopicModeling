"""
Model evaluation utilities for topic modeling pipeline.
Provides metrics and analysis for topic model performance.
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.sql_connection import create_connection_from_config

# Setup logging
try:
    from log_config import setup_logger
    logger = setup_logger(__name__)
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

def summarize_batch_results(df_results: pd.DataFrame) -> Dict[str, Any]:
    """
    Compute batch-level stats, e.g. #articles, topic diversity, min/max confidence.
    """
    required_cols = ["article_id", "topic_id", "confidence"]
    for col in required_cols:
        if col not in df_results.columns:
            raise ValueError(f"Missing column '{col}' in results DataFrame")
    
    if df_results.empty:
        return {
            "total_articles": 0,
            "unique_topics": 0,
            "avg_confidence": 0.0,
            "min_confidence": 0.0,
            "max_confidence": 0.0,
            "topic_distribution": {},
            "low_confidence_count": 0
        }
    
    summary = {
        "total_articles": len(df_results),
        "unique_topics": df_results["topic_id"].nunique(),
        "avg_confidence": float(df_results["confidence"].mean()),
        "min_confidence": float(df_results["confidence"].min()),
        "max_confidence": float(df_results["confidence"].max()),
        "topic_distribution": df_results["topic_id"].value_counts().to_dict(),
        "low_confidence_count": int((df_results["confidence"] < 0.5).sum())
    }
    
    return summary

def evaluate_topic_quality(batch_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Evaluate topic model quality for a specific batch or overall.
    """
    conn = create_connection_from_config()
    
    try:
        # Build query
        query = """
            SELECT tr.article_id, tr.topic_id, tr.confidence, 
                   tr.topic_keywords, tr.model_version, tr.batch_id,
                   ra.title, ra.content
            FROM topic_results tr
            JOIN raw_articles ra ON tr.article_id = ra.article_id
        """
        
        params = []
        if batch_id:
            query += " WHERE tr.batch_id = %s"
            params.append(batch_id)
        
        query += " ORDER BY tr.classification_timestamp DESC"
        
        with conn.get_connection() as db_conn:
            df = pd.read_sql(query, db_conn, params=params)
        
        if df.empty:
            logger.warning(f"No topic results found for batch_id={batch_id}")
            return {"status": "no_data", "batch_id": batch_id}
        
        # Basic statistics
        summary = summarize_batch_results(df)
        
        # Topic coherence analysis
        topic_coherence = analyze_topic_coherence(df)
        
        # Confidence distribution
        confidence_dist = {
            "high_confidence": int((df["confidence"] >= 0.8).sum()),
            "medium_confidence": int(((df["confidence"] >= 0.5) & (df["confidence"] < 0.8)).sum()),
            "low_confidence": int((df["confidence"] < 0.5).sum())
        }
        
        evaluation = {
            "status": "success",
            "batch_id": batch_id,
            "evaluation_timestamp": datetime.now().isoformat(),
            "summary": summary,
            "topic_coherence": topic_coherence,
            "confidence_distribution": confidence_dist,
            "model_versions": df["model_version"].unique().tolist()
        }
        
        logger.info(f"✅ Evaluation complete for batch_id={batch_id}")
        return evaluation
        
    except Exception as e:
        logger.exception(f"❌ Evaluation failed: {e}")
        return {"status": "error", "error": str(e), "batch_id": batch_id}

def analyze_topic_coherence(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze topic coherence based on keyword overlap and article similarity.
    """
    try:
        coherence_scores = {}
        
        for topic_id in df["topic_id"].unique():
            topic_articles = df[df["topic_id"] == topic_id]
            
            # Basic coherence metrics
            avg_confidence = float(topic_articles["confidence"].mean())
            article_count = len(topic_articles)
            
            # Keyword consistency (if available)
            keywords_consistency = 1.0  # Default
            if "topic_keywords" in topic_articles.columns:
                try:
                    keywords_list = []
                    for keywords_json in topic_articles["topic_keywords"].dropna():
                        if keywords_json:
                            keywords = json.loads(keywords_json)
                            keywords_list.extend(keywords)
                    
                    # Calculate keyword diversity
                    unique_keywords = len(set(keywords_list))
                    total_keywords = len(keywords_list)
                    keywords_consistency = unique_keywords / max(total_keywords, 1)
                    
                except (json.JSONDecodeError, TypeError):
                    pass
            
            coherence_scores[int(topic_id)] = {
                "avg_confidence": avg_confidence,
                "article_count": article_count,
                "keywords_consistency": keywords_consistency,
                "coherence_score": (avg_confidence + keywords_consistency) / 2
            }
        
        # Overall coherence
        overall_coherence = np.mean([score["coherence_score"] for score in coherence_scores.values()])
        
        return {
            "topic_scores": coherence_scores,
            "overall_coherence": float(overall_coherence),
            "total_topics": len(coherence_scores)
        }
        
    except Exception as e:
        logger.error(f"❌ Coherence analysis failed: {e}")
        return {"topic_scores": {}, "overall_coherence": 0.0, "total_topics": 0}

def get_model_performance_history(days: int = 7) -> Dict[str, Any]:
    """
    Get model performance trends over the last N days.
    """
    conn = create_connection_from_config()
    
    try:
        query = """
            SELECT DATE(classification_timestamp) as date,
                   COUNT(*) as articles_classified,
                   AVG(confidence) as avg_confidence,
                   COUNT(DISTINCT topic_id) as unique_topics,
                   model_version
            FROM topic_results
            WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
            GROUP BY DATE(classification_timestamp), model_version
            ORDER BY date DESC
        """
        
        with conn.get_connection() as db_conn:
            df = pd.read_sql(query, db_conn, params=[days])
        
        if df.empty:
            return {"status": "no_data", "days": days}
        
        # Convert to performance metrics
        performance_data = []
        for _, row in df.iterrows():
            performance_data.append({
                "date": str(row["date"]),
                "articles_classified": int(row["articles_classified"]),
                "avg_confidence": float(row["avg_confidence"]),
                "unique_topics": int(row["unique_topics"]),
                "model_version": row["model_version"]
            })
        
        return {
            "status": "success",
            "days": days,
            "performance_history": performance_data,
            "total_days": len(performance_data)
        }
        
    except Exception as e:
        logger.exception(f"❌ Performance history failed: {e}")
        return {"status": "error", "error": str(e), "days": days}

def export_evaluation_report(batch_id: Optional[str] = None, output_path: str = "evaluation_report.json"):
    """
    Generate and export a comprehensive evaluation report.
    """
    try:
        logger.info(f"📊 Generating evaluation report for batch_id={batch_id}")
        
        # Get evaluation data
        evaluation = evaluate_topic_quality(batch_id)
        performance_history = get_model_performance_history()
        
        # Combine into comprehensive report
        report = {
            "report_timestamp": datetime.now().isoformat(),
            "batch_evaluation": evaluation,
            "performance_history": performance_history,
            "report_metadata": {
                "batch_id": batch_id,
                "generated_by": "evaluate_model.py"
            }
        }
        
        # Save report
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"✅ Evaluation report saved to {output_path}")
        return report
        
    except Exception as e:
        logger.exception(f"❌ Report generation failed: {e}")
        return {"status": "error", "error": str(e)}

# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Evaluate topic model performance")
    parser.add_argument("--batch-id", help="Specific batch ID to evaluate")
    parser.add_argument("--report", action="store_true", help="Generate full evaluation report")
    parser.add_argument("--output", default="evaluation_report.json", help="Output file for report")
    
    args = parser.parse_args()
    
    if args.report:
        report = export_evaluation_report(args.batch_id, args.output)
        print(f"Report generated: {args.output}")
    else:
        evaluation = evaluate_topic_quality(args.batch_id)
        print(json.dumps(evaluation, indent=2))
