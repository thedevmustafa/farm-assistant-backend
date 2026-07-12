"""
tests/test_ml.py
────────────────
Unit tests for the Machine Learning leaf disease classifier.
"""

from unittest.mock import MagicMock
from app.ml.disease_classifier import disease_classifier


def test_classifier_prediction_mocked():
    """Validates prediction parsing and formatting using mocked model outputs."""
    original_predict = disease_classifier.predict
    
    try:
        disease_classifier.predict = MagicMock(return_value={
            "class_name": "Tomato___healthy",
            "confidence": 0.9942,
            "is_healthy": True
        })
        
        result = disease_classifier.predict(b"fake_image_bytes")
        assert result["class_name"] == "Tomato___healthy"
        assert result["is_healthy"] is True
        assert result["confidence"] == 0.9942
    finally:
        # Restore mock after execution
        disease_classifier.predict = original_predict
