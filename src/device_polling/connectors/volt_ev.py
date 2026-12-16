from __future__ import annotations

import asyncio
import random
from uuid import UUID

from device_polling.domain import Manufacturer


class VoltEVConnector:
    """
    Stub for an EV manufacturer: reports battery and online status, and can be switched (charging on/off).
    No power reading, so isinstance(..., PowerReader) is False.
    The battery call fails now and then, to simulate a flaky OEM API.
    """

    manufacturer = Manufacturer.VOLT_EV

    async def get_battery_percentage(self, device_id: UUID) -> int:
        await _simulate_network()

        if random.random() < 0.15:
            raise TimeoutError(f"VoltEV API timed out for device {device_id}.")

        return random.randint(0, 100)  # inclusive at both ends, like Random.Next(0, 101)

    async def is_online(self, device_id: UUID) -> bool:
        await _simulate_network()
        return random.randrange(10) > 0

    async def set_power(self, device_id: UUID, on: bool) -> None:
        await _simulate_network()


async def _simulate_network() -> None:
    await asyncio.sleep(random.uniform(0.020, 0.100))
