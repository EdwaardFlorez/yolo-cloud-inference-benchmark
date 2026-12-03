import asyncio
import logging

from contextlib import suppress

import numpy as np

from app.domain.entities import InferenceOutput
from app.domain.ports import BatchObjectDetectionModel


logger = logging.getLogger("batch-manager")


class BatchInferenceManager:

    def __init__(
        self,
        model: BatchObjectDetectionModel,
        max_batch_size: int = 8,
        max_wait_ms: float = 10.0,
    ):

        self.model = model

        self.max_batch_size = max_batch_size

        self.max_wait_seconds = (
            max_wait_ms / 1000.0
        )

        self.queue = asyncio.Queue()

        self._task: asyncio.Task | None = None

        self._running = False


    async def start(self):

        if self._running:
            return

        self._running = True

        self._task = asyncio.create_task(
            self._process_batches()
        )

        logger.info(
            "Adaptive batching iniciado. "
            "batch_size=%s max_wait_ms=%s",
            self.max_batch_size,
            self.max_wait_seconds * 1000,
        )


    async def stop(self):

        self._running = False

        if self._task:

            self._task.cancel()

            with suppress(asyncio.CancelledError):
                await self._task

            self._task = None


    async def predict(
        self,
        image: np.ndarray
    ) -> InferenceOutput:

        loop = asyncio.get_running_loop()

        future = loop.create_future()

        await self.queue.put(
            (
                image,
                future
            )
        )

        return await future


    async def _process_batches(self):

        loop = asyncio.get_running_loop()

        while self._running:

            image, future = await self.queue.get()

            images = [image]

            futures = [future]

            deadline = (
                loop.time()
                + self.max_wait_seconds
            )

            while (
                len(images)
                < self.max_batch_size
            ):

                remaining = (
                    deadline
                    - loop.time()
                )

                if remaining <= 0:
                    break

                try:

                    image, future = (
                        await asyncio.wait_for(
                            self.queue.get(),
                            timeout=remaining
                        )
                    )

                    images.append(image)

                    futures.append(future)

                except asyncio.TimeoutError:
                    break

            try:
                
                logger.info(
                    "Procesando batch. size=%s",
                    len(images),
                )
                results = (
                    await self.model.predict_batch(
                        images
                    )
                )

                if len(results) != len(futures):

                    raise RuntimeError(
                        "Número de resultados "
                        "distinto al batch solicitado."
                    )

                for future, result in zip(
                    futures,
                    results
                ):

                    if not future.done():
                        future.set_result(result)

            except Exception as exc:

                logger.exception(
                    "Error procesando batch."
                )

                for future in futures:

                    if not future.done():
                        future.set_exception(exc)

            finally:

                for _ in futures:
                    self.queue.task_done()