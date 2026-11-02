import os
import random

from locust import (
    User,
    task,
    constant,
    events
)

from clients.fastapi_client import (
    FastApiClient
)


TARGET_URL = os.environ["TARGET_URL"]

RUNTIME = os.getenv(
    "RUNTIME",
    "fastapi"
).lower()

PROTOCOL = os.getenv(
    "PROTOCOL",
    "http"
).lower()

MODEL = os.getenv(
    "MODEL",
    "yolo11n"
)

IMAGE_SIZE = int(
    os.getenv(
        "IMAGE_SIZE",
        "640"
    )
)

DATASET = os.getenv(
    "DATASET",
    "std"
)