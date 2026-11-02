import cv2
import numpy as np

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
)

from app.application.prediction_service import (
    PredictionService
)


router = APIRouter()


def get_prediction_service(
    request: Request
) -> PredictionService:

    return (
        request.app.state
        .prediction_service
    )


@router.get("/health")
async def health(
    request: Request
):

    settings = request.app.state.settings

    return {
        "status": "healthy",
        "runtime": "fastapi",
        "model": settings.model_name,
        "mode": settings.inference_mode,
        "image_size": settings.image_size,
    }


@router.post("/predict")
async def predict(

    file: UploadFile = File(...),

    service: PredictionService = Depends(
        get_prediction_service
    )
):

    raw = await file.read()

    image_array = np.frombuffer(
        raw,
        dtype=np.uint8
    )

    image = cv2.imdecode(
        image_array,
        cv2.IMREAD_COLOR
    )

    if image is None:

        raise HTTPException(
            status_code=400,
            detail="Imagen inválida."
        )

    return await service.execute_prediction(
        image
    )