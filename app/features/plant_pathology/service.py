"""
app/features/plant_pathology/service.py
────────────────────────────────────────
Service layer for the Plant Pathology API.
Initialises the MobileNetV2 leaf disease classifier model and executes CPU-bound inference.
"""

import io
import os
import time
from typing import cast

import torch
from PIL import Image
from torchvision import models, transforms
from appwrite.query import Query

from app.core.appwrite_client import tables_db, database_id
from app.core.config import get_settings
from app.features.plant_pathology.constants import CLASS_NAMES

_settings = get_settings()

# ── Disease Profile Cache (populated during lifespan startup) ─────────────────
_DISEASE_PROFILES_CACHE: dict = {}


def load_disease_profiles_into_memory() -> None:
    """
    Fetches all disease profiles from Appwrite and caches them in memory.
    Called once during FastAPI lifespan startup.
    """
    global _DISEASE_PROFILES_CACHE

    table_id = _settings.appwrite_pathology_collection_id
    print("⏳ Initializing Appwrite Pathology cache in service...")
    cache: dict = {}
    limit, offset = 100, 0

    while True:
        try:
            response = tables_db.list_rows(
                database_id=database_id,
                table_id=table_id,
                queries=[Query.limit(limit), Query.offset(offset)],
            )
            rows = getattr(response, "rows", [])
            for row in rows:
                row_data  = getattr(row, "data", {})
                class_key = getattr(row, "$id", getattr(row, "id", None))
                if class_key:
                    cache[class_key] = row_data
            if len(rows) < limit:
                break
            offset += limit
        except Exception as e:
            print(f"Error fetching from Appwrite in Pathology service: {e}")
            break

    _DISEASE_PROFILES_CACHE = cache
    print(f"✅ PlantPathology Service Ready! Loaded {len(_DISEASE_PROFILES_CACHE)} disease profiles.")


# ── Model Loading (module-level singleton) ───────────────────────────────────
_device = torch.device("cpu")
_model  = models.mobilenet_v2(weights=None)
_model.classifier[1] = torch.nn.Sequential(
    torch.nn.Dropout(0.2),
    torch.nn.Linear(_model.last_channel, len(CLASS_NAMES)),
)

_MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "model_assets", "mobilenetv2_plant.pth"
)

if os.path.exists(_MODEL_PATH):
    try:
        _model.load_state_dict(torch.load(_MODEL_PATH, map_location=_device))
        _model.eval()
        print("✅ MobileNetV2 weights loaded successfully in service.")
    except Exception as e:
        print(f"⚠ Error loading model weights in service: {e}")
else:
    print(f"⚠ Model file not found at {_MODEL_PATH} in service. Predictions will fail.")

_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])


def _get_diagnosis_details(class_name: str) -> dict:
    """Retrieve diagnosis details from the in-memory cache."""
    profile = _DISEASE_PROFILES_CACHE.get(class_name)
    if profile:
        return {
            "common_name":      profile.get("common_name", "Unknown"),
            "scientific_name":  profile.get("scientific_name", "Unknown"),
            "symptoms":         profile.get("symptoms", "No details available."),
            "organic_control":  profile.get("organic_control", "N/A"),
            "chemical_control": profile.get("chemical_control", "N/A"),
            "severity":         profile.get("severity", "Unknown"),
        }
    return {
        "common_name":      "Unknown",
        "scientific_name":  "Unknown",
        "symptoms":         "No details available in the database.",
        "organic_control":  "N/A",
        "chemical_control": "N/A",
        "severity":         "Unknown",
    }


def _predict_leaf_disease_impl(file_bytes: bytes) -> dict:
    """
    Transforms bytes into a PIL image, executes inference using MobileNetV2,
    and returns prediction metrics paired with diagnosis guidance.
    """
    start_time = time.time()
    try:
        # Dynamically allocate model to CUDA if GPU is available (ZeroGPU context)
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _model.to(device)

        image = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        input_tensor = cast(torch.Tensor, _transform(image)).unsqueeze(0).to(device)

        with torch.no_grad():
            preds      = _model(input_tensor)
            probs      = torch.softmax(preds, dim=1)[0]
            index      = int(probs.argmax().item())
            confidence = probs[index].item()

        class_name = CLASS_NAMES[index]
        is_healthy = class_name.endswith("___healthy")
        diagnosis_details = _get_diagnosis_details(class_name)
        inference_time_ms = (time.time() - start_time) * 1000

        return {
            "prediction": {
                "class_name": class_name,
                "confidence": round(confidence, 4),
                "is_healthy": is_healthy,
            },
            "diagnosis": diagnosis_details,
            "inference_time_ms": round(inference_time_ms, 2),
        }
    except Exception as e:
        raise ValueError(f"Inference processing failed: {str(e)}")


try:
    import spaces  # type: ignore
    _has_spaces = True
except ImportError:
    spaces = None  # type: ignore
    _has_spaces = False

if _has_spaces and spaces is not None:
    @spaces.GPU
    def predict_leaf_disease(file_bytes: bytes) -> dict:
        return _predict_leaf_disease_impl(file_bytes)
else:
    def predict_leaf_disease(file_bytes: bytes) -> dict:
        return _predict_leaf_disease_impl(file_bytes)
