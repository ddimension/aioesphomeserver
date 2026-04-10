"""ESPHome Native API protocol constants and helpers."""

# Message type IDs from api.proto
MSG_HELLO_REQUEST = 1
MSG_HELLO_RESPONSE = 2
MSG_DISCONNECT_REQUEST = 5
MSG_DISCONNECT_RESPONSE = 6
MSG_PING_REQUEST = 7
MSG_PING_RESPONSE = 8
MSG_DEVICE_INFO_REQUEST = 9
MSG_DEVICE_INFO_RESPONSE = 10
MSG_LIST_ENTITIES_REQUEST = 11
MSG_LIST_ENTITIES_DONE = 19
MSG_LIST_ENTITIES_SENSOR = 16
MSG_LIST_ENTITIES_BINARY_SENSOR = 12
MSG_LIST_ENTITIES_TEXT_SENSOR = 18
MSG_SUBSCRIBE_STATES_REQUEST = 20
MSG_SENSOR_STATE = 25
MSG_BINARY_SENSOR_STATE = 21
MSG_TEXT_SENSOR_STATE = 27
MSG_SUBSCRIBE_LOGS_REQUEST = 28
MSG_SUBSCRIBE_LOGS_RESPONSE = 29
MSG_GET_TIME_REQUEST = 36
MSG_GET_TIME_RESPONSE = 37
MSG_SUBSCRIBE_HA_STATES_REQUEST = 38
MSG_SUBSCRIBE_HA_STATES_RESPONSE = 39
MSG_HA_STATE_RESPONSE = 40
MSG_LIST_ENTITIES_CLIMATE = 46
MSG_CLIMATE_STATE = 47
MSG_CLIMATE_COMMAND = 48
MSG_LIST_ENTITIES_NUMBER = 49
MSG_NUMBER_STATE = 50
MSG_NUMBER_COMMAND = 51


def encode_varint(value: int) -> bytes:
    """Encode an integer as a protobuf-style varint."""
    result = []
    while value > 127:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.append(value & 0x7F)
    return bytes(result)


def decode_varint(data: bytes, offset: int = 0) -> tuple[int, int]:
    """Decode a varint from bytes. Returns (value, new_offset)."""
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        result |= (b & 0x7F) << shift
        offset += 1
        if not (b & 0x80):
            return result, offset
        shift += 7
    raise ValueError("Incomplete varint")


def make_frame(msg_type: int, payload: bytes) -> bytes:
    """Build a plaintext ESPHome API frame: [0x00][size varint][type varint][protobuf]."""
    return b'\x00' + encode_varint(len(payload)) + encode_varint(msg_type) + payload
