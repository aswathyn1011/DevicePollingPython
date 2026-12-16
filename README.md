# Device Polling Worker (Python)

A Python port of the .NET `DevicePolling.Worker`. It consumes poll messages from an `asyncio.Queue`,
resolves the right manufacturer connector, reads whatever the device supports, and upserts one
row per device in SQLite.

The runtime uses only the standard library. See [COMPARISON.md](COMPARISON.md) for how each part
differs from the C# version.

## Run it
Requires Python 3.9+. From the repository root:

```
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m device_polling           # or: device-polling
pytest
```

`python -m device_polling` polls two sample devices three times each, logs each result (VoltEV fails
now and then on purpose, to show the worker carries on), and exits when the queue is drained.

## Layout

| C# file | Python module |
| --- | --- |
| `Program.cs` | `src/device_polling/__main__.py` |
| `Domain/*.cs` | `src/device_polling/domain.py` |
| `Messaging/*.cs` | `src/device_polling/messaging.py` |
| `Connectors/Capabilities.cs` | `src/device_polling/connectors/capabilities.py` |
| `Connectors/AcmeSolarConnector.cs`, `VoltEVConnector.cs` | `connectors/acme_solar.py`, `connectors/volt_ev.py` |
| `Connectors/ConnectorFactory.cs` | `connectors/factory.py` |
| `Persistence/*.cs` | `src/device_polling/persistence.py` |
| `Polling/*.cs` | `src/device_polling/polling.py` |
| `tests/DevicePolling.Tests/*.cs` | `tests/*.py` (`TestDoubles.cs` → `conftest.py`) |
