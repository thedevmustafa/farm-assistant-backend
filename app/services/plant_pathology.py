"""
app/services/plant_pathology.py
───────────────────────────────
Service layer for leaf disease classification.
Coordinates image preprocessing, model classification, and diagnosis metadata lookup.
"""

import time
import logging
from typing import Dict, Any

from app.repositories.appwrite import appwrite_repo
from app.ml.disease_classifier import disease_classifier

logger = logging.getLogger("api_gateway")


def predict_leaf_disease(file_bytes: bytes) -> Dict[str, Any]:
    """
    Performs image-based diagnostic prediction.
    - Runs PyTorch inference via DiseaseClassifier.
    - Correlates target classes with Appwrite pathology treatment profiles.
    """
    start_time = time.time()
    try:
        # 1. Execute classification model inference
        prediction = disease_classifier.predict(file_bytes)
        class_name = prediction["class_name"]

        # 2. Correlate with Appwrite diagnosis metadata
        profile = appwrite_repo.get_disease_profile(class_name)
        if profile:
            diagnosis_details = {
                "common_name": profile.get("common_name", "Unknown"),
                "scientific_name": profile.get("scientific_name", "Unknown"),
                "symptoms": profile.get("symptoms", "No details available."),
                "organic_control": profile.get("organic_control", "N/A"),
                "chemical_control": profile.get("chemical_control", "N/A"),
                "severity": profile.get("severity", "Unknown"),
            }
        else:
            diagnosis_details = {
                "common_name": "Unknown",
                "scientific_name": "Unknown",
                "symptoms": "No details available in the database.",
                "organic_control": "N/A",
                "chemical_control": "N/A",
                "severity": "Unknown",
            }

        inference_time_ms = (time.time() - start_time) * 1000

        return {
            "prediction": prediction,
            "diagnosis": diagnosis_details,
            "inference_time_ms": round(inference_time_ms, 2),
        }
    except Exception as e:
        logger.error(f"Pathology prediction execution failed: {e}")
        raise ValueError(f"Inference processing failed: {str(e)}")
