"""Setup script for the topic modeling project"""
import subprocess
import sys
import os

def run_command(command):
    """Run a command and return success status"""
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        print(f"Output: {e.stdout}")
        print(f"Error: {e.stderr}")
        return False

def main():
    print("🚀 Setting up Topic Modeling Project...")
    
    # 1. Install requirements
    print("\n📦 Installing Python packages...")
    if not run_command("pip install -r requirements.txt"):
        print("❌ Failed to install requirements")
        return
    
    # 2. Download NLTK data
    print("\n📥 Downloading NLTK data...")
    if not run_command("python setup_nltk.py"):
        print("❌ Failed to download NLTK data")
        return
    
    # 3. Download spaCy model
    print("\n🧠 Downloading spaCy model...")
    if not run_command("python -m spacy download en_core_web_sm"):
        print("❌ Failed to download spaCy model")
        return
    
    print("\n✅ Setup complete! You can now run:")
    print("   streamlit run app.py")

if __name__ == "__main__":
    main()