"""ESPHome entity types — Sensor, BinarySensor, TextSensor, Climate, Number."""
import hashlib
from dataclasses import dataclass, field

from . import _pb2 as pb
from .protocol import (
    make_frame,
    MSG_LIST_ENTITIES_SENSOR, MSG_SENSOR_STATE,
    MSG_LIST_ENTITIES_BINARY_SENSOR, MSG_BINARY_SENSOR_STATE,
    MSG_LIST_ENTITIES_TEXT_SENSOR, MSG_TEXT_SENSOR_STATE,
    MSG_LIST_ENTITIES_CLIMATE, MSG_CLIMATE_STATE,
    MSG_LIST_ENTITIES_NUMBER, MSG_NUMBER_STATE,
)


@dataclass
class SensorEntity:
    """A sensor entity exposed via ESPHome Native API."""
    name: str
    object_id: str = ""
    unit_of_measurement: str = ""
    accuracy_decimals: int = 0
    device_class: str = ""
    state_class: int = 0  # 0=none, 1=measurement, 2=total_increasing, 3=total
    icon: str = ""
    key: int = 0
    device_id: int = 0  # 0 = main device, >0 = sub-device
    state: float = 0.0
    missing_state: bool = True

    def __post_init__(self):
        if not self.object_id:
            self.object_id = self.name.lower().replace(" ", "_").replace("/", "_")
        if self.key == 0:
            self.key = int(hashlib.md5(self.object_id.encode()).hexdigest()[:8], 16)

    def set_state(self, value: float):
        self.state = round(value, self.accuracy_decimals) if self.accuracy_decimals else value
        self.missing_state = False

    def list_response(self) -> bytes:
        msg = pb.ListEntitiesSensorResponse()
        msg.key = self.key
        msg.name = self.name
        msg.object_id = self.object_id
        msg.unit_of_measurement = self.unit_of_measurement
        msg.accuracy_decimals = self.accuracy_decimals
        msg.device_class = self.device_class
        msg.state_class = self.state_class
        if self.icon:
            msg.icon = self.icon
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_LIST_ENTITIES_SENSOR, msg.SerializeToString())

    def state_response(self) -> bytes:
        msg = pb.SensorStateResponse()
        msg.key = self.key
        msg.state = self.state
        msg.missing_state = self.missing_state
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_SENSOR_STATE, msg.SerializeToString())


@dataclass
class BinarySensorEntity:
    """A binary sensor entity exposed via ESPHome Native API."""
    name: str
    object_id: str = ""
    device_class: str = ""
    icon: str = ""
    key: int = 0
    device_id: int = 0
    state: bool = False
    missing_state: bool = True

    def __post_init__(self):
        if not self.object_id:
            self.object_id = self.name.lower().replace(" ", "_").replace("/", "_")
        if self.key == 0:
            self.key = int(hashlib.md5(self.object_id.encode()).hexdigest()[:8], 16)

    def set_state(self, value: bool):
        self.state = value
        self.missing_state = False

    def list_response(self) -> bytes:
        msg = pb.ListEntitiesBinarySensorResponse()
        msg.key = self.key
        msg.name = self.name
        msg.object_id = self.object_id
        msg.device_class = self.device_class
        if self.icon:
            msg.icon = self.icon
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_LIST_ENTITIES_BINARY_SENSOR, msg.SerializeToString())

    def state_response(self) -> bytes:
        msg = pb.BinarySensorStateResponse()
        msg.key = self.key
        msg.state = self.state
        msg.missing_state = self.missing_state
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_BINARY_SENSOR_STATE, msg.SerializeToString())


@dataclass
class TextSensorEntity:
    """A text sensor entity exposed via ESPHome Native API."""
    name: str
    object_id: str = ""
    icon: str = ""
    key: int = 0
    device_id: int = 0
    state: str = ""
    missing_state: bool = True

    def __post_init__(self):
        if not self.object_id:
            self.object_id = self.name.lower().replace(" ", "_").replace("/", "_")
        if self.key == 0:
            self.key = int(hashlib.md5(self.object_id.encode()).hexdigest()[:8], 16)

    def set_state(self, value: str):
        self.state = value
        self.missing_state = False

    def list_response(self) -> bytes:
        msg = pb.ListEntitiesTextSensorResponse()
        msg.key = self.key
        msg.name = self.name
        msg.object_id = self.object_id
        if self.icon:
            msg.icon = self.icon
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_LIST_ENTITIES_TEXT_SENSOR, msg.SerializeToString())

    def state_response(self) -> bytes:
        msg = pb.TextSensorStateResponse()
        msg.key = self.key
        msg.state = self.state
        msg.missing_state = self.missing_state
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_TEXT_SENSOR_STATE, msg.SerializeToString())


