import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:

    model_name: str
    inference_mode: str

    image_size: int

    batch_size: int
    max_wait_ms: float

    device: str | None

    return_annotated_image: bool

    @classmethod
    def from_env(cls) -> "Settings":

        mode = os.getenv(
            "INFERENCE_MODE",
            "direct"
        ).lower()

        if mode not in {
            "direct",
            "adaptive_batching"
        }:
            raise ValueError(
                "INFERENCE_MODE debe ser "
                "'direct' o 'adaptive_batching'."
            )

        device = os.getenv(
            "YOLO_DEVICE",
            ""
        ).strip()

        return cls(
            model_name=os.getenv(
                "YOLO_MODEL",
                "yolo11n.pt"
            ),

            inference_mode=mode,

            image_size=int(
                os.getenv(
                    "IMAGE_SIZE",
                    "640"
                )
            ),

            batch_size=int(
                os.getenv(
                    "BATCH_SIZE",
                    "8"
                )
            ),

            max_wait_ms=float(
                os.getenv(
                    "MAX_WAIT_MS",
                    "10"
                )
            ),

            device=device or None,

            return_annotated_image=(
                os.getenv(
                    "RETURN_ANNOTATED_IMAGE",
                    "false"
                ).lower()
                == "true"
            )
        )