from uuid import uuid4

from conftest import FakePowerConnector

from device_polling.polling import read_device_state


async def test_unsupported_capabilities_are_none_and_do_not_raise():
    # FakePowerConnector supports power + online, but has no battery.
    snapshot = await read_device_state(FakePowerConnector(), uuid4())

    assert snapshot.battery_percentage is None
    assert snapshot.power_draw_watts == 1000
    assert snapshot.is_online is True
