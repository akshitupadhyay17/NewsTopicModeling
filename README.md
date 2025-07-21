# 🚀 Real-Time News Topic Modeling Pipeline with MySQL & Power BI Integration

## 🧠 Project Overview

A production-grade, modular topic modeling pipeline designed for:
- 🔄 Automated ingestion of real-world news content from NewsAPI and RSS feeds
- 🧹 Advanced preprocessing with NLTK and spaCy
- 🧠 Real-time classification using a trained LDA model
- 💾 Structured storage in MySQL for robust analytics
- 📊 Seamless DirectQuery-based live dashboarding in Power BI

## 🏗️ System Architecture

```text
NewsAPI / RSS → raw_articles → preprocessed_articles → topic_results → Power BI
```

```
+---------------------+   +---------------------+   +------------------+   +------------------+   +----------------+
| 1. News Ingestion   | → | 2. Preprocessing     | → | 3. Topic Modeling| → | 4. MySQL Storage | → | 5. Power BI     |
+---------------------+   +---------------------+   +------------------+   +------------------+   +----------------+
| • NewsAPI, RSS      |   | • HTML stripping     |   | • LDA inference  |   | • Clean schema   |   | • DirectQuery  |
| • Scheduler enabled |   | • NLTK & spaCy       |   | • Topic mapping  |   | • Export views   |   | • Live updates |
+---------------------+   +---------------------+   +------------------+   +------------------+   +----------------+
```

## 📁 Project Directory Structure

```bash
.
├── database/               # SQL schema, views & exporters
│   ├── sql_connection.py
│   ├── sql_exporter.py
│   ├── schema.sql
│   └── powerbi_views.sql
├── scripts/                # Core pipeline logic
│   ├── fetch_news.py
│   ├── preprocess.py
│   ├── topic_model.py
│   ├── run_pipeline.py
│   └── monitor_pipeline.py
├── models/                 # Trained LDA model
│   └── lda_model.pkl
├── config/                 # API keys, DB settings
│   ├── .env
│   └── database.json
├── logs/                   # All runtime logs
│   └── automated_pipeline.log
├── data/                   # Temporary CSV exports (optional)
│   ├── raw_articles.csv
│   └── processed_articles.csv
├── setup.py                # Setup & dependency validator
├── start_application.bat   # Windows startup launcher
└── README.md               # Project documentation
```

## ⚙️ Setup Guide

### 🔧 Requirements
- Python 3.8+
- MySQL Server
- Power BI Desktop (for dashboard visualization)
- NewsAPI Key ([newsapi.org](https://newsapi.org))

### 📦 Installation
```bash
# Clone project
$ git clone https://github.com/your-org/topic-modeling-pipeline.git
$ cd topic-modeling-pipeline

# Create virtual environment
$ python -m venv venv
$ source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
$ pip install -r requirements.txt

# Download NLP models
$ python -c "import nltk; nltk.download('punkt'); nltk.download('stopwords'); nltk.download('wordnet')"
$ python -m spacy download en_core_web_sm
```

### ⚙️ Configuration
```bash
# Copy sample config files
$ cp config/.env.example config/.env
$ cp config/database.json.example config/database.json

# Edit .env with NewsAPI key
# Edit database.json with MySQL credentials
```

### 🧠 Load Your LDA Model
Place your `lda_model.pkl` under `models/`. The file must contain:
```python
{
  'model': trained_lda_model,
  'vectorizer': fitted_vectorizer,
  'topics': {0: {'label': ..., 'keywords': [...]}, ...}
}
```

### ✅ Run Setup Validation
```bash
$ python setup.py
```

## 🚀 Running the Pipeline

### 🧪 Run a Single Pipeline Cycle
```bash
$ python scripts/run_pipeline.py --single-run
```

### 🔁 Start Continuous Pipeline (Loop Mode)
```bash
$ python scripts/run_pipeline.py --fetch-interval 15
```

### 📊 Monitor Pipeline Health
```bash
$ python scripts/monitor_pipeline.py check
```

## 📈 Power BI Integration

- Use Power BI DirectQuery to connect to MySQL
- Import predefined views from `database/powerbi_views.sql`
- Key views:
  - `vw_topic_summary`
  - `vw_daily_trends_enhanced`
  - `vw_recent_articles`
  - `vw_pipeline_health`

## 🧪 Developer Tools & Component Testing

```bash
$ python scripts/fetch_news.py        # Fetch & store articles
$ python scripts/preprocess.py        # Preprocess unprocessed
$ python scripts/topic_model.py       # Classify articles
$ python database/sql_connection.py   # Test DB connection
```

## 📁 Logs & Diagnostics
```bash
logs/
├── automated_pipeline.log     # Core pipeline execution
├── monitor.log                # Health check monitoring
└── pipeline_status.json       # Current pipeline snapshot
```

## 🔒 Security Practices
- Do NOT commit `.env` or sensitive config files
- Use `.gitignore` (preconfigured)
- Rotate NewsAPI and DB credentials periodically

## 🌱 Planned Enhancements
- Apache Kafka-based streaming
- RESTful classification API
- Sentiment analysis integration
- Containerized deployment via Docker/Kubernetes

---

**Designed for production-scale, real-time news topic modeling and enterprise-grade visualization workflows.**
