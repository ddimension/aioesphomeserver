"""ESPHome Native API Server — exposes entities to Home Assistant.

Implements the ESPHome Native API protocol with Noise encryption so that
Home Assistant discovers and connects to this as a native ESPHome device.

Protocol: TCP port 6053
- Noise framing: [0x01][len_hi][len_lo][encrypted payload]
- Plaintext framing: [0x00][size varint][type varint][protobuf]
"""
import asyncio
import base64
import logging
import struct
import time
from dataclasses import dataclass
from typing import Callable, Optional

from noise.connection import NoiseConnection

from . import _pb2 as pb
from .entities import SensorEntity, BinarySensorEntity, TextSensorEntity, NumberEntity, ClimateEntity
from .protocol import (
    encode_varint, decode_varint, make_frame,
    MSG_HELLO_REQUEST, MSG_HELLO_RESPONSE,
    MSG_DISCONNECT_REQUEST, MSG_DISCONNECT_RESPONSE,
    MSG_PING_REQUEST, MSG_PING_RESPONSE,
    MSG_DEVICE_INFO_REQUEST, MSG_DEVICE_INFO_RESPONSE,
    MSG_LIST_ENTITIES_REQUEST, MSG_LIST_ENTITIES_DONE,
    MSG_SUBSCRIBE_STATES_REQUEST,
    MSG_SUBSCRIBE_LOGS_REQUEST, MSG_SUBSCRIBE_LOGS_RESPONSE,
    MSG_GET_TIME_REQUEST, MSG_GET_TIME_RESPONSE,
    MSG_SUBSCRIBE_HA_STATES_REQUEST, MSG_SUBSCRIBE_HA_STATES_RESPONSE,
    MSG_HA_STATE_RESPONSE,
    MSG_CLIMATE_COMMAND, MSG_NUMBER_COMMAND,
)

log = logging.getLogger(__name__)


@dataclass
class DeviceConfig:
    """Configuration for the ESPHome API server device identity."""
    name: str = "esphome-device"
    friendly_name: str = "ESPHome Device"
    mac_address: str = "AA:BB:CC:DD:EE:FF"
    model: str = ""
    manufacturer: str = ""
    esphome_version: str = "2026.3.1"
    project_name: str = ""
    project_version: str = "1.0.0"
    port: int = 6053
    noise_psk: str = ""
    log_logger_name: str = ""  # Python logger to forward to ESPHome log subscribers


