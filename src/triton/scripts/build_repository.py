from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import onnx


SCRIPT_DIR = Path(__file__).resolve().parent
TRITON_DIR = SCRIPT_DIR.parent

DEFAULT_ONNX = (
    TRITON_DIR
    / "artifacts"
    / "yolo11n.onnx"
)

DEFAULT_REPOSITORY = (
    TRITON_DIR
    / "model_repository"
)


def sha256_file(
    path: Path,
) -> str:

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def write_text(
    path: Path,
    content: str,
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        textwrap.dedent(
            content
        ).strip()
        + "\n",
        encoding="utf-8",
    )


def onnx_tensor_info(
    value_info,
) -> dict:

    tensor_type = (
        value_info
        .type
        .tensor_type
    )

    shape = []

    for dim in (
        tensor_type
        .shape
        .dim
    ):
        if dim.dim_value > 0:
            shape.append(
                int(dim.dim_value)
            )
        elif dim.dim_param:
            shape.append(
                dim.dim_param
            )
        else:
            shape.append(
                -1
            )

    return {
        "name": value_info.name,
        "dtype": (
            onnx.TensorProto
            .DataType
            .Name(
                tensor_type.elem_type
            )
        ),
        "shape": shape,
    }


def inspect_onnx(
    path: Path,
) -> tuple[dict, dict]:

    model = onnx.load(
        str(path)
    )

    onnx.checker.check_model(
        model
    )

    initializer_names = {
        initializer.name
        for initializer
        in model.graph.initializer
    }

    inputs = [
        item
        for item in model.graph.input
        if item.name
        not in initializer_names
    ]

    outputs = list(
        model.graph.output
    )

    if len(inputs) != 1:
        raise RuntimeError(
            "El ONNX debe tener "
            "exactamente 1 input."
        )

    if len(outputs) != 1:
        raise RuntimeError(
            "El ONNX debe tener "
            "exactamente 1 output."
        )

    input_info = onnx_tensor_info(
        inputs[0]
    )

    output_info = onnx_tensor_info(
        outputs[0]
    )

    if input_info["dtype"] != "FLOAT":
        raise RuntimeError(
            "Input ONNX debe ser FP32."
        )

    if output_info["dtype"] != "FLOAT":
        raise RuntimeError(
            "Output ONNX debe ser FP32."
        )

    if len(input_info["shape"]) != 4:
        raise RuntimeError(
            "Input ONNX debe ser "
            "[B,C,H,W]."
        )

    if len(output_info["shape"]) != 3:
        raise RuntimeError(
            "Output YOLO debe tener "
            "rango 3."
        )

    return (
        input_info,
        output_info,
    )


def preprocessing_model(
    image_size: int,
) -> str:

    template = r'''
import cv2
import numpy as np
import triton_python_backend_utils as pb_utils


IMAGE_SIZE = __IMAGE_SIZE__


def letterbox(image):
    height, width = image.shape[:2]

    scale = min(
        IMAGE_SIZE / height,
        IMAGE_SIZE / width,
    )

    new_width = int(
        round(width * scale)
    )

    new_height = int(
        round(height * scale)
    )

    if (
        width != new_width
        or
        height != new_height
    ):
        image = cv2.resize(
            image,
            (
                new_width,
                new_height,
            ),
            interpolation=cv2.INTER_LINEAR,
        )

    dw = IMAGE_SIZE - new_width
    dh = IMAGE_SIZE - new_height

    dw /= 2
    dh /= 2

    left = int(round(dw - 0.1))
    right = int(round(dw + 0.1))

    top = int(round(dh - 0.1))
    bottom = int(round(dh + 0.1))

    image = cv2.copyMakeBorder(
        image,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )

    image = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2RGB,
    )

    image = np.transpose(
        image,
        (2, 0, 1),
    )

    image = np.ascontiguousarray(
        image,
        dtype=np.float32,
    )

    image /= 255.0

    return image


class TritonPythonModel:

    def execute(
        self,
        requests,
    ):

        responses = []

        for request in requests:

            input_tensor = (
                pb_utils
                .get_input_tensor_by_name(
                    request,
                    "image_jpeg",
                )
            )

            input_array = (
                input_tensor
                .as_numpy()
            )

            processed = []

            for value in input_array.flat:

                if isinstance(
                    value,
                    np.ndarray,
                ):
                    value = value.tobytes()

                image_bytes = bytes(
                    value
                )

                encoded = np.frombuffer(
                    image_bytes,
                    dtype=np.uint8,
                )

                image = cv2.imdecode(
                    encoded,
                    cv2.IMREAD_COLOR,
                )

                if image is None:
                    raise pb_utils.TritonModelException(
                        "No fue posible "
                        "decodificar image_jpeg."
                    )

                processed.append(
                    letterbox(image)
                )

            batch = np.stack(
                processed,
                axis=0,
            ).astype(
                np.float32,
                copy=False,
            )

            output_tensor = (
                pb_utils.Tensor(
                    "images",
                    batch,
                )
            )

            responses.append(
                pb_utils.InferenceResponse(
                    output_tensors=[
                        output_tensor
                    ]
                )
            )

        return responses
'''

    return template.replace(
        "__IMAGE_SIZE__",
        str(image_size),
    )


