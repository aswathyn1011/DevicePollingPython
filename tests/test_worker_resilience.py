import asyncio
from uuid import uuid4

import pytest
from conftest import FailingConnector, FakePowerConnector

from device_polling.connectors import ConnectorFactory
from device_polling.domain import Manufacturer
from device_polling.messaging import DevicePollMessage
from device_polling.polling import DevicePollProcessor, run_polling_worker


def make_processor(repository) -> DevicePollProcessor:
    factory = ConnectorFactory(
        [FakePowerConnector(Manufacturer.ACME_SOLAR), FailingConnector(Manufacturer.VOLT_EV)]
    )
    return DevicePollProcessor(factory, repository)


async def test_connector_failure_does_not_stop_worker_from_processing_other_messages(repository):
    queue = asyncio.Queue()
    failing_device, healthy_device = uuid4(), uuid4()
    queue.put_nowait(DevicePollMessage(failing_device, Manufacturer.VOLT_EV))
    queue.put_nowait(DevicePollMessage(healthy_device, Manufacturer.ACME_SOLAR))
    queue.put_nowait(None)  # end of messages

    # Returns once the queue is drained. (C# asserts StopApplication was called; here returning is the signal.)
    await asyncio.wait_for(run_polling_worker(queue, make_processor(repository)), timeout=5)

    stored = {s.device_id for s in await repository.get_all()}
    assert healthy_device in stored
    assert failing_device not in stored


async def test_cancellation_stops_worker_and_is_not_swallowed(repository):
    queue = asyncio.Queue()  # empty: the worker waits on queue.get()
    worker = asyncio.create_task(run_polling_worker(queue, make_processor(repository)))
    await asyncio.sleep(0)  # let the worker start and block on the empty queue

    worker.cancel()

    with pytest.raises(asyncio.CancelledError):
        await worker
