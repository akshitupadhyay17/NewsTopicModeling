import nltk
import ssl

def setup_nltk():
    """Download required NLTK packages"""
    try:
        _create_unverified_https_context = ssl._create_unverified_context
        ssl._create_default_https_context = _create_unverified_https_context
    except:
        pass

    print('Downloading NLTK packages...')
    
    packages = ['stopwords', 'wordnet', 'averaged_perceptron_tagger', 'punkt']
    
    for package in packages:
        try:
            print(f'Downloading {package}...')
            nltk.download(package, quiet=False)
            print(f'{package} downloaded successfully')
        except Exception as e:
            print(f'Failed to download {package}: {e}')
    
    print('NLTK setup complete!')

if __name__ == "__main__":
    setup_nltk()
