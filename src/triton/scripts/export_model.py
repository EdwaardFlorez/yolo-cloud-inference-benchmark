from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
from datetime import datetime, timezone
from pathlib import Path

import onnx
import torch
import ultralytics
from ultralytics import YOLO


SCRIPT_DIR = Path(__file__).resolve().parent
TRITON_DIR = SCRIPT_DIR.parent
REPO_ROOT = TRITON_DIR.parent.parent

DEFAULT_WEIGHTS = (
    REPO_ROOT
    / "src"
    / "inference-api"
    / "yolo11n.pt"
)

DEFAULT_OUTPUT_DIR = (
    TRITON_DIR
    / "artifacts"
)


def sha256_file(
    path: Path,
) -> str:

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def value_info_shape(
    value_info,
) -> list[int | str]:

    shape = []

    for dim in (
        value_info
        .type
        .tensor_type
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
                "dynamic"
            )

    return shape


def describe_tensor(
    value_info,
) -> dict:

    tensor_type = (
        value_info
        .type
        .tensor_type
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
        "shape": value_info_shape(
            value_info
        ),
    }


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Exporta YOLO11n a ONNX "
            "para NVIDIA Triton."
        )
    )

    parser.add_argument(
        "--weights",
        type=Path,
        default=DEFAULT_WEIGHTS,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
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
        "--opset",
        type=int,
        default=18,
    )

    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
    )

    return parser.parse_args()


def main():

    args = parse_args()

    weights = (
        args.weights
        .resolve()
    )

    output_dir = (
        args.output_dir
        .resolve()
    )

    if not weights.exists():
        raise FileNotFoundError(
            f"No existe el modelo: {weights}"
        )

    if args.image_size <= 0:
        raise ValueError(
            "image-size debe ser > 0."
        )

    if args.max_batch_size <= 0:
        raise ValueError(
            "max-batch-size debe ser > 0."
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        f"Pesos fuente: {weights}"
    )

    print(
        "SHA256 pesos: "
        f"{sha256_file(weights)}"
    )

    print()
    print("Exportando ONNX...")
    print(
        f"image_size={args.image_size}"
    )
    print(
        f"max_batch_size="
        f"{args.max_batch_size}"
    )
    print(
        f"opset={args.opset}"
    )
    print(
        f"device={args.device}"
    )

    model = YOLO(
        str(weights)
    )

    exported_path = model.export(
        format="onnx",
        imgsz=args.image_size,
        batch=args.max_batch_size,
        dynamic=True,
        simplify=True,
        opset=args.opset,
        device=args.device,
        nms=None,
    )

    exported_path = Path(
        exported_path
    ).resolve()

    if not exported_path.exists():
        raise RuntimeError(
            "Ultralytics no genero "
            "el archivo ONNX esperado."
        )

    canonical_path = (
        output_dir
        / "yolo11n.onnx"
    )

    if (
        exported_path
        != canonical_path
    ):
        shutil.copy2(
            exported_path,
            canonical_path,
        )

    print()
    print(
        "Validando modelo ONNX..."
    )

    onnx_model = onnx.load(
        str(canonical_path)
    )

    onnx.checker.check_model(
        onnx_model
    )

    initializers = {
        initializer.name
        for initializer
        in onnx_model.graph.initializer
    }

    graph_inputs = [
        item
        for item in onnx_model.graph.input
        if item.name not in initializers
    ]

    graph_outputs = list(
        onnx_model.graph.output
    )

    if len(graph_inputs) != 1:
        raise RuntimeError(
            "Se esperaba exactamente "
            "1 input ONNX, encontrados: "
            f"{len(graph_inputs)}"
        )

    if len(graph_outputs) != 1:
        raise RuntimeError(
            "Se esperaba exactamente "
            "1 output ONNX, encontrados: "
            f"{len(graph_outputs)}"
        )

    input_info = describe_tensor(
        graph_inputs[0]
    )

    output_info = describe_tensor(
        graph_outputs[0]
    )

    if input_info["dtype"] != "FLOAT":
        raise RuntimeError(
            "El input ONNX no es FP32: "
            f"{input_info}"
        )

    if output_info["dtype"] != "FLOAT":
        raise RuntimeError(
            "El output ONNX no es FP32: "
            f"{output_info}"
        )

    if len(input_info["shape"]) != 4:
        raise RuntimeError(
            "Se esperaba input ONNX "
            "de rango 4 [B,C,H,W]. "
            f"Recibido: {input_info}"
        )

    if len(output_info["shape"]) != 3:
        raise RuntimeError(
            "Se esperaba output YOLO "
            "de rango 3. "
            f"Recibido: {output_info}"
        )

    metadata = {
        "generated_at_utc": (
            datetime.now(
                timezone.utc
            ).isoformat()
        ),
        "source_weights": str(
            weights
        ),
        "source_weights_sha256": (
            sha256_file(weights)
        ),
        "onnx_path": str(
            canonical_path
        ),
        "onnx_sha256": (
            sha256_file(
                canonical_path
            )
        ),
        "export": {
            "format": "onnx",
            "image_size": (
                args.image_size
            ),
            "max_batch_size": (
                args.max_batch_size
            ),
            "dynamic": True,
            "simplify": True,
            "opset": args.opset,
            "device": args.device,
            "nms": None,
        },
        "input": input_info,
        "output": output_info,
        "versions": {
            "python": (
                platform.python_version()
            ),
            "ultralytics": (
                ultralytics.__version__
            ),
            "torch": (
                torch.__version__
            ),
            "onnx": (
                onnx.__version__
            ),
        },
    }

    metadata_path = (
        output_dir
        / "export_metadata.json"
    )

    metadata_path.write_text(
        json.dumps(
            metadata,
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print("EXPORTACION OK")
    print(
        f"ONNX: {canonical_path}"
    )
    print(
        "SHA256 ONNX: "
        f"{metadata['onnx_sha256']}"
    )
    print(
        f"Input: {input_info}"
    )
    print(
        f"Output: {output_info}"
    )
    print(
        f"Metadata: {metadata_path}"
    )


if __name__ == "__main__":
    main()