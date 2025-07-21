# 📰 News Topic Modeling & Analytics Pipeline

A robust and production-ready solution for automated news ingestion, real-time topic modeling, deduplication, and analytics — powered by Python, Streamlit, and MySQL.

---

## Table of Contents

- [Features](#features)
- [Quickstart](#quickstart)
- [Project Structure](#project-structure)
- [Security & Best Practices](#security--best-practices)
- [Analytics Integration](#analytics-integration)
- [For Developers](#for-developers)
- [Roadmap](#roadmap)

---

## ✨ Features

- **Automated News Ingestion:** Supports APIs and RSS feeds.
- **Advanced NLP Preprocessing:** Uses NLTK and spaCy for robust text cleaning.
- **Topic Modeling:** Fast, interpretable LDA classification.
- **Deduplication & Efficient Storage:** Lean MySQL schema and rolling window retention.
- **Interactive Dashboards:** Streamlit for operations and analytics. *(Power BI integration is deprecated—see [Analytics Integration](#analytics-integration) for details.)*
- **Secrets Management:** Industry-standard — `.streamlit/secrets.toml` (not tracked in version control).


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
    # In Python: (in a shell)
    import nltk
    nltk.download('punkt')
    nltk.download('stopwords')
    nltk.download('wordnet')
    ```
    ```
    python -m spacy download en_core_web_sm
    ```

4. **Initialize the database:**  
    See schema in `database/schema.sql`.

5. **Start the Streamlit dashboard:**
    ```
    streamlit run app.py
    ```
    - Visit [http://localhost:8501](http://localhost:8501) to view the live dashboard.

---



## 🗂️ Project Structure

```bash
.
├── .streamlit/         # Streamlit secrets/config (excluded from version control)
├── app.py              # Streamlit dashboard entrypoint
├── pages/              # Modular UI pages for dashboard navigation
├── pipeline/           # Scripts for data ingestion, NLP, and topic modeling
├── database/           # MySQL schema, connectors, and data exporters
├── models/             # Serialized LDA models and vectorizers
├── config/             # Configuration files (.env, params.yaml, etc.)
├── data/               # Raw and intermediate datasets (optional)
├── logs/               # Logs for pipeline executions and app monitoring
├── requirements.txt    # Python package dependencies
└── README.md           # Project overview and usage instructions

---

## 🔒 Security & Best Practices

- **No API keys/secrets in the repo:** All secrets handled via [Streamlit's secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).
- `.gitignore` covers config, data, secrets, and private models.
- Production deployment uses Streamlit Cloud's built-in secrets panel (never in code).

---

## 💡 Analytics Integration

- **Streamlit:**  
  - Multi-page dashboard for real-time pipeline metrics, topic analytics, drill-downs, and monitoring logs.
- **Power BI:**  
  - *Deprecated: There is no longer a maintained Power BI integration in this repository. If needed, reference legacy code/comments in `/database/` or request guidelines for future BI integrations.*

---

## 💻 For Developers

- All secrets are accessed via `st.secrets` in the Streamlit UI code.
- Backend scripts (under `/pipeline/`) use environment variables or `.env` files — not `st.secrets`.
- Extend or modify Streamlit dashboards by adding new Python files under `/pages/`.
- Modular organization for easy testing and maintenance.

---

## 🚦 Roadmap
- [1] Enrichments: Sentiment, NER, summarization
- [2] Dockerized/cloud-native deployment


---

**Contributions, bug reports, and enhancements are welcome: open an issue or submit a PR!**
