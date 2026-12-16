"""Poll messages and the sample producer. (C#: Messaging/*.cs)"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID

from device_polling.domain import Manufacturer


@dataclass(frozen=True)
class DevicePollMessage:
    """A request to poll one device. Produced elsewhere; consumed by the worker."""

    device_id: UUID
    manufacturer: Manufacturer


# The queue carries messages, then a single None meaning "no more messages".
# asyncio.Queue has no Complete() like ChannelWriter (Queue.shutdown() only arrived in Python 3.13),
# so a sentinel value is the usual way to signal the end.

# Fixed IDs (not uuid4()) so the same devices are polled every round and every run.
SOLAR_DEVICE = UUID("3f8a2c71-9d4e-4b6a-a1f2-7c5e8d0b9a14")
EV_DEVICE = UUID("b72e4f19-0c3d-4e8b-9a6f-2d1c5e7a8b30")


async def produce_sample_messages(queue: asyncio.Queue[DevicePollMessage | None], rounds: int = 3) -> None:
    """
    Stands in for the real queue: writes a fixed set of poll messages, then the end-of-messages sentinel.
    Each device is polled several times, to show that repeated polls update the same record.
    """
    for _ in range(rounds):
        await queue.put(DevicePollMessage(SOLAR_DEVICE, Manufacturer.ACME_SOLAR))
        await queue.put(DevicePollMessage(EV_DEVICE, Manufacturer.VOLT_EV))

    # Tell the consumer there will be no more messages.
    await queue.put(None)
