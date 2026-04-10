"""Tests for protocol helpers."""
import pytest
from aioesphomeserver import encode_varint, decode_varint, make_frame


class TestVarint:
    def test_encode_decode_roundtrip(self):
        for val in [0, 1, 127, 128, 300, 16384, 100000]:
            encoded = encode_varint(val)
            decoded, offset = decode_varint(encoded)
            assert decoded == val
            assert offset == len(encoded)

    def test_decode_with_offset(self):
        data = b'\x99' + encode_varint(42)
        val, off = decode_varint(data, 1)
        assert val == 42

    def test_decode_incomplete_raises(self):
        with pytest.raises(ValueError, match="Incomplete varint"):
            decode_varint(b'\x80\x80')  # no terminating byte


class TestMakeFrame:
    def test_plaintext_prefix(self):
        frame = make_frame(10, b'\x01\x02')
        assert frame[0] == 0x00

    def test_frame_is_bytes(self):
        frame = make_frame(25, b'')
        assert isinstance(frame, bytes)

    def test_empty_payload(self):
        frame = make_frame(8, b'')
        # [0x00][size=0][type=8]
        assert frame == b'\x00\x00\x08'
