"""Tests for entity types."""
from aioesphomeserver import (
    SensorEntity, BinarySensorEntity, TextSensorEntity,
    NumberEntity, ClimateEntity,
)


class TestSensorEntity:
    def test_key_stability(self):
        s1 = SensorEntity(name="Test", object_id="test_sensor")
        s2 = SensorEntity(name="Test", object_id="test_sensor")
        assert s1.key == s2.key
        assert s1.key != 0

    def test_key_uniqueness(self):
        s1 = SensorEntity(name="A", object_id="sensor_a")
        s2 = SensorEntity(name="B", object_id="sensor_b")
        assert s1.key != s2.key

    def test_auto_object_id(self):
        s = SensorEntity(name="Test Sensor")
        assert s.object_id == "test_sensor"

    def test_set_state(self):
        s = SensorEntity(name="T", object_id="t")
        assert s.missing_state is True
        s.set_state(42.0)
        assert s.state == 42.0
        assert s.missing_state is False

    def test_set_state_rounds(self):
        s = SensorEntity(name="T", object_id="t", accuracy_decimals=1)
        s.set_state(239.929)
        assert s.state == 239.9

    def test_list_response_bytes(self):
        s = SensorEntity(name="T", object_id="t", unit_of_measurement="W")
        data = s.list_response()
        assert isinstance(data, bytes)
        assert len(data) > 0
        assert data[0] == 0x00

    def test_state_response_with_device_id(self):
        s = SensorEntity(name="T", object_id="t", device_id=3)
        s.set_state(1.0)
        data = s.state_response()
        assert isinstance(data, bytes)


class TestBinarySensorEntity:
    def test_set_state(self):
        b = BinarySensorEntity(name="Pump", object_id="pump")
        b.set_state(True)
        assert b.state is True
        assert b.missing_state is False

    def test_list_response(self):
        b = BinarySensorEntity(name="P", object_id="p", device_id=2)
        data = b.list_response()
        assert isinstance(data, bytes)
        assert data[0] == 0x00


class TestTextSensorEntity:
    def test_set_state(self):
        t = TextSensorEntity(name="Status", object_id="status")
        t.set_state("heating")
        assert t.state == "heating"
        assert t.missing_state is False

    def test_list_response(self):
        t = TextSensorEntity(name="S", object_id="s", device_id=2)
        data = t.list_response()
        assert isinstance(data, bytes)

    def test_auto_object_id(self):
        t = TextSensorEntity(name="My Status")
        assert t.object_id == "my_status"

    def test_key_deterministic(self):
        t1 = TextSensorEntity(name="X", object_id="x")
        t2 = TextSensorEntity(name="X", object_id="x")
        assert t1.key == t2.key
        assert t1.key != 0

    def test_state_response(self):
        t = TextSensorEntity(name="S", object_id="s")
        t.set_state("idle")
        data = t.state_response()
        assert isinstance(data, bytes)
        assert data[0] == 0x00


class TestClimateEntity:
    def test_defaults(self):
        c = ClimateEntity(name="Heater")
        assert c.object_id == "heater"
        assert c.key != 0
        assert c.mode == 0
        assert c.missing_state is True

    def test_set_state(self):
        c = ClimateEntity(name="H", object_id="h")
        c.set_state(mode=3, target_temperature=60.0, current_temperature=45.0, action=3)
        assert c.mode == 3
        assert c.target_temperature == 60.0
        assert c.current_temperature == 45.0
        assert c.action == 3
        assert c.missing_state is False

    def test_list_response(self):
        c = ClimateEntity(name="H", object_id="h", device_id=1)
        data = c.list_response()
        assert isinstance(data, bytes)
        assert data[0] == 0x00

    def test_state_response(self):
        c = ClimateEntity(name="H", object_id="h")
        c.set_state(mode=3, target_temperature=55.0)
        data = c.state_response()
        assert isinstance(data, bytes)


class TestNumberEntity:
    def test_defaults(self):
        n = NumberEntity(name="Level")
        assert n.object_id == "level"
        assert n.key != 0
        assert n.min_value == 0.0
        assert n.max_value == 100.0

    def test_set_state(self):
        n = NumberEntity(name="L", object_id="l")
        n.set_state(42.0)
        assert n.state == 42.0
        assert n.missing_state is False

    def test_list_response(self):
        n = NumberEntity(name="L", object_id="l", unit_of_measurement="V", device_id=2)
        data = n.list_response()
        assert isinstance(data, bytes)
        assert data[0] == 0x00

    def test_state_response(self):
        n = NumberEntity(name="L", object_id="l")
        n.set_state(5.0)
        data = n.state_response()
        assert isinstance(data, bytes)