def postprocessing_model(
    confidence: float,
    iou: float,
    max_detections: int,
) -> str:

    template = r'''
import numpy as np
import triton_python_backend_utils as pb_utils


CONFIDENCE_THRESHOLD = __CONFIDENCE__
IOU_THRESHOLD = __IOU__
MAX_DETECTIONS = __MAX_DETECTIONS__


def xywh_to_xyxy(
    boxes,
):
    result = np.empty_like(
        boxes,
        dtype=np.float32,
    )

    result[:, 0] = (
        boxes[:, 0]
        - boxes[:, 2] / 2
    )

    result[:, 1] = (
        boxes[:, 1]
        - boxes[:, 3] / 2
    )

    result[:, 2] = (
        boxes[:, 0]
        + boxes[:, 2] / 2
    )

    result[:, 3] = (
        boxes[:, 1]
        + boxes[:, 3] / 2
    )

    return result


def box_iou(
    box,
    boxes,
):
    x1 = np.maximum(
        box[0],
        boxes[:, 0],
    )

    y1 = np.maximum(
        box[1],
        boxes[:, 1],
    )

    x2 = np.minimum(
        box[2],
        boxes[:, 2],
    )

    y2 = np.minimum(
        box[3],
        boxes[:, 3],
    )

    intersection = (
        np.maximum(
            0.0,
            x2 - x1,
        )
        *
        np.maximum(
            0.0,
            y2 - y1,
        )
    )

    box_area = (
        max(
            0.0,
            box[2] - box[0],
        )
        *
        max(
            0.0,
            box[3] - box[1],
        )
    )

    boxes_area = (
        np.maximum(
            0.0,
            boxes[:, 2]
            - boxes[:, 0],
        )
        *
        np.maximum(
            0.0,
            boxes[:, 3]
            - boxes[:, 1],
        )
    )

    union = (
        box_area
        + boxes_area
        - intersection
    )

    return intersection / np.maximum(
        union,
        1e-7,
    )


def nms(
    boxes,
    scores,
):
    if len(boxes) == 0:
        return []

    order = np.argsort(
        scores
    )[::-1]

    keep = []

    while (
        order.size > 0
        and
        len(keep) < MAX_DETECTIONS
    ):

        current = int(
            order[0]
        )

        keep.append(
            current
        )

        if order.size == 1:
            break

        remaining = (
            order[1:]
        )

        ious = box_iou(
            boxes[current],
            boxes[remaining],
        )

        order = remaining[
            ious <= IOU_THRESHOLD
        ]

    return keep


def process_prediction(
    prediction,
):
    # YOLO normalmente entrega
    # [channels, predictions].
    if (
        prediction.shape[0]
        < prediction.shape[1]
    ):
        prediction = (
            prediction.T
        )

    if prediction.shape[1] < 5:
        raise pb_utils.TritonModelException(
            "Output YOLO inesperado: "
            + str(prediction.shape)
        )

    boxes_xywh = (
        prediction[:, :4]
    )

    class_scores = (
        prediction[:, 4:]
    )

    class_ids = np.argmax(
        class_scores,
        axis=1,
    )

    confidences = np.max(
        class_scores,
        axis=1,
    )

    mask = (
        confidences
        >= CONFIDENCE_THRESHOLD
    )

    boxes_xywh = (
        boxes_xywh[mask]
    )

    class_ids = (
        class_ids[mask]
    )

    confidences = (
        confidences[mask]
    )

    output = np.full(
        (
            MAX_DETECTIONS,
            6,
        ),
        -1.0,
        dtype=np.float32,
    )

    if boxes_xywh.size == 0:
        return output

    boxes = xywh_to_xyxy(
        boxes_xywh
    )

    selected = []

    for class_id in np.unique(
        class_ids
    ):

        indices = np.where(
            class_ids == class_id
        )[0]

        class_keep = nms(
            boxes[indices],
            confidences[indices],
        )

        selected.extend(
            indices[class_keep]
            .tolist()
        )

    if not selected:
        return output

    selected = np.array(
        selected,
        dtype=np.int64,
    )

    selected = selected[
        np.argsort(
            confidences[selected]
        )[::-1]
    ]

    selected = selected[
        :MAX_DETECTIONS
    ]

    count = len(selected)

    output[
        :count,
        0:4,
    ] = boxes[selected]

    output[
        :count,
        4,
    ] = confidences[selected]

    output[
        :count,
        5,
    ] = class_ids[selected].astype(
        np.float32
    )

    return output


class TritonPythonModel:

    def execute(
        self,
        requests,
    ):

        responses = []

        for request in requests:

            input_tensor = (
                pb_utils
                .get_input_tensor_by_name(
                    request,
                    "raw_output",
                )
            )

            raw = (
                input_tensor
                .as_numpy()
            )

            if raw.ndim != 3:
                raise pb_utils.TritonModelException(
                    "raw_output debe tener "
                    "forma [B,C,N]. "
                    "Recibido: "
                    + str(raw.shape)
                )

            processed = [
                process_prediction(
                    raw[index]
                )
                for index
                in range(raw.shape[0])
            ]

            batch = np.stack(
                processed,
                axis=0,
            )

            output_tensor = (
                pb_utils.Tensor(
                    "output0",
                    batch,
                )
            )

            responses.append(
                pb_utils.InferenceResponse(
                    output_tensors=[
                        output_tensor
                    ]
                )
            )

        return responses
'''

    return (
        template
        .replace(
            "__CONFIDENCE__",
            repr(confidence),
        )
        .replace(
            "__IOU__",
            repr(iou),
        )
        .replace(
            "__MAX_DETECTIONS__",
            str(max_detections),
        )
    )


