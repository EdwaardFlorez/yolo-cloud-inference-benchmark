from locust.clients import HttpSession


class FastApiClient:
    def __init__(
        self,
        http_client: HttpSession,
        expect_annotated_image: bool = False,
    ):
        self.http_client = http_client
        self.expect_annotated_image = (
            expect_annotated_image
        )

    def infer(
        self,
        filename: str,
        image_bytes: bytes,
        content_type: str,
    ) -> None:

        with self.http_client.post(
            "/predict",
            files={
                "file": (
                    filename,
                    image_bytes,
                    content_type,
                )
            },
            name="/predict",
            catch_response=True,
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"HTTP {response.status_code}: "
                    f"{response.text[:200]}"
                )
                return

            try:
                body = response.json()
            except ValueError:
                response.failure(
                    "La respuesta no contiene JSON valido."
                )
                return

            required_fields = {
                "request_id",
                "inference_time_ms",
                "total_time_ms",
                "objects_detected",
                "count",
                "annotated_image_base64",
            }

            missing_fields = (
                required_fields
                - body.keys()
            )

            if missing_fields:
                response.failure(
                    "Campos faltantes: "
                    + ", ".join(
                        sorted(missing_fields)
                    )
                )
                return

            if not body["request_id"]:
                response.failure(
                    "request_id vacio."
                )
                return

            if body["inference_time_ms"] < 0:
                response.failure(
                    "inference_time_ms invalido."
                )
                return

            if body["total_time_ms"] <= 0:
                response.failure(
                    "total_time_ms invalido."
                )
                return

            if body["count"] < 0:
                response.failure(
                    "count invalido."
                )
                return

            if (
                not self.expect_annotated_image
                and
                body["annotated_image_base64"]
                is not None
            ):
                response.failure(
                    "La API devolvio imagen anotada "
                    "durante un benchmark."
                )
                return

            response.success()