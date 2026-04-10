"""Tests for ESPHome API server."""
from aioesphomeserver import (
    ESPHomeAPIServer, DeviceConfig,
    SensorEntity, BinarySensorEntity, TextSensorEntity,
    NumberEntity, ClimateEntity,
)


class TestESPHomeAPIServer:
    def test_add_sensor(self):
        server = ESPHomeAPIServer(DeviceConfig())
        s = server.add_sensor(SensorEntity(name="T", object_id="t"))
        assert s.key in server._sensors

    def test_add_device(self):
        server = ESPHomeAPIServer(DeviceConfig())
        server.add_device(1, "Test Device")
        assert len(server._devices) == 1

    def test_update_sensor(self):
        server = ESPHomeAPIServer(DeviceConfig())
        s = server.add_sensor(SensorEntity(name="T", object_id="t"))
        server.update_sensor(s.key, 42.0)
        assert s.state == 42.0

    def test_update_nonexistent(self):
        server = ESPHomeAPIServer(DeviceConfig())
        server.update_sensor(99999, 1.0)  # should not crash

    def test_add_text_sensor(self):
        server = ESPHomeAPIServer(DeviceConfig())
        t = server.add_sensor(TextSensorEntity(name="State", object_id="state"))
        assert t.key in server._sensors

    def test_update_text_sensor(self):
        server = ESPHomeAPIServer(DeviceConfig())
        t = server.add_sensor(TextSensorEntity(name="State", object_id="state"))
        server.update_sensor(t.key, "heating")
        assert t.state == "heating"
        assert t.missing_state is False

    def test_add_number(self):
        server = ESPHomeAPIServer(DeviceConfig())
        n = server.add_number(NumberEntity(name="Level", object_id="level"))
        assert n.key in server._numbers

    def test_update_number(self):
        server = ESPHomeAPIServer(DeviceConfig())
        n = server.add_number(NumberEntity(name="Level", object_id="level"))
        server.update_number(n.key, 5.5)
        assert n.state == 5.5

    def test_add_climate(self):
        server = ESPHomeAPIServer(DeviceConfig())
        c = server.add_climate(ClimateEntity(name="Heater", object_id="heater"))
        assert c.key in server._climates

    def test_update_climate(self):
        server = ESPHomeAPIServer(DeviceConfig())
        c = server.add_climate(ClimateEntity(name="H", object_id="h"))
        server.update_climate(c.key, mode=3, target_temperature=60.0, current_temperature=50.0)
        assert c.mode == 3
        assert c.target_temperature == 60.0
        assert c.current_temperature == 50.0

    def test_subscribe_ha_entity(self):
        server = ESPHomeAPIServer(DeviceConfig())
        server.subscribe_ha_entity("sensor.temperature")
        assert "sensor.temperature" in server._ha_entity_ids

    def test_get_ha_state_missing(self):
        server = ESPHomeAPIServer(DeviceConfig())
        assert server.get_ha_state("sensor.x") is None

    def test_get_ha_state_unavailable(self):
        server = ESPHomeAPIServer(DeviceConfig())
        server._ha_states["sensor.x"] = ("unavailable", 9999999999.0)
        assert server.get_ha_state("sensor.x") is None

    def test_get_ha_state_stale(self):
        server = ESPHomeAPIServer(DeviceConfig())
        server._ha_states["sensor.x"] = ("42.0", 0.0)  # epoch 0 = very old
        assert server.get_ha_state("sensor.x", max_age=60.0) is None

    def test_default_config(self):
        server = ESPHomeAPIServer()
        assert server.config.name == "esphome-device"
        assert server.config.port == 6053

    def test_custom_config(self):
        cfg = DeviceConfig(name="mydev", port=7777, noise_psk="abc123")
        server = ESPHomeAPIServer(cfg)
        assert server.config.name == "mydev"
        assert server.config.noise_psk == "abc123"
