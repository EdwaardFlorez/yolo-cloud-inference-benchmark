import time

import requests


class FastApiClient:

    def __init__(
        self,
        target_url: str
    ):

        self.target_url = (
            target_url.rstrip("/")
        )

        self.session = (
            requests.Session()
        )

        adapter = (
            requests.adapters.HTTPAdapter(
                pool_connections=100,
                pool_maxsize=100
            )
        )

        self.session.mount(
            "http://",
            adapter
        )

        self.session.mount(
            "https://",
            adapter
        )


    def infer(
        self,
        image_bytes: bytes
    ):

        started = (
            time.perf_counter()
        )

        response = (
            self.session.post(

                f"{self.target_url}/predict",

                files={
                    "file": (
                        "frame.jpg",
                        image_bytes,
                        "image/jpeg"
                    )
                }
            )
        )

        elapsed_ms = (
            time.perf_counter()
            - started
        ) * 1000

        return {
            "status_code": (
                response.status_code
            ),

            "response_time_ms": (
                elapsed_ms
            ),

            "response_length": len(
                response.content
            ),

            "body": response,
        }