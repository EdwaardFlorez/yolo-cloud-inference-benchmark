import time
import uuid

import numpy as np

from app.domain.entities import PredictionResult
from app.domain.ports import ObjectDetectionModel


class PredictionService:
    def __init__(
        self,
        model: ObjectDetectionModel,
    ):
        self.model = model

    async def execute_prediction(
        self,
        image: np.ndarray,
    ) -> PredictionResult:

        request_started = time.perf_counter()

        request_id = str(uuid.uuid4())

        model_output = await self.model.predict(
            image
        )

        total_time_ms = (
            time.perf_counter()
            - request_started
        ) * 1000.0

        return PredictionResult(
            request_id=request_id,
            inference_time_ms=round(
                model_output.inference_time_ms,
                3,
            ),
            total_time_ms=round(
                total_time_ms,
                3,
            ),
            objects_detected=(
                model_output.class_names
            ),
            count=len(
                model_output.class_ids
            ),
            annotated_image_base64=(
                model_output.annotated_image_base64
            ),
        )