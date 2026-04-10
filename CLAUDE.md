# aioesphomeserver

ESPHome Native API Server-Implementierung für Python.
Macht beliebige Python-Anwendungen als ESPHome-Gerät für Home Assistant sichtbar.

## Architektur

```
aioesphomeserver/
├── __init__.py      — Public API re-exports
├── protocol.py      — Varint-Encoding, Frame-Building, MSG_* Konstanten
├── entities.py      — SensorEntity, BinarySensorEntity, TextSensorEntity, ClimateEntity, NumberEntity
├── server.py        — ESPHomeAPIServer, DeviceConfig, _ESPHomeLogHandler
├── _pb2.py          — Protobuf (generiert aus proto/api.proto)
└── _options_pb2.py  — Protobuf (generiert aus proto/api_options.proto)
proto/
├── api.proto        — ESPHome API Protokoll-Definition
└── api_options.proto — ESPHome Protobuf-Optionen
tests/
├── test_protocol.py  — 6 Tests: Varint, Frame
├── test_entities.py  — 22 Tests: alle 5 Entity-Typen
└── test_server.py    — 16 Tests: Server, Config, HA State
```

## Protokoll

TCP Port 6053, zwei Modi:
- **Plaintext:** `[0x00][size varint][type varint][protobuf payload]`
- **Noise:** `[0x01][len_hi][len_lo][encrypted payload]` — Noise_NNpsk0_25519_ChaChaPoly_SHA256

API v1.14, kompatibel mit Home Assistant ESPHome-Integration.

## Wichtige Konzepte

### Sub-Devices
Ein Server kann mehrere logische Geräte exponieren. Jede Entity hat ein `device_id` Feld:
- `device_id=0` → Hauptgerät
- `device_id>0` → Sub-Device (muss vorher mit `add_device(id, name)` registriert werden)

**KRITISCH:** `device_id` muss sowohl in `list_response()` als auch `state_response()` gesetzt werden,
sonst matcht HA's Subscription-Key `(state_type, device_id, key)` nicht und Entities werden `unavailable`.

### Entity Keys
Deterministisch via MD5-Hash des `object_id` (erste 8 Hex-Zeichen → uint32).
Stabil über Neustarts hinweg (Python `hash()` ist nicht stabil).

### HA State Subscriptions (bidirektional)
Server kann HA-Entity-States abonnieren via `subscribe_ha_entity(entity_id)`.
HA pusht dann State-Updates, abrufbar via `get_ha_state(entity_id, max_age)`.

### Log Forwarding
Optionaler Python-Logger-Name via `DeviceConfig.log_logger_name`.
Alle Log-Records dieses Loggers werden an ESPHome-Log-Subscriber weitergeleitet
(sichtbar in HA ESPHome-Integration "Logs").

## Entity-Typen

| Typ | Richtung | Beschreibung |
|-----|----------|-------------|
| `SensorEntity` | Server→HA | Numerisch (float), mit unit/device_class/state_class |
| `BinarySensorEntity` | Server→HA | Boolean, mit device_class |
| `TextSensorEntity` | Server→HA | String |
| `NumberEntity` | Bidirektional | Slider/Input (float), `on_number_command` Callback |
| `ClimateEntity` | Bidirektional | Thermostat (mode/target/current), `on_climate_command` Callback |

## Dependencies

- `noiseprotocol>=0.3` — Noise-Framework-Verschlüsselung
- `protobuf>=4.0` — Protobuf-Serialisierung

Reines Python, kein C/Cython, kein Cross-Compile nötig.

## Protobuf regenerieren

```bash
cd proto/
python3 -m grpc_tools.protoc -I. --python_out=../aioesphomeserver api_options.proto
python3 -m grpc_tools.protoc -I. --python_out=../aioesphomeserver api.proto
# Dann umbenennen: api_pb2.py → _pb2.py, api_options_pb2.py → _options_pb2.py
# Import in _pb2.py anpassen: from . import _options_pb2 as api__options__pb2
```

## Tests

```bash
python3 -m pytest tests/ -v  # 44 Tests
```
