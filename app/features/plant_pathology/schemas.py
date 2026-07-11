"""
app/features/plant_pathology/schemas.py
──────────────────────────────────────────
Pydantic response models for the Plant Pathology (Disease Classification) API.
"""

from pydantic import BaseModel, Field


class PredictionData(BaseModel):
    class_name: str = Field(..., examples=["Tomato___Tomato_Yellow_Leaf_Curl_Virus"])
    confidence: float = Field(..., examples=[0.9854])
    is_healthy: bool = Field(..., examples=[False])


class DiagnosisData(BaseModel):
    common_name: str = Field(..., examples=["Tomato Yellow Leaf Curl Virus"])
    scientific_name: str = Field(..., examples=["Begomovirus genus"])
    symptoms: str = Field(..., examples=["Severe stunting, yellow leaf margins, and upward leaf rolling."])
    organic_control: str = Field(..., examples=["Introduce predatory insects, apply neem oil."])
    chemical_control: str = Field(..., examples=["Systemic insecticides targeting whiteflies."])
    severity: str = Field(..., examples=["High"])


class PathologyResponseData(BaseModel):
    prediction: PredictionData
    diagnosis: DiagnosisData
    inference_time_ms: float = Field(..., examples=[320.5])
