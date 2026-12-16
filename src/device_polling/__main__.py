"""
Composition root: builds every object by hand and runs the app. (C#: Program.cs)

C# registers types in a DI container and the Generic Host builds and runs them.
Python has no standard container; for an app this size, plain constructor calls do the same job
and show the whole dependency graph in one place.
"""

from __future__ import annotations

import asyncio
import logging

from device_polling.connectors import AcmeSolarConnector, ConnectorFactory, VoltEVConnector
from device_polling.messaging import DevicePollMessage, produce_sample_messages
from device_polling.persistence import SqliteDeviceStateRepository
from device_polling.polling import DevicePollProcessor, run_polling_worker


async def main() -> None:
    # In-memory queue. Bounded, so a fast producer waits instead of filling memory (backpressure).
    queue: asyncio.Queue[DevicePollMessage | None] = asyncio.Queue(maxsize=100)

    connector_factory = ConnectorFactory([AcmeSolarConnector(), VoltEVConnector()])
    repository = SqliteDeviceStateRepository()  # in-memory SQLite database
    processor = DevicePollProcessor(connector_factory, repository)

    # Run the worker as a background task while this coroutine acts as the producer.
    # (On Python 3.11+, asyncio.TaskGroup would do this start/cancel bookkeeping for you.)
    worker = asyncio.create_task(run_polling_worker(queue, processor))
    try:
        await produce_sample_messages(queue)
        await worker  # returns once the worker has read the end-of-messages sentinel
    finally:
        worker.cancel()  # does nothing if the worker already finished
        repository.close()


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    try:
        # asyncio.run plays the role of the Generic Host: it runs the event loop until main() returns.
        # On Ctrl+C it cancels the running tasks, which is how cancellation reaches the worker.
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run()
