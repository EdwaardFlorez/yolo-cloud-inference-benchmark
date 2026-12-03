from __future__ import annotations

import time
import uuid
from urllib.parse import urlparse

import numpy as np


_GRPC_GEVENT_INITIALIZED = False


def _initialize_grpc_gevent() -> None:
    """
    Inicializa la integración gRPC/gevent una sola vez.

    Locust utiliza gevent para concurrencia. Esta inicialización
    debe ocurrir antes de crear objetos gRPC.
    """

    global _GRPC_GEVENT_INITIALIZED

    if _GRPC_GEVENT_INITIALIZED:
        return

    from grpc.experimental import gevent as grpc_gevent

    grpc_gevent.init_gevent()

    _GRPC_GEVENT_INITIALIZED = True


def _target_without_scheme(
    target_url: str,
) -> str:

    parsed = urlparse(target_url)

    if not parsed.hostname:
        raise ValueError(
            f"TARGET_URL invalida: {target_url}"
        )

    target = parsed.hostname

    if parsed.port is not None:
        target = (
            f"{target}:{parsed.port}"
        )

    if parsed.path and parsed.path != "/":
        target += parsed.path.rstrip("/")

    return target


def _numpy_payload_size(
    array: np.ndarray,
) -> int:
    """
    Aproxima los bytes del tensor retornado.

    No representa exactamente el tamaño on-wire del protocolo.
    Se utiliza únicamente como response_length de Locust.
    """

    if array.dtype != object:
        return int(array.nbytes)

    total = 0

    for value in array.flat:
        if isinstance(
            value,
            (bytes, bytearray),
        ):
            total += len(value)
        else:
            total += len(
                str(value).encode("utf-8")
            )

    return total


class TritonClient:
    def __init__(
        self,
        target_url: str,
        protocol: str,
        model_name: str,
        model_version: str,
        input_name: str,
        output_name: str,
        request_event,
        timeout_seconds: float = 30.0,
    ):
        self.target_url = target_url
        self.protocol = protocol.lower()

        self.model_name = model_name
        self.model_version = model_version

        self.input_name = input_name
        self.output_name = output_name

        self.request_event = request_event

        self.timeout_seconds = (
            timeout_seconds
        )

        self._client_module = None
        self._client = None

        self._create_client()

    def _create_client(
        self,
    ) -> None:

        target = _target_without_scheme(
            self.target_url
        )

        if self.protocol in {
            "http",
            "https",
        }:
            import tritonclient.http as httpclient

            self._client_module = (
                httpclient
            )

            self._client = (
                httpclient.InferenceServerClient(
                    url=target,
                    verbose=False,
                    concurrency=1,
                    connection_timeout=(
                        self.timeout_seconds
                    ),
                    network_timeout=(
                        self.timeout_seconds
                    ),
                    ssl=(
                        self.protocol
                        == "https"
                    ),
                )
            )

            return

        if self.protocol in {
            "grpc",
            "grpcs",
        }:
            _initialize_grpc_gevent()

            import tritonclient.grpc as grpcclient

            self._client_module = (
                grpcclient
            )

            self._client = (
                grpcclient.InferenceServerClient(
                    url=target,
                    verbose=False,
                    ssl=(
                        self.protocol
                        == "grpcs"
                    ),
                )
            )

            return

        raise ValueError(
            "Protocolo Triton no soportado: "
            f"{self.protocol}"
        )

    def is_server_ready(
        self,
    ) -> bool:

        if self.protocol in {
            "grpc",
            "grpcs",
        }:
            return self._client.is_server_ready(
                client_timeout=(
                    self.timeout_seconds
                )
            )

        return self._client.is_server_ready()

    def is_model_ready(
        self,
    ) -> bool:

        if self.protocol in {
            "grpc",
            "grpcs",
        }:
            return self._client.is_model_ready(
                model_name=self.model_name,
                model_version=(
                    self.model_version
                ),
                client_timeout=(
                    self.timeout_seconds
                ),
            )

        return self._client.is_model_ready(
            model_name=self.model_name,
            model_version=self.model_version,
        )

    def infer(
        self,
        image_bytes: bytes,
    ) -> None:

        started = time.perf_counter()

        try:
            request_id = str(
                uuid.uuid4()
            )
    
            input_data = np.array(
                [[image_bytes]],
                dtype=object,
            )
    
            infer_input = (
                self._client_module.InferInput(
                    self.input_name,
                    list(input_data.shape),
                    "BYTES",
                )
            )
    
            infer_input.set_data_from_numpy(
                input_data
            )
    
            requested_output = (
                self._client_module
                .InferRequestedOutput(
                    self.output_name
                )
            )

            infer_kwargs = {
                "model_name": self.model_name,
                "model_version": (
                    self.model_version
                ),
                "inputs": [
                    infer_input
                ],
                "outputs": [
                    requested_output
                ],
                "request_id": request_id,
            }

            if self.protocol in {
                "grpc",
                "grpcs",
            }:
                infer_kwargs[
                    "client_timeout"
                ] = self.timeout_seconds

            result = self._client.infer(
                **infer_kwargs
            )

            output = result.as_numpy(
                self.output_name
            )

            if output is None:
                raise RuntimeError(
                    "Triton no devolvio "
                    f"el output '{self.output_name}'."
                )

            elapsed_ms = (
                time.perf_counter()
                - started
            ) * 1000.0

            response_length = (
                _numpy_payload_size(
                    output
                )
            )

            self.request_event.fire(
                request_type=(
                    f"TRITON_"
                    f"{self.protocol.upper()}"
                ),
                name="triton_infer",
                response_time=elapsed_ms,
                response_length=(
                    response_length
                ),
                exception=None,
            )

        except Exception as exc:

            elapsed_ms = (
                time.perf_counter()
                - started
            ) * 1000.0

            self.request_event.fire(
                request_type=(
                    f"TRITON_"
                    f"{self.protocol.upper()}"
                ),
                name="triton_infer",
                response_time=elapsed_ms,
                response_length=0,
                exception=exc,
            )

    def close(
        self,
    ) -> None:

        if self._client is None:
            return

        close_method = getattr(
            self._client,
            "close",
            None,
        )

        if callable(close_method):
            close_method()