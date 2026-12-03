import logging
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from locust import (
    HttpUser,
    User,
    constant,
    events,
    task,
)

from clients.fastapi_client import (
    FastApiClient,
)

from clients.triton_client import (
    TritonClient,
)


logger = logging.getLogger(
    "benchmark-locust"
)


# ============================================================
# CONFIGURACION
# ============================================================


TARGET_URL = os.environ[
    "TARGET_URL"
].rstrip("/")


RUNTIME = os.getenv(
    "RUNTIME",
    "fastapi",
).lower()


PROTOCOL = os.getenv(
    "PROTOCOL",
    "http",
).lower()


MODEL = os.getenv(
    "MODEL",
    "yolo11n",
)


IMAGE_SIZE = int(
    os.getenv(
        "IMAGE_SIZE",
        "640",
    )
)


DATASET = os.getenv(
    "DATASET",
    "functional-test",
)


TARGET_FPS = float(
    os.getenv(
        "TARGET_FPS",
        "0",
    )
)


SAVE_EVERY = int(
    os.getenv(
        "SAVE_EVERY",
        "0",
    )
)

TRITON_MODEL_NAME = os.getenv(
    "TRITON_MODEL_NAME",
    "ensemble_model",
)


TRITON_MODEL_VERSION = os.getenv(
    "TRITON_MODEL_VERSION",
    "1",
)


TRITON_INPUT_NAME = os.getenv(
    "TRITON_INPUT_NAME",
    "image_jpeg",
)


TRITON_OUTPUT_NAME = os.getenv(
    "TRITON_OUTPUT_NAME",
    "output0",
)


TRITON_TIMEOUT_SECONDS = float(
    os.getenv(
        "TRITON_TIMEOUT_SECONDS",
        "30",
    )
)


# ============================================================
# VALIDACION DE CONFIGURACION
# ============================================================


if RUNTIME not in {
    "fastapi",
    "triton",
}:
    raise ValueError(
        "RUNTIME debe ser fastapi o triton."
    )


if PROTOCOL not in {
    "http",
    "https",
    "grpc",
    "grpcs",
}:
    raise ValueError(
        "PROTOCOL debe ser "
        "http, https, grpc o grpcs."
    )

if (
    RUNTIME == "fastapi"
    and
    PROTOCOL not in {
        "http",
        "https",
    }
):
    raise ValueError(
        "FastAPI solo soporta "
        "HTTP/HTTPS en esta metodologia."
    )


target_scheme = (
    urlparse(TARGET_URL)
    .scheme
    .lower()
)


if target_scheme != PROTOCOL:
    raise ValueError(
        "PROTOCOL no coincide con "
        f"TARGET_URL: {TARGET_URL}"
    )


if IMAGE_SIZE <= 0:
    raise ValueError(
        "IMAGE_SIZE debe ser mayor que cero."
    )


if TARGET_FPS < 0:
    raise ValueError(
        "TARGET_FPS no puede ser negativo."
    )


if SAVE_EVERY < 0:
    raise ValueError(
        "SAVE_EVERY no puede ser negativo."
    )


# En A1.1 trabajamos solo en closed-loop.
#
# No implementamos TARGET_FPS todavia porque debemos
# definir si representa throughput global o por usuario.
# Permitirlo sin esa definicion introduciria ambiguedad
# experimental.

if TARGET_FPS != 0:
    raise ValueError(
        "A1.1 solo soporta TARGET_FPS=0. "
        "El control de tasa se implementara "
        "despues con semantica global explicita."
    )


# Guardar evidencias durante una medicion modifica CPU,
# disco y latencia. En benchmark debe permanecer apagado.

if SAVE_EVERY != 0:
    raise ValueError(
        "A1.1 requiere SAVE_EVERY=0. "
        "La evidencia se tratara como modo "
        "funcional separado del benchmark."
    )


# ============================================================
# DATASET
# ============================================================


@dataclass(frozen=True)
class Frame:
    filename: str
    image_bytes: bytes
    content_type: str


LOCUST_DIR = Path(
    __file__
).resolve().parent


BENCHMARK_DIR = (
    LOCUST_DIR.parent
)


