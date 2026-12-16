"""
Capability protocols: one small protocol per capability. (C#: Connectors/Capabilities.cs)

C# interfaces are *nominal*: a class has a capability only if it declares `: IPowerReader`.
Python Protocols are *structural*: a class has a capability if it has the right methods,
whether or not it names the protocol. The connectors in this package do not inherit from these
protocols at all; a type checker (mypy/pyright) still verifies them where they are used.

@runtime_checkable allows `isinstance(connector, PowerReader)` at runtime. That check only looks
for the method *names*, not their signatures, so it is weaker than C#'s `is IPowerReader`.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from device_polling.domain import Manufacturer


@runtime_checkable
class DeviceConnector(Protocol):
    """Every connector: identifies which manufacturer it talks to."""

    @property
    def manufacturer(self) -> Manufacturer: ...


@runtime_checkable
class BatteryLevelReader(Protocol):
    async def get_battery_percentage(self, device_id: UUID) -> int: ...


@runtime_checkable
class PowerReader(Protocol):
    async def get_power_draw_watts(self, device_id: UUID) -> float: ...


@runtime_checkable
class OnlineStatusReader(Protocol):
    async def is_online(self, device_id: UUID) -> bool: ...


@runtime_checkable
class Switchable(Protocol):
    async def set_power(self, device_id: UUID, on: bool) -> None: ...