class ESPHomeAPIServer:
    """ESPHome Native API server with Noise + Plaintext support.

    Exposes sensor, binary sensor, text sensor, number, and climate entities
    to Home Assistant. HA connects via IP:port and treats this as a native
    ESPHome device, including sub-device support.
    """

    def __init__(self, config: DeviceConfig = None):
        self.config = config or DeviceConfig()
        self._sensors: dict[int, SensorEntity | BinarySensorEntity | TextSensorEntity] = {}
        self._numbers: dict[int, NumberEntity] = {}
        self._climates: dict[int, ClimateEntity] = {}
        self._devices: list[tuple[int, str]] = []  # (device_id, name)
        self._clients: list[asyncio.StreamWriter] = []
        self._subscribers: list[asyncio.StreamWriter] = []
        self._log_subscribers: list[tuple[asyncio.StreamWriter, int]] = []  # (writer, min_level)
        self._server: Optional[asyncio.Server] = None
        self._running = False
        self._log_handler: Optional[_ESPHomeLogHandler] = None
        self._ha_entity_ids: list[str] = []  # HA entity IDs to subscribe
        self._ha_states: dict[str, tuple[str, float]] = {}  # entity_id -> (state_str, timestamp)
        self.on_ha_state: Optional[Callable] = None  # callback(entity_id, state_str)
        self.on_number_command: Optional[Callable] = None  # callback(key, value)
        self.on_climate_command: Optional[Callable] = None  # callback(key, mode, target_temperature)

    def add_device(self, device_id: int, name: str):
        """Register a sub-device."""
        self._devices.append((device_id, name))

    def subscribe_ha_entity(self, entity_id: str):
        """Request HA to push state updates for this entity."""
        self._ha_entity_ids.append(entity_id)

    def get_ha_state(self, entity_id: str, max_age: float = 60.0) -> Optional[str]:
        """Get last known HA entity state, or None if stale/missing."""
        entry = self._ha_states.get(entity_id)
        if entry is None:
            return None
        state_str, ts = entry
        if state_str in ("unavailable", "unknown"):
            return None
        if time.time() - ts > max_age:
            return None
        return state_str

    def add_sensor(self, sensor: SensorEntity | BinarySensorEntity | TextSensorEntity) -> SensorEntity | BinarySensorEntity | TextSensorEntity:
        """Register a sensor (numeric, binary, or text) entity."""
        self._sensors[sensor.key] = sensor
        return sensor

    def add_climate(self, climate: ClimateEntity) -> ClimateEntity:
        """Register a climate entity."""
        self._climates[climate.key] = climate
        return climate

    def update_climate(self, key: int, mode: int, target_temperature: float,
                       current_temperature: float = None, action: int = None):
        """Update climate entity state and push to subscribers."""
        climate = self._climates.get(key)
        if climate is None:
            return
        climate.set_state(mode, target_temperature, current_temperature, action)
        frame = climate.state_response()
        for writer in list(self._subscribers):
            try:
                writer.write(frame)
            except (ConnectionError, RuntimeError):
                self._subscribers.remove(writer)

    def add_number(self, number: NumberEntity) -> NumberEntity:
        """Register a number entity."""
        self._numbers[number.key] = number
        return number

    def update_number(self, key: int, value: float):
        """Update number entity state and push to subscribers."""
        number = self._numbers.get(key)
        if number is None:
            return
        number.set_state(value)
        frame = number.state_response()
        for writer in list(self._subscribers):
            try:
                writer.write(frame)
            except (ConnectionError, RuntimeError):
                self._subscribers.remove(writer)

    def update_sensor(self, key: int, value: float | bool | str):
        """Update sensor entity state and push to subscribers."""
        sensor = self._sensors.get(key)
        if sensor is None:
            return
        sensor.set_state(value)
        frame = sensor.state_response()
        for writer in list(self._subscribers):
            try:
                writer.write(frame)
            except (ConnectionError, RuntimeError):
                self._subscribers.remove(writer)

    # Python logging level -> ESPHome LogLevel mapping
    _LOG_LEVEL_MAP = {
        logging.CRITICAL: 1,  # ERROR
        logging.ERROR: 1,     # ERROR
        logging.WARNING: 2,   # WARN
        logging.INFO: 3,      # INFO
        logging.DEBUG: 5,     # DEBUG
    }

    def send_log(self, level: int, message: str):
        """Send a log message to all log subscribers."""
        if not self._log_subscribers:
            return
        resp = pb.SubscribeLogsResponse()
        resp.level = level
        resp.message = message.encode()
        frame = make_frame(MSG_SUBSCRIBE_LOGS_RESPONSE, resp.SerializeToString())
        for writer, min_level in list(self._log_subscribers):
            if level <= min_level:  # ESPHome: lower number = more severe
                try:
                    writer.write(frame)
                except (ConnectionError, RuntimeError):
                    self._log_subscribers.remove((writer, min_level))

    async def start(self):
        """Start the API server and begin accepting connections."""
        self._running = True
        if self.config.log_logger_name:
            self._log_handler = _ESPHomeLogHandler(self, self.config.log_logger_name)
            logging.getLogger(self.config.log_logger_name).addHandler(self._log_handler)
        self._server = await asyncio.start_server(
            self._handle_client,
            "0.0.0.0",
            self.config.port,
        )
        log.info("ESPHome API server listening on port %d (%d sensors)",
                 self.config.port, len(self._sensors))

    async def stop(self):
        """Stop the API server and disconnect all clients."""
        self._running = False
        if self._log_handler and self.config.log_logger_name:
            logging.getLogger(self.config.log_logger_name).removeHandler(self._log_handler)
            self._log_handler = None
        for writer in self._clients:
            try:
                writer.close()
            except Exception:
                pass
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        log.info("ESPHome API server stopped")

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        addr = writer.get_extra_info("peername")
        log.info("ESPHome API client connected from %s", addr)
        self._clients.append(writer)

        try:
            # Peek first byte to detect Noise vs Plaintext
            first = await reader.read(1)
            if not first:
                return

            if first[0] == 0x01:
                await self._handle_noise_client(reader, writer, first)
                return

            # Plaintext
            buf = first
            while self._running:
                data = await reader.read(4096)
                if not data:
                    break
                buf += data

                while len(buf) >= 3:
                    if buf[0] != 0x00:
                        buf = buf[1:]
                        continue

                    try:
                        size, off1 = decode_varint(buf, 1)
                        msg_type, off2 = decode_varint(buf, off1)
                    except (ValueError, IndexError):
                        break

                    frame_end = off2 + size
                    if len(buf) < frame_end:
                        break

                    payload = buf[off2:frame_end]
                    buf = buf[frame_end:]

                    response = self._handle_message(msg_type, payload, writer)
                    if response:
                        writer.write(response)
                        await writer.drain()

        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            log.info("ESPHome API client disconnected from %s", addr)
            if writer in self._clients:
                self._clients.remove(writer)
            if writer in self._subscribers:
                self._subscribers.remove(writer)
            self._log_subscribers = [(w, l) for w, l in self._log_subscribers if w is not writer]
            try:
                writer.close()
            except Exception:
                pass

    async def _handle_noise_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, first_byte: bytes):
        """Handle Noise-encrypted ESPHome connection."""
        addr = writer.get_extra_info("peername")
        noise_psk = self.config.noise_psk

        if not noise_psk:
            log.warning("ESPHome Noise connection from %s but no noise_psk configured", addr)
            writer.close()
            return

        try:
            psk = base64.b64decode(noise_psk)
        except Exception:
            log.error("Invalid noise_psk base64")
            writer.close()
            return

        proto = NoiseConnection.from_name(b"Noise_NNpsk0_25519_ChaChaPoly_SHA256")
        proto.set_as_responder()
        proto.set_psks(psk=psk)
        proto.set_prologue(b"NoiseAPIInit\x00\x00")
        proto.start_handshake()

        header = await reader.readexactly(2)
        length = struct.unpack(">H", header)[0]
        client_hello = await reader.readexactly(length)

        server_hello = proto.read_message(client_hello)

        response = struct.pack(">BH", 0x01, len(server_hello)) + server_hello
        writer.write(response)
        await writer.drain()

        header = await reader.readexactly(3)
        if header[0] != 0x01:
            log.warning("Noise: unexpected byte 0x%02X in handshake finish", header[0])
            writer.close()
            return
        length = struct.unpack(">H", header[1:3])[0]
        client_finish = await reader.readexactly(length)
        proto.read_message(client_finish)

        if not proto.handshake_finished:
            log.error("Noise handshake failed")
            writer.close()
            return

        log.info("ESPHome Noise handshake complete with %s", addr)

        finish = proto.write_message(b"")
        response = struct.pack(">BH", 0x01, len(finish)) + finish
        writer.write(response)
        await writer.drain()

        buf = b""
        while self._running:
            data = await reader.read(4096)
            if not data:
                break
            buf += data

            while len(buf) >= 3:
                if buf[0] != 0x01:
                    buf = buf[1:]
                    continue

                length = struct.unpack(">H", buf[1:3])[0]
                if len(buf) < 3 + length:
                    break

                encrypted = buf[3:3 + length]
                buf = buf[3 + length:]

                try:
                    decrypted = proto.decrypt(encrypted)
                except Exception as e:
                    log.warning("Noise decrypt error: %s", e)
                    break

                if len(decrypted) < 3:
                    continue

                msg_type = struct.unpack(">H", decrypted[0:2])[0]
                data_len = struct.unpack(">H", decrypted[2:4])[0]
                payload = decrypted[4:4 + data_len] if data_len > 0 else b""

                response = self._handle_message(msg_type, payload, writer)
                if response:
                    resp_buf = response
                    while resp_buf:
                        if resp_buf[0] != 0x00:
                            break
                        size, off1 = decode_varint(resp_buf, 1)
                        rtype, off2 = decode_varint(resp_buf, off1)
                        frame_end = off2 + size
                        rpayload = resp_buf[off2:frame_end]
                        resp_buf = resp_buf[frame_end:]

                        inner = struct.pack(">HH", rtype, len(rpayload)) + rpayload
                        encrypted_resp = proto.encrypt(inner)
                        noise_frame = struct.pack(">BH", 0x01, len(encrypted_resp)) + encrypted_resp
                        writer.write(noise_frame)

                    await writer.drain()

    def _handle_message(self, msg_type: int, payload: bytes, writer: asyncio.StreamWriter) -> Optional[bytes]:
        log.debug("ESPHome API msg type=%d len=%d", msg_type, len(payload))

        if msg_type == MSG_HELLO_REQUEST:
            req = pb.HelloRequest()
            req.ParseFromString(payload)
            log.info("ESPHome Hello from: %s (API %d.%d)",
                     req.client_info, req.api_version_major, req.api_version_minor)

            resp = pb.HelloResponse()
            resp.api_version_major = 1
            resp.api_version_minor = 14
            resp.server_info = "%s %s" % (self.config.project_name, self.config.project_version)
            resp.name = self.config.name
            return make_frame(MSG_HELLO_RESPONSE, resp.SerializeToString())

        elif msg_type == MSG_DEVICE_INFO_REQUEST:
            resp = pb.DeviceInfoResponse()
            resp.name = self.config.name
            resp.friendly_name = self.config.friendly_name
            resp.mac_address = self.config.mac_address
            resp.esphome_version = self.config.esphome_version
            resp.model = self.config.model
            resp.manufacturer = self.config.manufacturer
            resp.project_name = self.config.project_name
            resp.project_version = self.config.project_version
            resp.compilation_time = time.strftime("%Y-%m-%d %H:%M:%S %z")
            resp.api_encryption_supported = bool(self.config.noise_psk)
            for dev_id, dev_name in self._devices:
                dev = resp.devices.add()
                dev.device_id = dev_id
                dev.name = dev_name
            return make_frame(MSG_DEVICE_INFO_RESPONSE, resp.SerializeToString())

        elif msg_type == MSG_LIST_ENTITIES_REQUEST:
            frames = b""
            for sensor in self._sensors.values():
                frames += sensor.list_response()
            for number in self._numbers.values():
                frames += number.list_response()
            for climate in self._climates.values():
                frames += climate.list_response()
            frames += make_frame(MSG_LIST_ENTITIES_DONE,
                                 pb.ListEntitiesDoneResponse().SerializeToString())
            return frames

        elif msg_type == MSG_SUBSCRIBE_STATES_REQUEST:
            if writer not in self._subscribers:
                self._subscribers.append(writer)
            frames = b""
            for sensor in self._sensors.values():
                frames += sensor.state_response()
            for number in self._numbers.values():
                frames += number.state_response()
            for climate in self._climates.values():
                frames += climate.state_response()
            return frames

        elif msg_type == MSG_CLIMATE_COMMAND:
            cmd = pb.ClimateCommandRequest()
            cmd.ParseFromString(payload)
            mode = cmd.mode if cmd.has_mode else None
            target = cmd.target_temperature if cmd.has_target_temperature else None
            log.debug("ClimateCommand: key=%d mode=%s target=%s", cmd.key, mode, target)
            if self.on_climate_command:
                self.on_climate_command(cmd.key, mode, target)
            return None

        elif msg_type == MSG_NUMBER_COMMAND:
            cmd = pb.NumberCommandRequest()
            cmd.ParseFromString(payload)
            log.debug("NumberCommand: key=%d value=%.1f", cmd.key, cmd.state)
            if self.on_number_command:
                self.on_number_command(cmd.key, cmd.state)
            return None

        elif msg_type == MSG_PING_REQUEST:
            return make_frame(MSG_PING_RESPONSE, pb.PingResponse().SerializeToString())

        elif msg_type == MSG_DISCONNECT_REQUEST:
            return make_frame(MSG_DISCONNECT_RESPONSE,
                              pb.DisconnectResponse().SerializeToString())

        elif msg_type == 3:  # AuthenticationRequest (deprecated)
            return None

        elif msg_type == 34:  # SubscribeHomeassistantServicesRequest
            return None

        elif msg_type == MSG_SUBSCRIBE_HA_STATES_REQUEST:
            if not self._ha_entity_ids:
                return None
            frames = b""
            for entity_id in self._ha_entity_ids:
                resp = pb.SubscribeHomeAssistantStateResponse()
                resp.entity_id = entity_id
                frames += make_frame(MSG_SUBSCRIBE_HA_STATES_RESPONSE,
                                     resp.SerializeToString())
            log.info("Subscribed to %d HA entities via ESPHome API", len(self._ha_entity_ids))
            return frames

        elif msg_type == MSG_HA_STATE_RESPONSE:
            resp = pb.HomeAssistantStateResponse()
            resp.ParseFromString(payload)
            self._ha_states[resp.entity_id] = (resp.state, time.time())
            log.debug("HA state: %s = %s", resp.entity_id, resp.state)
            if self.on_ha_state:
                self.on_ha_state(resp.entity_id, resp.state)
            return None

        elif msg_type == MSG_SUBSCRIBE_LOGS_REQUEST:
            req = pb.SubscribeLogsRequest()
            req.ParseFromString(payload)
            min_level = req.level if req.level else 3
            if writer not in [w for w, _ in self._log_subscribers]:
                self._log_subscribers.append((writer, min_level))
                log.info("ESPHome log subscriber added (level=%d)", min_level)
            return None

        elif msg_type == MSG_GET_TIME_REQUEST:
            resp = pb.GetTimeResponse()
            resp.epoch_seconds = int(time.time())
            return make_frame(MSG_GET_TIME_RESPONSE, resp.SerializeToString())

        else:
            log.debug("ESPHome API: unhandled message type %d (%d bytes)", msg_type, len(payload))
            return None


class _ESPHomeLogHandler(logging.Handler):
    """Forward Python log records to ESPHome log subscribers."""

    def __init__(self, server: ESPHomeAPIServer, logger_name: str):
        super().__init__()
        self._server = server
        self._logger_name = logger_name

    def emit(self, record: logging.LogRecord):
        level = self._server._LOG_LEVEL_MAP.get(record.levelno, 5)
        prefix = self._logger_name + "."
        name = record.name.removeprefix(prefix) if record.name.startswith(prefix) else record.name
        msg = "[%s] %s" % (name, record.getMessage())
        self._server.send_log(level, msg)
