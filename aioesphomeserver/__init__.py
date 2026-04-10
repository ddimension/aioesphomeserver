"""aioesphomeserver - ESPHome Native API server implementation for Python."""
from .server import ESPHomeAPIServer, DeviceConfig
from .entities import (
    SensorEntity,
    BinarySensorEntity,
    TextSensorEntity,
    NumberEntity,
    ClimateEntity,
)
from .protocol import (
    encode_varint,
    decode_varint,
    make_frame,
)

__version__ = "0.1.0"

__all__ = [
    "ESPHomeAPIServer",
    "DeviceConfig",
    "SensorEntity",
    "BinarySensorEntity",
    "TextSensorEntity",
    "NumberEntity",
    "ClimateEntity",
    "encode_varint",
    "decode_varint",
    "make_frame",
]
