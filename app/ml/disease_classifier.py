"""
app/ml/disease_classifier.py
────────────────────────────
Machine learning inference handler.
Encapsulates lazy model loading and CPU prediction logic for MobileNetV2.
"""

import io
import os
import logging
from typing import Dict, Any, cast

import torch
from PIL import Image
from torchvision import models, transforms

from app.core.config import get_settings
from app.core.constants import CLASS_NAMES

logger = logging.getLogger("api_gateway")


class DiseaseClassifier:
    """
    MobileNetV2 image classification engine for leaf diseases.
    Encapsulates weights loading, preprocessing transformations, and predictions.
    """
    def __init__(self):
        self._model = None
        self._device = torch.device("cpu")
        self._transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def load_model(self) -> None:
        """
        Loads the PyTorch state dict. Supports safe lazy-loading.
        """
        if self._model is not None:
            return

        settings = get_settings()
        model_path = settings.model_path

        logger.info("Instantiating MobileNetV2 model architecture for pathology...")
        model = models.mobilenet_v2(weights=None)
        model.classifier[1] = torch.nn.Sequential(
            torch.nn.Dropout(0.2),
            torch.nn.Linear(model.last_channel, len(CLASS_NAMES)),
        )

        if not model_path:
            logger.warning("MODEL_PATH settings variable not found. Classifier cannot start.")
            return

        if not os.path.exists(model_path):
            logger.warning(f"Model weight binary not found at path: {model_path}")
            return

        try:
            model.load_state_dict(torch.load(model_path, map_location=self._device))
            model.eval()
            self._model = model
            logger.info("MobileNetV2 disease classifier weights loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load pathology model weights from disk: {e}")

    def predict(self, file_bytes: bytes) -> Dict[str, Any]:
        """
        Transforms raw bytes into input tensor and executes CPU inference.
        """
        if self._model is None:
            self.load_model()
            if self._model is None:
                raise ValueError("Model is not initialized and weights are missing.")

        try:
            image = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            input_tensor = cast(torch.Tensor, self._transform(image)).unsqueeze(0).to(self._device)

            with torch.no_grad():
                preds = self._model(input_tensor)
                probs = torch.softmax(preds, dim=1)[0]
                index = int(probs.argmax().item())
                confidence = probs[index].item()

            class_name = CLASS_NAMES[index]
            is_healthy = class_name.endswith("___healthy")

            logger.info(f"Model Inference complete: Class={class_name}, Confidence={confidence:.4f}")
            return {
                "class_name": class_name,
                "confidence": round(confidence, 4),
                "is_healthy": is_healthy,
            }
        except Exception as e:
            logger.error(f"Image preprocessing or model inference failed: {e}")
            raise ValueError(f"Inference processing failed: {str(e)}")


# Singleton ML Instance
disease_classifier = DiseaseClassifier()
