import asyncio
import base64
import logging
from collections.abc import Sequence

import cv2
import numpy as np
from ultralytics import YOLO

from app.domain.entities import InferenceOutput


logger = logging.getLogger("yolo-adapter")


class YoloV11Adapter:
    def __init__(
        self,
        model_name: str,
        image_size: int = 640,
        device: str | None = None,
        return_annotated_image: bool = False,
    ):
        self.model_name = model_name
        self.image_size = image_size
        self.device = device
        self.return_annotated_image = (
            return_annotated_image
        )

        # Fijados explícitamente para evitar
        # depender de defaults implícitos.
        self.confidence = 0.25
        self.iou = 0.50

        # Evita inferencias simultáneas sobre
        # la misma instancia del modelo.
        self._inference_lock = asyncio.Lock()

        logger.info(
            "Cargando modelo YOLO: %s",
            self.model_name,
        )

        self.model = YOLO(
            self.model_name
        )

        self._warm_up()

    def _predict_sync(
        self,
        images,
    ):
        predict_args = {
            "source": images,
            "imgsz": self.image_size,
            "conf": self.confidence,
            "iou": self.iou,
            "rect": False,
            "verbose": False,
        }

        if self.device:
            predict_args["device"] = (
                self.device
            )

        return self.model.predict(
            **predict_args
        )

    def _warm_up(
        self,
    ) -> None:
        logger.info(
            "Ejecutando warm-up inicial "
            "del modelo. image_size=%s",
            self.image_size,
        )

        dummy_image = np.zeros(
            (
                self.image_size,
                self.image_size,
                3,
            ),
            dtype=np.uint8,
        )

        self._predict_sync(
            dummy_image
        )

        logger.info(
            "Warm-up inicial completado."
        )

    async def predict(
        self,
        image: np.ndarray,
    ) -> InferenceOutput:

        async with self._inference_lock:

            results = await asyncio.to_thread(
                self._predict_sync,
                image,
            )

        return self._to_output(
            results[0]
        )

    async def predict_batch(
        self,
        images: Sequence[np.ndarray],
    ) -> list[InferenceOutput]:

        if not images:
            return []

        async with self._inference_lock:

            results = await asyncio.to_thread(
                self._predict_sync,
                list(images),
            )

        return [
            self._to_output(result)
            for result in results
        ]

    def _to_output(
        self,
        result,
    ) -> InferenceOutput:

        if result.boxes is None:
            class_ids = []
        else:
             class_ids = (
                result.boxes.cls
                .detach()
                .cpu()
                .int()
                .tolist()
            )

        class_names = [
            result.names[class_id]
            for class_id in class_ids
        ]

        inference_time_ms = float(
            result.speed.get(
                "inference",
                0.0,
            )
        )

        annotated_image_base64 = None

        if self.return_annotated_image:

            annotated_frame = (
                result.plot()
            )

            success, buffer = cv2.imencode(
                ".jpg",
                annotated_frame,
            )

            if not success:
                raise RuntimeError(
                    "No fue posible codificar "
                    "la imagen anotada."
                )

            annotated_image_base64 = (
                base64.b64encode(
                    buffer
                ).decode("utf-8")
            )

        return InferenceOutput(
            class_ids=class_ids,
            class_names=class_names,
            inference_time_ms=(
                inference_time_ms
            ),
            annotated_image_base64=(
                annotated_image_base64
            ),
        )