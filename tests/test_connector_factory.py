import pytest

from device_polling.connectors import (
    AcmeSolarConnector,
    ConnectorFactory,
    UnsupportedManufacturerError,
    VoltEVConnector,
)
from device_polling.domain import Manufacturer


@pytest.fixture
def factory() -> ConnectorFactory:
    return ConnectorFactory([AcmeSolarConnector(), VoltEVConnector()])


@pytest.mark.parametrize(
    ("manufacturer", "expected_type"),
    [
        (Manufacturer.ACME_SOLAR, AcmeSolarConnector),
        (Manufacturer.VOLT_EV, VoltEVConnector),
    ],
)
def test_get_connector_returns_connector_for_manufacturer(factory, manufacturer, expected_type):
    assert isinstance(factory.get_connector(manufacturer), expected_type)


def test_get_connector_unregistered_manufacturer_raises():
    # C# casts (Manufacturer)999; a Python Enum rejects unknown values outright,
    # so instead ask for a real manufacturer that has no connector registered.
    factory = ConnectorFactory([AcmeSolarConnector()])

    with pytest.raises(UnsupportedManufacturerError):
        factory.get_connector(Manufacturer.VOLT_EV)


def test_duplicate_manufacturer_fails_fast():
    with pytest.raises(ValueError):
        ConnectorFactory([AcmeSolarConnector(), AcmeSolarConnector()])
