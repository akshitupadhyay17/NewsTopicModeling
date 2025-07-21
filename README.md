# 📰 News Topic Modeling & Analytics Pipeline

A robust and production-ready solution for automated news ingestion, real-time topic modeling, deduplication, and analytics — powered by Python, Streamlit, MySQL, and Power BI.

---

## ✨ Features

- **Automated News Ingestion:** Supports APIs and RSS feeds
- **Advanced NLP Preprocessing:** NLTK + spaCy
- **Topic Modeling:** Fast, interpretable LDA classification
- **Deduplication & Efficient Storage:** Clean MySQL schema, rolling window retention
- **Interactive Dashboards:** Streamlit for operations and analysis, Power BI for business users
- **Secrets Management:** Industry-standard — `.streamlit/secrets.toml` (not tracked in version control)

---

## 🚀 Quickstart

1. **Clone the repository & create a virtual environment:**

    ```
    git clone https://github.com/your-org/news-topic-modeling-pipeline.git
    cd news-topic-modeling-pipeline
    python -m venv venv
    source venv/bin/activate  # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    ```

2. **Configure secrets:**

    - Add your API keys and database credentials to `.streamlit/secrets.toml`.
    - *Do not commit this file — it is excluded in `.gitignore`!*

3. **Download NLP models:**

    ```
    python -c "import nltk; nltk.download('punkt'); nltk.download('stopwords'); nltk.download('wordnet')"
    python -m spacy download en_core_web_sm
    ```

4. **Start the Streamlit dashboard:**

    ```
    streamlit run app.py
    ```

    Visit [http://localhost:8501](http://localhost:8501) to view.



## 🗂️ Project Structure

.
├── .streamlit/ # Streamlit secrets/config (never committed)
├── app.py # Streamlit dashboard entrypoint
├── pages/ # Modular UI pages for dashboard
├── pipeline/ # Ingestion, NLP, topic modeling scripts
├── database/ # MySQL connectors, schema, exporters
├── models/ # Trained LDA and vectorizer
├── config/ # Non-secret configs (.env, params)
├── data/ # Optional raw/intermediate exports
├── logs/ # Pipeline/execution logs
├── requirements.txt # Python dependencies
└── README.md

## 🔒 Security & Best Practices

- **No API keys/secrets in the repo** — all secrets handled via [Streamlit's secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).
- `.gitignore` covers config, data, secrets, and private models.
- Production deployment uses Streamlit Cloud's built-in secrets panel (never in code).

---

## 💡 Analytics Integration

- **Power BI:**  
  - Connects via DirectQuery to MySQL (see `/database/powerbi_views.sql`)
  - Pre-built views for trends, topic summaries, and pipeline health

- **Streamlit:**  
  - Multi-page dashboard for real-time pipeline metrics, topic analytics, drill-downs, and monitoring logs.

---

## 💻 For Developers

- All secrets are accessed via `st.secrets` in Streamlit UI code.
- Backend scripts (under `/pipeline/`) use `.env` or standard env vars — not `st.secrets`.
- You can extend with additional Streamlit pages by adding to `/pages/`!

---

## 🚦 Roadmap Ideas

- Streaming ingestion with Kafka
- Dockerized/cloud-native deployment
- RESTful API endpoints
- Enrichments: Sentiment, NER, summarization

---
