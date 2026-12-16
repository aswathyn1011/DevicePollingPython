"""
Polling pipeline. (C#: Polling/DeviceStateReader.cs, DevicePollProcessor.cs, DevicePollingWorker.cs)
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable
from uuid import UUID

from device_polling.connectors import (
    BatteryLevelReader,
    ConnectorFactory,
    DeviceConnector,
    OnlineStatusReader,
    PowerReader,
)
from device_polling.domain import DeviceSnapshot
from device_polling.messaging import DevicePollMessage
from device_polling.persistence import DeviceStateRepository

logger = logging.getLogger(__name__)


async def read_device_state(connector: DeviceConnector, device_id: UUID) -> DeviceSnapshot:
    """
    Reads whatever the connector supports. Capabilities are discovered with isinstance against
    runtime-checkable protocols, so an unsupported capability is simply left None instead of raising.
    A plain function: it holds no state, so unlike C# it does not need to be a class.
    """
    battery = (
        await connector.get_battery_percentage(device_id)
        if isinstance(connector, BatteryLevelReader)
        else None
    )
    power = (
        await connector.get_power_draw_watts(device_id)
        if isinstance(connector, PowerReader)
        else None
    )
    online = (
        await connector.is_online(device_id)
        if isinstance(connector, OnlineStatusReader)
        else None
    )
    return DeviceSnapshot(battery_percentage=battery, power_draw_watts=power, is_online=online)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DevicePollProcessor:
    """
    Handles ONE poll message: resolve connector -> read state -> upsert.
    Kept separate from the worker loop so the business steps can be tested without a queue.
    `clock` plays the role of C#'s TimeProvider: any function returning the current time.
    """

    def __init__(
        self,
        connector_factory: ConnectorFactory,
        repository: DeviceStateRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._connector_factory = connector_factory
        self._repository = repository
        self._clock = clock

    async def process(self, message: DevicePollMessage) -> DeviceSnapshot:
        connector = self._connector_factory.get_connector(message.manufacturer)
        snapshot = await read_device_state(connector, message.device_id)
        await self._repository.upsert(message.device_id, message.manufacturer, snapshot, self._clock())
        return snapshot


async def run_polling_worker(
    queue: asyncio.Queue[DevicePollMessage | None],
    processor: DevicePollProcessor,
) -> None:
    """
    Reads poll messages from the queue and processes them one by one, until it reads None.
    A failure for one message is logged and skipped, so one bad device or connector never stops the worker.

    Cancellation: there is no token to pass around. Cancelling the task raises CancelledError at
    whatever `await` it is paused on. CancelledError derives from BaseException, not Exception,
    so the per-message `except Exception` below does not swallow it. That is the job the
    C# `when (ex is not OperationCanceledException || ...)` filter does.
    """
    try:
        while True:
            message = await queue.get()
            if message is None:
                break
            try:
                snapshot = await processor.process(message)
                logger.info(
                    "Polled %s device %s: battery=%s, power=%sW, online=%s",
                    message.manufacturer.value,
                    message.device_id,
                    snapshot.battery_percentage,
                    snapshot.power_draw_watts,
                    snapshot.is_online,
                )
            except Exception:
                # Isolate failures: log (with traceback) and continue with the next message.
                logger.exception(
                    "Failed to poll %s device %s; continuing with the next message",
                    message.manufacturer.value,
                    message.device_id,
                )
    except asyncio.CancelledError:
        # Shutdown requested (e.g. Ctrl+C). Not an error. Unlike C#, where returning is fine,
        # in Python it must be re-raised so whoever cancelled the task sees that it ended.
        logger.warning("Cancellation requested; stopping the device polling worker.")
        raise

    logger.info("No more poll messages; stopping.")
