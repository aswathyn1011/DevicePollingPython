"""
Device state storage. (C#: Persistence/DeviceDbContext.cs + DeviceStateRepository.cs)

The C# version uses EF Core: find the row, change it in memory, SaveChanges.
Here it is one SQL statement, `INSERT ... ON CONFLICT DO UPDATE ... WHERE`, so the database does the
insert-or-update and the stale-data check atomically (the approach the C# README lists for production).
"""

from __future__ import annotations

import asyncio
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Protocol
from uuid import UUID

from device_polling.domain import DeviceSnapshot, DeviceState, Manufacturer

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS device_states (
    device_id          TEXT PRIMARY KEY,  -- the database itself guarantees one row per device
    manufacturer       TEXT NOT NULL,
    battery_percentage INTEGER,
    power_draw_watts   REAL,
    is_online          INTEGER,
    last_polled_at     TEXT NOT NULL      -- UTC ISO-8601, fixed width, so text order = time order
)
"""

# The WHERE on the update skips a poll older than the stored one, so an out-of-order
# message cannot overwrite newer state (same rule as the C# `LastPolledAt > polledAt` check).
_UPSERT = """
INSERT INTO device_states
    (device_id, manufacturer, battery_percentage, power_draw_watts, is_online, last_polled_at)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (device_id) DO UPDATE SET
    manufacturer       = excluded.manufacturer,
    battery_percentage = excluded.battery_percentage,
    power_draw_watts   = excluded.power_draw_watts,
    is_online          = excluded.is_online,
    last_polled_at     = excluded.last_polled_at
WHERE excluded.last_polled_at >= device_states.last_polled_at
"""


class DeviceStateRepository(Protocol):
    async def upsert(
        self,
        device_id: UUID,
        manufacturer: Manufacturer,
        snapshot: DeviceSnapshot,
        polled_at: datetime,
    ) -> None: ...


class SqliteDeviceStateRepository:
    """
    Upsert = update the device's row if it exists, insert it if it doesn't.

    sqlite3 is a blocking (synchronous) library. Calling it directly from a coroutine would freeze
    the whole event loop while it runs, so each call is moved to a thread with asyncio.to_thread.
    (In C#, EF Core has real async methods, so there is no such split.)
    One connection is shared; check_same_thread=False allows that, and the lock makes sure
    only one thread uses it at a time.
    """

    def __init__(self, database: str = ":memory:") -> None:
        self._connection = sqlite3.connect(database, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._connection:
            self._connection.execute(_CREATE_TABLE)

    async def upsert(
        self,
        device_id: UUID,
        manufacturer: Manufacturer,
        snapshot: DeviceSnapshot,
        polled_at: datetime,
    ) -> None:
        await asyncio.to_thread(self._upsert_blocking, device_id, manufacturer, snapshot, polled_at)

    async def get_all(self) -> list[DeviceState]:
        return await asyncio.to_thread(self._get_all_blocking)

    def close(self) -> None:
        # Taking the lock lets a write that is already running on a thread finish first.
        with self._lock:
            self._connection.close()

    def _upsert_blocking(
        self,
        device_id: UUID,
        manufacturer: Manufacturer,
        snapshot: DeviceSnapshot,
        polled_at: datetime,
    ) -> None:
        params = (
            str(device_id),
            manufacturer.value,
            snapshot.battery_percentage,
            snapshot.power_draw_watts,
            snapshot.is_online,  # sqlite stores bool as 0/1
            _to_db_time(polled_at),
        )
        with self._lock, self._connection:  # `with connection` commits, or rolls back on error
            self._connection.execute(_UPSERT, params)

    def _get_all_blocking(self) -> list[DeviceState]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT device_id, manufacturer, battery_percentage, power_draw_watts, is_online, last_polled_at"
                " FROM device_states"
            ).fetchall()
        return [
            DeviceState(
                device_id=UUID(device_id),
                manufacturer=Manufacturer(manufacturer),
                battery_percentage=battery,
                power_draw_watts=power,
                is_online=None if online is None else bool(online),
                last_polled_at=datetime.fromisoformat(polled_at),
            )
            for device_id, manufacturer, battery, power, online, polled_at in rows
        ]


def _to_db_time(value: datetime) -> str:
    # A naive datetime has no time zone, so it cannot be compared safely with stored UTC times.
    # (C#'s DateTimeOffset always carries its offset, so this check is not needed there.)
    if value.tzinfo is None:
        raise ValueError("polled_at must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")