@dataclass
class ClimateEntity:
    """A climate entity exposed via ESPHome Native API (writable from HA)."""
    name: str
    object_id: str = ""
    icon: str = ""
    supported_modes: list = field(default_factory=lambda: [3, 0])  # HEAT, OFF
    visual_min_temperature: float = 0.0
    visual_max_temperature: float = 100.0
    visual_temperature_step: float = 1.0
    key: int = 0
    device_id: int = 0
    mode: int = 0           # current mode: 0=OFF, 3=HEAT
    current_temperature: float = 0.0
    target_temperature: float = 60.0
    action: int = 0         # 0=OFF, 3=HEATING, 4=IDLE
    missing_state: bool = True

    def __post_init__(self):
        if not self.object_id:
            self.object_id = self.name.lower().replace(" ", "_")
        if self.key == 0:
            self.key = int(hashlib.md5(self.object_id.encode()).hexdigest()[:8], 16)

    def set_state(self, mode: int, target_temperature: float,
                  current_temperature: float = None, action: int = None):
        self.mode = mode
        self.target_temperature = target_temperature
        if current_temperature is not None:
            self.current_temperature = current_temperature
        if action is not None:
            self.action = action
        self.missing_state = False

    def list_response(self) -> bytes:
        msg = pb.ListEntitiesClimateResponse()
        msg.key = self.key
        msg.name = self.name
        msg.object_id = self.object_id
        msg.supports_current_temperature = True
        msg.supported_modes.extend(self.supported_modes)
        msg.supports_action = True
        msg.visual_min_temperature = self.visual_min_temperature
        msg.visual_max_temperature = self.visual_max_temperature
        msg.visual_target_temperature_step = self.visual_temperature_step
        msg.visual_current_temperature_step = self.visual_temperature_step
        if self.icon:
            msg.icon = self.icon
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_LIST_ENTITIES_CLIMATE, msg.SerializeToString())

    def state_response(self) -> bytes:
        msg = pb.ClimateStateResponse()
        msg.key = self.key
        msg.mode = self.mode
        msg.target_temperature = self.target_temperature
        msg.current_temperature = self.current_temperature
        msg.action = self.action
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_CLIMATE_STATE, msg.SerializeToString())


@dataclass
class NumberEntity:
    """A number entity exposed via ESPHome Native API (writable from HA)."""
    name: str
    object_id: str = ""
    min_value: float = 0.0
    max_value: float = 100.0
    step: float = 1.0
    unit_of_measurement: str = ""
    icon: str = ""
    mode: int = 2  # NUMBER_MODE_SLIDER
    key: int = 0
    device_id: int = 0
    state: float = 0.0
    missing_state: bool = True

    def __post_init__(self):
        if not self.object_id:
            self.object_id = self.name.lower().replace(" ", "_").replace("/", "_")
        if self.key == 0:
            self.key = int(hashlib.md5(self.object_id.encode()).hexdigest()[:8], 16)

    def set_state(self, value: float):
        self.state = value
        self.missing_state = False

    def list_response(self) -> bytes:
        msg = pb.ListEntitiesNumberResponse()
        msg.key = self.key
        msg.name = self.name
        msg.object_id = self.object_id
        msg.min_value = self.min_value
        msg.max_value = self.max_value
        msg.step = self.step
        msg.mode = self.mode
        if self.unit_of_measurement:
            msg.unit_of_measurement = self.unit_of_measurement
        if self.icon:
            msg.icon = self.icon
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_LIST_ENTITIES_NUMBER, msg.SerializeToString())

    def state_response(self) -> bytes:
        msg = pb.NumberStateResponse()
        msg.key = self.key
        msg.state = self.state
        msg.missing_state = self.missing_state
        if self.device_id:
            msg.device_id = self.device_id
        return make_frame(MSG_NUMBER_STATE, msg.SerializeToString())