def parse_args():

    parser = argparse.ArgumentParser(
        description=(
            "Construye un model_repository "
            "reproducible para Triton."
        )
    )

    parser.add_argument(
        "--onnx",
        type=Path,
        default=DEFAULT_ONNX,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REPOSITORY,
    )

    parser.add_argument(
        "--profile",
        choices=[
            "baseline",
            "dynamic",
        ],
        default="baseline",
    )

    parser.add_argument(
        "--device",
        choices=[
            "cpu",
            "gpu",
        ],
        default="cpu",
    )

    parser.add_argument(
        "--image-size",
        type=int,
        default=640,
    )

    parser.add_argument(
        "--max-batch-size",
        type=int,
        default=8,
    )

    parser.add_argument(
        "--preferred-batch-sizes",
        type=str,
        default="4,8",
    )

    parser.add_argument(
        "--max-queue-delay-us",
        type=int,
        default=10000,
    )

    parser.add_argument(
        "--confidence",
        type=float,
        default=0.25,
    )

    parser.add_argument(
        "--iou",
        type=float,
        default=0.50,
    )

    parser.add_argument(
        "--max-detections",
        type=int,
        default=300,
    )

    return parser.parse_args()


def main():

    args = parse_args()

    onnx_path = (
        args.onnx
        .resolve()
    )

    repository = (
        args.output
        .resolve()
    )

    if not onnx_path.exists():
        raise FileNotFoundError(
            f"No existe ONNX: {onnx_path}"
        )

    preferred_batches = [
        int(value.strip())
        for value
        in args.preferred_batch_sizes.split(",")
        if value.strip()
    ]

    if any(
        value <= 0
        or
        value > args.max_batch_size
        for value
        in preferred_batches
    ):
        raise ValueError(
            "preferred_batch_sizes "
            "deben estar entre 1 y "
            "max_batch_size."
        )

    input_info, output_info = (
        inspect_onnx(
            onnx_path
        )
    )

    onnx_input_name = (
        input_info["name"]
    )

    onnx_output_name = (
        output_info["name"]
    )

    if repository.exists():
        shutil.rmtree(
            repository
        )

    repository.mkdir(
        parents=True,
        exist_ok=True,
    )

    if args.profile == "baseline":
        inference_model_name = (
            "yolov11_base"
        )
    else:
        inference_model_name = (
            "yolov11_batch"
        )

    instance_kind = (
        "KIND_GPU"
        if args.device == "gpu"
        else "KIND_CPU"
    )

    # --------------------------------------------------------
    # PREPROCESSING
    # --------------------------------------------------------

    preprocessing_dir = (
        repository
        / "preprocessing"
    )

    preprocessing_version = (
        preprocessing_dir
        / "1"
    )

    preprocessing_version.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_text(
        preprocessing_dir
        / "config.pbtxt",
        f'''
        name: "preprocessing"

        backend: "python"

        max_batch_size: {args.max_batch_size}

        input [
          {{
            name: "image_jpeg"
            data_type: TYPE_STRING
            dims: [ 1 ]
          }}
        ]

        output [
          {{
            name: "images"
            data_type: TYPE_FP32
            dims: [
              3,
              {args.image_size},
              {args.image_size}
            ]
          }}
        ]

        instance_group [
          {{
            count: 1
            kind: KIND_CPU
          }}
        ]
        ''',
    )

    write_text(
        preprocessing_version
        / "model.py",
        preprocessing_model(
            args.image_size
        ),
    )

    # --------------------------------------------------------
    # ONNX MODEL
    # --------------------------------------------------------

    inference_dir = (
        repository
        / inference_model_name
    )

    inference_version = (
        inference_dir
        / "1"
    )

    inference_version.mkdir(
        parents=True,
        exist_ok=True,
    )

    shutil.copy2(
        onnx_path,
        inference_version
        / "model.onnx",
    )

    dynamic_section = ""

    if args.profile == "dynamic":

        preferred_text = ", ".join(
            str(value)
            for value
            in preferred_batches
        )

        dynamic_section = f'''
        dynamic_batching {{
          preferred_batch_size: [
            {preferred_text}
          ]
          max_queue_delay_microseconds:
            {args.max_queue_delay_us}
        }}
        '''

    write_text(
        inference_dir
        / "config.pbtxt",
        f'''
        name: "{inference_model_name}"

        platform: "onnxruntime_onnx"

        max_batch_size: {args.max_batch_size}

        input [
          {{
            name: "{onnx_input_name}"
            data_type: TYPE_FP32
            dims: [
              3,
              {args.image_size},
              {args.image_size}
            ]
          }}
        ]

        output [
        {{
            name: "{onnx_output_name}"
            data_type: TYPE_FP32
            dims: [ 84, -1 ]
        }}
        ]

        instance_group [
          {{
            count: 1
            kind: {instance_kind}
          }}
        ]

        {dynamic_section}
        ''',
    )

    # --------------------------------------------------------
    # POSTPROCESSING
    # --------------------------------------------------------

    postprocessing_dir = (
        repository
        / "postprocessing"
    )

    postprocessing_version = (
        postprocessing_dir
        / "1"
    )

    postprocessing_version.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_text(
        postprocessing_dir
        / "config.pbtxt",
        f'''
        name: "postprocessing"

        backend: "python"

        max_batch_size: {args.max_batch_size}

        input [
        {{
            name: "raw_output"
            data_type: TYPE_FP32
            dims: [ 84, -1 ]
        }}
        ]

        output [
          {{
            name: "output0"
            data_type: TYPE_FP32
            dims: [
              {args.max_detections},
              6
            ]
          }}
        ]

        instance_group [
          {{
            count: 1
            kind: KIND_CPU
          }}
        ]
        ''',
    )

    write_text(
        postprocessing_version
        / "model.py",
        postprocessing_model(
            confidence=args.confidence,
            iou=args.iou,
            max_detections=(
                args.max_detections
            ),
        ),
    )

    # --------------------------------------------------------
    # ENSEMBLE
    # --------------------------------------------------------

    ensemble_dir = (
        repository
        / "ensemble_model"
    )

    (
        ensemble_dir
        / "1"
    ).mkdir(
        parents=True,
        exist_ok=True,
    )

    write_text(
        ensemble_dir
        / "config.pbtxt",
        f'''
        name: "ensemble_model"

        platform: "ensemble"

        max_batch_size: {args.max_batch_size}

        input [
          {{
            name: "image_jpeg"
            data_type: TYPE_STRING
            dims: [ 1 ]
          }}
        ]

        output [
          {{
            name: "output0"
            data_type: TYPE_FP32
            dims: [
              {args.max_detections},
              6
            ]
          }}
        ]

        ensemble_scheduling {{
          step [
            {{
              model_name: "preprocessing"
              model_version: 1

              input_map {{
                key: "image_jpeg"
                value: "image_jpeg"
              }}

              output_map {{
                key: "images"
                value: "PREPROCESSED"
              }}
            }},

            {{
              model_name: "{inference_model_name}"
              model_version: 1

              input_map {{
                key: "{onnx_input_name}"
                value: "PREPROCESSED"
              }}

              output_map {{
                key: "{onnx_output_name}"
                value: "RAW_OUTPUT"
              }}
            }},

            {{
              model_name: "postprocessing"
              model_version: 1

              input_map {{
                key: "raw_output"
                value: "RAW_OUTPUT"
              }}

              output_map {{
                key: "output0"
                value: "output0"
              }}
            }}
          ]
        }}
        ''',
    )

    manifest = {
        "generated_at_utc": (
            datetime.now(
                timezone.utc
            ).isoformat()
        ),
        "profile": args.profile,
        "device": args.device,
        "image_size": (
            args.image_size
        ),
        "max_batch_size": (
            args.max_batch_size
        ),
        "preferred_batch_sizes": (
            preferred_batches
        ),
        "max_queue_delay_us": (
            args.max_queue_delay_us
        ),
        "confidence": (
            args.confidence
        ),
        "iou": args.iou,
        "max_detections": (
            args.max_detections
        ),
        "onnx": {
            "source": str(
                onnx_path
            ),
            "sha256": (
                sha256_file(
                    onnx_path
                )
            ),
            "input": input_info,
            "output": output_info,
        },
        "models": {
            "preprocessing": (
                "preprocessing"
            ),
            "inference": (
                inference_model_name
            ),
            "postprocessing": (
                "postprocessing"
            ),
            "ensemble": (
                "ensemble_model"
            ),
        },
    }

    manifest_path = (
        TRITON_DIR
        / "model_repository_manifest.json"
    )

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print(
        "MODEL REPOSITORY GENERADO"
    )
    print(
        f"Profile: {args.profile}"
    )
    print(
        f"Device: {args.device}"
    )
    print(
        "Inference model: "
        f"{inference_model_name}"
    )
    print(
        f"Repository: {repository}"
    )
    print(
        f"Manifest: {manifest_path}"
    )


if __name__ == "__main__":
    main()