from __future__ import annotations

from typing import Iterable

from device_polling.connectors.capabilities import DeviceConnector
from device_polling.domain import Manufacturer


class UnsupportedManufacturerError(LookupError):
    """No connector is registered for the manufacturer. (C#: NotSupportedException)"""


class ConnectorFactory:
    """
    Resolves the connector for a manufacturer.
    All connectors are passed into the constructor, so the factory never looks anything up
    elsewhere, and its dependencies are visible and testable.
    Adding a manufacturer = add an enum value + a connector class + one line in __main__.py.
    """

    def __init__(self, connectors: Iterable[DeviceConnector]) -> None:
        self._connectors: dict[Manufacturer, DeviceConnector] = {}
        for connector in connectors:
            # C#'s ToDictionary throws on a duplicate key; a Python dict silently overwrites,
            # so the fail-fast check has to be written out.
            if connector.manufacturer in self._connectors:
                raise ValueError(f"More than one connector is registered for manufacturer '{connector.manufacturer.value}'.")
            self._connectors[connector.manufacturer] = connector

    def get_connector(self, manufacturer: Manufacturer) -> DeviceConnector:
        try:
            return self._connectors[manufacturer]
        except KeyError:
            raise UnsupportedManufacturerError(
                f"No connector is registered for manufacturer '{manufacturer}'."
            ) from None
