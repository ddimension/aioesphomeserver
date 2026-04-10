# aioesphomeserver

ESPHome Native API server implementation for Python.
Exposes arbitrary Python applications as ESPHome devices to Home Assistant.

## Architecture

```
aioesphomeserver/
├── __init__.py      — Public API re-exports
├── protocol.py      — Varint encoding, frame building, MSG_* constants
├── entities.py      — SensorEntity, BinarySensorEntity, TextSensorEntity, ClimateEntity, NumberEntity
├── server.py        — ESPHomeAPIServer, DeviceConfig, _ESPHomeLogHandler
├── _pb2.py          — Protobuf (generated from proto/api.proto)
└── _options_pb2.py  — Protobuf (generated from proto/api_options.proto)
proto/
├── api.proto        — ESPHome API protocol definition
└── api_options.proto — ESPHome protobuf options
tests/
├── test_protocol.py  — 6 tests: varint, frame
├── test_entities.py  — 22 tests: all 5 entity types
└── test_server.py    — 16 tests: server, config, HA state
```

## Protocol

TCP port 6053, two modes:
- **Plaintext:** `[0x00][size varint][type varint][protobuf payload]`
- **Noise:** `[0x01][len_hi][len_lo][encrypted payload]` — Noise_NNpsk0_25519_ChaChaPoly_SHA256

API v1.14, compatible with the Home Assistant ESPHome integration.

## Key Concepts

### Sub-Devices
A server can expose multiple logical devices. Each entity has a `device_id` field:
- `device_id=0` → main device
- `device_id>0` → sub-device (must be registered first via `add_device(id, name)`)

**CRITICAL:** `device_id` must be set in both `list_response()` and `state_response()`,
otherwise HA's subscription key `(state_type, device_id, key)` won't match and entities become `unavailable`.

### Entity Keys
Deterministic via MD5 hash of the `object_id` (first 8 hex characters → uint32).
Stable across restarts (Python `hash()` is not stable).

### HA State Subscriptions (bidirectional)
The server can subscribe to HA entity states via `subscribe_ha_entity(entity_id)`.
HA then pushes state updates, retrievable via `get_ha_state(entity_id, max_age)`.

### Log Forwarding
Optional Python logger name via `DeviceConfig.log_logger_name`.
All log records from this logger are forwarded to ESPHome log subscribers
(visible in the HA ESPHome integration "Logs").

## Entity Types

| Type | Direction | Description |
|------|-----------|-------------|
| `SensorEntity` | Server→HA | Numeric (float), with unit/device_class/state_class |
| `BinarySensorEntity` | Server→HA | Boolean, with device_class |
| `TextSensorEntity` | Server→HA | String |
| `NumberEntity` | Bidirectional | Slider/input (float), `on_number_command` callback |
| `ClimateEntity` | Bidirectional | Thermostat (mode/target/current), `on_climate_command` callback |

## Dependencies

- `noiseprotocol>=0.3` — Noise framework encryption
- `protobuf>=4.0` — Protobuf serialization

Pure Python, no C/Cython, no cross-compilation needed.

## Regenerating Protobuf

```bash
cd proto/
python3 -m grpc_tools.protoc -I. --python_out=../aioesphomeserver api_options.proto
python3 -m grpc_tools.protoc -I. --python_out=../aioesphomeserver api.proto
# Then rename: api_pb2.py → _pb2.py, api_options_pb2.py → _options_pb2.py
# Fix import in _pb2.py: from . import _options_pb2 as api__options__pb2
```

## Tests

```bash
python3 -m pytest tests/ -v  # 44 tests
```
