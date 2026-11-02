from dataclasses import dataclass


@dataclass
class InferenceOutput:

    class_ids: list[int]

    class_names: list[str]

    inference_time_ms: float

    annotated_image_base64: str | None = None


@dataclass
class PredictionResult:

    request_id: str

    inference_time_ms: float

    total_time_ms: float

    objects_detected: list[str]

    count: int

    annotated_image_base64: str | None = None