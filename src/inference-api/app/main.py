import logging

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import Settings

from app.adapters.yolo_adapter import (
    YoloV11Adapter
)

from app.application.batch_manager import (
    BatchInferenceManager
)

from app.application.prediction_service import (
    PredictionService
)

from app.adapters.api.controller import (
    router
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s "
        "%(levelname)s "
        "%(name)s "
        "%(message)s"
    ),
)

logger = logging.getLogger(
    "yolo-api"
)


@asynccontextmanager
async def lifespan(
    app: FastAPI
):

    settings = (
        Settings.from_env()
    )

    logger.info(
        "Cargando modelo %s",
        settings.model_name
    )

    adapter = YoloV11Adapter(

        model_name=settings.model_name,

        image_size=settings.image_size,

        device=settings.device,

        return_annotated_image=(
            settings.return_annotated_image
        ),
    )

    batch_manager = None

    if (
        settings.inference_mode
        == "adaptive_batching"
    ):

        batch_manager = (
            BatchInferenceManager(

                model=adapter,

                max_batch_size=(
                    settings.batch_size
                ),

                max_wait_ms=(
                    settings.max_wait_ms
                ),
            )
        )

        await batch_manager.start()

        engine = batch_manager

    else:

        engine = adapter

    app.state.settings = settings

    app.state.prediction_service = (
        PredictionService(
            model=engine
        )
    )

    logger.info(
        "API lista. mode=%s",
        settings.inference_mode
    )

    yield

    if batch_manager:
        await batch_manager.stop()


app = FastAPI(

    title="YOLO Cloud Inference Benchmark API",

    version="2.0.0",

    lifespan=lifespan,
)

app.include_router(router)