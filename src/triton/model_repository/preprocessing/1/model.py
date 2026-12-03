import cv2
import numpy as np
import triton_python_backend_utils as pb_utils


IMAGE_SIZE = 640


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
