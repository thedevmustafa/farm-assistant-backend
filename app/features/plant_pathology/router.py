"""
app/features/plant_pathology/router.py
────────────────────────────────────────
FastAPI router for the Plant Pathology (Leaf Disease Classification) API.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.core.schemas import StandardResponse
from app.features.plant_pathology.schemas import PathologyResponseData
from app.features.plant_pathology.service import predict_leaf_disease

router = APIRouter(tags=["Plant Pathology"])


@router.post(
    "/v1/predict",
    response_model=StandardResponse[PathologyResponseData],
    summary="Predict Disease from Leaf Image",
)
async def predict(
    file: UploadFile = File(..., description="Plant leaf image file to analyse"),
):
    """
    Classifies a plant leaf image using MobileNetV2 and returns a full
    diagnosis including symptoms, severity, and treatment options.
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    try:
        contents = await file.read()
        result = predict_leaf_disease(contents)
        
        data = PathologyResponseData(
            prediction=result["prediction"],
            diagnosis=result["diagnosis"],
            inference_time_ms=result["inference_time_ms"],
        )

        return StandardResponse(
            success=True,
            message="Disease prediction completed successfully.",
            data=data,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction error: {str(e)}")
