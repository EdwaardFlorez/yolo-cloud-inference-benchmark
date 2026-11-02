from typing import Protocol, Sequence

import numpy as np

from app.domain.entities import InferenceOutput


class ObjectDetectionModel(Protocol):

    async def predict(
        self,
        image: np.ndarray
    ) -> InferenceOutput:
        ...


class BatchObjectDetectionModel(
    ObjectDetectionModel,
    Protocol
):

    async def predict_batch(
        self,
        images: Sequence[np.ndarray]
    ) -> list[InferenceOutput]:
        ...