DATASET_DIR = (
    BENCHMARK_DIR
    / "datasets"
    / DATASET
)


SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
}


def load_dataset(
    dataset_dir: Path,
) -> list[Frame]:

    if not dataset_dir.exists():
        raise FileNotFoundError(
            "Dataset no encontrado: "
            f"{dataset_dir}"
        )

    files = sorted(
        path
        for path in dataset_dir.iterdir()
        if (
            path.is_file()
            and
            path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        )
    )

    if not files:
        raise RuntimeError(
            "El dataset no contiene "
            "imagenes compatibles: "
            f"{dataset_dir}"
        )

    frames = []

    for path in files:

        content_type = (
            mimetypes.guess_type(
                path.name
            )[0]
            or "application/octet-stream"
        )

        frames.append(
            Frame(
                filename=path.name,
                image_bytes=path.read_bytes(),
                content_type=content_type,
            )
        )

    return frames


FRAMES = load_dataset(
    DATASET_DIR
)


logger.info(
    "Dataset cargado. "
    "dataset=%s frames=%s path=%s",
    DATASET,
    len(FRAMES),
    DATASET_DIR,
)


# ============================================================
# EVENTOS
# ============================================================


@events.test_start.add_listener
def on_test_start(
    environment,
    **kwargs,
):
    logger.info(
        "Inicio benchmark. "
        "target=%s runtime=%s protocol=%s "
        "model=%s image_size=%s dataset=%s "
        "frames=%s",
        TARGET_URL,
        RUNTIME,
        PROTOCOL,
        MODEL,
        IMAGE_SIZE,
        DATASET,
        len(FRAMES),
    )

    if RUNTIME == "triton":
        logger.info(
            "Triton config. "
            "model_name=%s "
            "model_version=%s "
            "input=%s "
            "output=%s",
            TRITON_MODEL_NAME,
            TRITON_MODEL_VERSION,
            TRITON_INPUT_NAME,
            TRITON_OUTPUT_NAME,
        )


@events.test_stop.add_listener
def on_test_stop(
    environment,
    **kwargs,
):
    logger.info(
        "Benchmark finalizado."
    )


# ============================================================
# USUARIO LOCUST
# ============================================================

class FrameSequence:
    def initialize_frame_sequence(
        self,
    ) -> None:
        self.frame_index = 0

    def next_frame(
        self,
    ) -> Frame:

        frame = FRAMES[
            self.frame_index
        ]

        self.frame_index = (
            self.frame_index + 1
        ) % len(FRAMES)

        return frame

if RUNTIME == "fastapi":

    class UniversalInferenceUser(
        FrameSequence,
        HttpUser,
    ):
        host = TARGET_URL

        wait_time = constant(0)

        def on_start(
            self,
        ):
            self.initialize_frame_sequence()

            self.inference_client = (
                FastApiClient(
                    http_client=self.client,
                    expect_annotated_image=False,
                )
            )

        @task
        def infer(
            self,
        ):
            frame = self.next_frame()

            self.inference_client.infer(
                filename=frame.filename,
                image_bytes=frame.image_bytes,
                content_type=(
                    frame.content_type
                ),
            )

elif RUNTIME == "triton":

    class UniversalInferenceUser(
        FrameSequence,
        User,
    ):
        wait_time = constant(0)

        def on_start(
            self,
        ):
            self.initialize_frame_sequence()

            self.inference_client = (
                TritonClient(
                    target_url=TARGET_URL,
                    protocol=PROTOCOL,
                    model_name=(
                        TRITON_MODEL_NAME
                    ),
                    model_version=(
                        TRITON_MODEL_VERSION
                    ),
                    input_name=(
                        TRITON_INPUT_NAME
                    ),
                    output_name=(
                        TRITON_OUTPUT_NAME
                    ),
                    request_event=(
                        self.environment
                        .events
                        .request
                    ),
                    timeout_seconds=(
                        TRITON_TIMEOUT_SECONDS
                    ),
                )
            )

        def on_stop(
            self,
        ):
            self.inference_client.close()

        @task
        def infer(
            self,
        ):
            frame = self.next_frame()

            self.inference_client.infer(
                image_bytes=(
                    frame.image_bytes
                )
            )