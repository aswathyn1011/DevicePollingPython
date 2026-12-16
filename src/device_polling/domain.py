"""Domain types: plain data, no behaviour. (C#: Domain/*.cs)"""

from __future__ import annotations  # lets `int | None` work in annotations on Python 3.9

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID


class Manufacturer(str, Enum):
    # str mixin: values compare/serialise as plain strings (Python 3.11+ has enum.StrEnum for this).
    ACME_SOLAR = "AcmeSolar"
    VOLT_EV = "VoltEV"


@dataclass(frozen=True)
class DeviceSnapshot:
    """A point-in-time reading. None = capability not supported by the device."""

    battery_percentage: int | None
    power_draw_watts: float | None
    is_online: bool | None


@dataclass
class DeviceState:
    """
    The current state of one device. There is exactly one row per device (device_id is the key);
    every poll updates this row instead of adding a new one.
    None means the device does not support that capability (or did not report it),
    which is different from a real value such as 0% battery.
    """

    device_id: UUID
    manufacturer: Manufacturer
    battery_percentage: int | None
    power_draw_watts: float | None
    is_online: bool | None
    last_polled_at: datetime
