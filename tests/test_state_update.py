from datetime import timedelta
from uuid import uuid4

from conftest import FakeClock, FakePowerConnector

from device_polling.connectors import ConnectorFactory
from device_polling.domain import DeviceSnapshot, Manufacturer
from device_polling.messaging import DevicePollMessage
from device_polling.polling import DevicePollProcessor


async def test_repeated_polls_for_same_device_update_one_record(repository):
    processor = DevicePollProcessor(ConnectorFactory([FakePowerConnector()]), repository)
    device_id = uuid4()
    message = DevicePollMessage(device_id, Manufacturer.ACME_SOLAR)

    await processor.process(message)  # power = 1000
    await processor.process(message)  # power = 1500

    rows = [s for s in await repository.get_all() if s.device_id == device_id]
    assert len(rows) == 1
    assert rows[0].power_draw_watts == 1500


async def test_poll_with_earlier_timestamp_does_not_overwrite_newer_state(repository):
    clock = FakeClock()
    device_id = uuid4()

    await repository.upsert(device_id, Manufacturer.ACME_SOLAR, DeviceSnapshot(100, 1000, True), clock())

    clock.advance(timedelta(minutes=1))
    await repository.upsert(device_id, Manufacturer.ACME_SOLAR, DeviceSnapshot(100, 1500, True), clock())

    clock.advance(timedelta(minutes=-2))  # an out-of-order, older poll arrives last
    await repository.upsert(device_id, Manufacturer.ACME_SOLAR, DeviceSnapshot(100, 2000, True), clock())

    rows = [s for s in await repository.get_all() if s.device_id == device_id]
    assert len(rows) == 1
    assert rows[0].power_draw_watts == 1500
