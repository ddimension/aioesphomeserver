# aioesphomeserver

ESPHome Native API server implementation for Python.

Makes any Python application appear as an ESPHome device to Home Assistant,
exposing sensors, binary sensors, text sensors, numbers, and climate entities
with full sub-device support.

## Features

- ESPHome Native API protocol (Noise + Plaintext)
- Sub-device support (multiple logical devices per server)
- Entity types: Sensor, BinarySensor, TextSensor, Number, Climate
- HA state subscriptions (bidirectional)
- Log forwarding (Python logging -> ESPHome log viewer)
- Async (asyncio) throughout

## Installation

```bash
pip install aioesphomeserver
```

## Quick Start

```python
import asyncio
from aioesphomeserver import ESPHomeAPIServer, DeviceConfig, SensorEntity

async def main():
    server = ESPHomeAPIServer(DeviceConfig(
        name="my-device",
        friendly_name="My Device",
        port=6053,
        noise_psk="<base64-encoded-psk>",  # or "" for plaintext
    ))

    temp = server.add_sensor(SensorEntity(
        name="Temperature",
        unit_of_measurement="°C",
        device_class="temperature",
        state_class=1,  # measurement
        accuracy_decimals=1,
    ))

    await server.start()

    # Push updates
    server.update_sensor(temp.key, 22.5)

    # Keep running
    await asyncio.Event().wait()

asyncio.run(main())
```

## License

MIT
