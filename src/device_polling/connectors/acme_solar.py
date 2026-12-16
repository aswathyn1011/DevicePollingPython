from __future__ import annotations

import asyncio
import random
from uuid import UUID

from device_polling.domain import Manufacturer


class AcmeSolarConnector:
    """
    Stub for a solar inverter manufacturer: reports power and online status.
    It has no battery or switching methods, so isinstance(..., BatteryLevelReader) is False.
    Note there is no `class AcmeSolarConnector(PowerReader, ...)`: having the methods is enough.
    """

    manufacturer = Manufacturer.ACME_SOLAR

    async def get_power_draw_watts(self, device_id: UUID) -> float:
        await _simulate_network()
        return round(random.random() * 5000, 1)

    async def is_online(self, device_id: UUID) -> bool:
        await _simulate_network()
        return random.random() > 0.1


async def _simulate_network() -> None:
    # No CancellationToken parameter: if the task is cancelled, asyncio.sleep raises CancelledError here.
    await asyncio.sleep(random.uniform(0.010, 0.100))
