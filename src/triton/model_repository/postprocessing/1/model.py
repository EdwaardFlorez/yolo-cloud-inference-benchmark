import numpy as np
import triton_python_backend_utils as pb_utils


CONFIDENCE_THRESHOLD = 0.25
IOU_THRESHOLD = 0.5
MAX_DETECTIONS = 300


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
