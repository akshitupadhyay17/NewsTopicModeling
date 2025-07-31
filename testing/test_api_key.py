import requests
import streamlit as st
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv("config/.env")

print("🔍 Checking API key sources...")

# Check Streamlit secrets
try:
    st_api_key = st.secrets["NEWS_API_KEY"]
    print(f"Streamlit secrets: {st_api_key[:10]}...")
except:
    print("❌ No Streamlit secrets found")
    st_api_key = None

# Check .env file
env_api_key = os.getenv("NEWS_API_KEY")
if env_api_key:
    print(f".env file: {env_api_key[:10]}...")
else:
    print("❌ No .env API key found")

# Use the correct API key (from secrets.toml)
api_key = "a24fde1bb4b84191b11015795075f945"  # Your actual key
print(f"Testing with correct key: {api_key[:10]}...")

# Test the API
url = "https://newsapi.org/v2/everything"
params = {
    "q": "technology",
    "language": "en",
    "pageSize": 5,
    "apiKey": api_key
}

response = requests.get(url, params=params)
print(f"Status Code: {response.status_code}")
print(f"Response: {response.text[:200]}...")

if response.status_code == 200:
    print("✅ API key is working!")
else:
    print(f"❌ API key failed: {response.status_code}")
