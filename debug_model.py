#!/usr/bin/env python3
"""
Debug the existing model structure
"""
import pickle
import os

def debug_model():
    model_path = "models/topic_modelling.pkl"
    
    print(f"🔍 Debugging model at: {model_path}")
    
    with open(model_path, 'rb') as f:
        bundle = pickle.load(f)
    
    print(f"Bundle type: {type(bundle)}")
    
    if isinstance(bundle, dict):
        print(f"Bundle keys: {list(bundle.keys())}")
        
        for key, value in bundle.items():
            print(f"  {key}: {type(value)}")
            
            if hasattr(value, 'vocabulary_'):
                print(f"    Has vocabulary: {len(value.vocabulary_)} words")
            if hasattr(value, 'n_components'):
                print(f"    Topics: {value.n_components}")
    
    return bundle

if __name__ == "__main__":
    debug_model()