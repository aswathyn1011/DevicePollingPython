"""Test doubles and fixtures. (C#: TestDoubles.cs)"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest

from device_polling.domain import Manufacturer
from device_polling.persistence import SqliteDeviceStateRepository


class FakePowerConnector:
    """Deterministic connector: power + online only, power increases on every call."""

    def __init__(self, manufacturer: Manufacturer = Manufacturer.ACME_SOLAR) -> None:
        self.manufacturer = manufacturer
        self._next_power = 1000.0

    async def get_power_draw_watts(self, device_id: UUID) -> float:
        power = self._next_power
        self._next_power += 500
        return power

    async def is_online(self, device_id: UUID) -> bool:
        return True


class FailingConnector:
    """Connector whose every call fails, like an OEM API that is down."""

    def __init__(self, manufacturer: Manufacturer) -> None:
        self.manufacturer = manufacturer

    async def is_online(self, device_id: UUID) -> bool:
        raise RuntimeError("Simulated API failure")


class FakeClock:
    """A clock the test moves by hand. Pass the instance wherever a `clock` callable is expected."""

    def __init__(self) -> None:
        self._now = datetime.now(timezone.utc)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


@pytest.fixture
def repository():
    """A fresh, isolated in-memory database for each test (C#: TestDb.CreateFactory)."""
    repo = SqliteDeviceStateRepository()
    yield repo
    repo.close()
