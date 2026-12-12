
from __future__ import annotations

import asyncio
import ctypes
import math
import os
import socket
import struct
import threading
import time
import uuid
from pathlib import Path

try:
    from bleak import BleakScanner
except ImportError:
    BleakScanner = None

SPP_UUID = uuid.UUID("2e73a4ad-332d-41fc-90e2-16bef06523f2")
SOM, EOM = 0xFD, 0xDD
SET_SPATIAL_AUDIO, SPATIAL_AUDIO_DATA, SPATIAL_AUDIO_CONTROL = 124, 194, 195
CTRL_ATTACH, CTRL_DETACH, CTRL_KEEPALIVE = 0, 1, 4
DATA_GRV, DATA_WEAR_ON, DATA_WEAR_OFF = 32, 33, 34
KEEPALIVE_SEC = 2.0
GRAVITY = 9.80665
WORLD_UP = (1.0, 0.0, 0.0)
DEFAULT_PITCH_AXIS = (0.99, 0.00, -0.13)
AXES_FILE = Path(__file__).with_name("axes.json")


def _crc16(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def _encode(message_id: int, payload: bytes) -> bytes:
    body = bytes([message_id]) + payload
    size = len(body) + 2
    return bytes([SOM]) + struct.pack("<H", size) + body + struct.pack("<H", _crc16(body)) + bytes([EOM])


def _extract_frames(buf: bytearray):
    while True:
        start = buf.find(SOM)
        if start < 0:
            buf.clear()
            return
        del buf[:start]
        if len(buf) < 3:
            return
        size = struct.unpack_from("<H", buf, 1)[0] & 0x3FF
        total = 3 + size + 1
        if size < 3:
            del buf[0]
            continue
        if len(buf) < total:
            return
        frame = bytes(buf[:total])
        if frame[-1] != EOM:
            del buf[0]
            continue
        del buf[:total]
        body = frame[3:1 + size]
        expected = struct.unpack_from("<H", frame, 1 + size)[0]
        if _crc16(body) == expected:
            yield body[0], body[1:]


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v) if n > 1e-12 else tuple(v)


def _q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw,
            aw*bw - ax*bx - ay*by - az*bz)


def _q_conj(q):
    x, y, z, w = q
    return -x, -y, -z, w


def _rotate(v, q):
    x, y, z, _ = _q_mul(_q_mul(q, (*v, 0.0)), _q_conj(q))
    return x, y, z


def _cross(a, b):
    return (a[1]*b[2] - a[2]*b[1],
            a[2]*b[0] - a[0]*b[2],
            a[0]*b[1] - a[1]*b[0])


def _load_pitch_axis():
    import json
    try:
        return _normalize(tuple(json.loads(AXES_FILE.read_text())["pitch"]))
    except (OSError, KeyError, TypeError, ValueError):
        return _normalize(DEFAULT_PITCH_AXIS)

def scan_devices(timeout: float = 6.0) -> list[dict]:
    """Return nearby Samsung/Buds BLE advertisements."""
    if BleakScanner is None:
        raise RuntimeError("Install Bleak: py -m pip install bleak")

    async def scan():
        found = await BleakScanner.discover(timeout=timeout, return_adv=True)
        devices = []
        for address, (device, adv) in found.items():
            name = device.name or adv.local_name or ""
            if "buds" in name.lower() or "samsung" in name.lower():
                devices.append({
                    "name": name or "Unknown Samsung device",
                    "address": address,
                    "rssi": getattr(adv, "rssi", None),
                })
        return devices

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(scan())

    result, error = {}, {}
    def worker():
        try:
            result["devices"] = asyncio.run(scan())
        except Exception as exc:
            error["exception"] = exc
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join()
    if error:
        raise error["exception"]
    return result.get("devices", [])
class Tracking:
    """Synchronous Galaxy Buds2 API: scan_devices, connect, disconnect,
    get_accel, get_roll_pitch_yaw and recenter."""

    def __init__(self, keepalive_interval: float = KEEPALIVE_SEC):
        self.keepalive_interval = keepalive_interval
        self._socket = None
        self._reader_thread = None
        self._stop = threading.Event()
        self._lock = threading.RLock()
        self._q = None
        self._reference_q = None
        self._last_sample = None
        self._last_error = None
        self._pitch_axis = _load_pitch_axis()

    @property
    def connected(self) -> bool:
        return self._socket is not None and not self._stop.is_set()

    def connect(self, address: str, timeout: float = 12.0, channel: int | None = None):
        """Connect to the paired Buds2 using the reference Windows Winsock call."""
        if self._socket is not None:
            raise RuntimeError("Already connected; call disconnect() first.")

        mac = address.strip().replace("-", ":").upper()
        parts = mac.split(":")
        if len(parts) != 6:
            raise ValueError("MAC must look like AA:BB:CC:DD:EE:FF")
        try:
            mac_int = int("".join(parts), 16)
        except ValueError as exc:
            raise ValueError(f"Invalid Bluetooth MAC: {address}") from exc

        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            if os.name == "nt":
                if channel is not None:
                    raise ValueError("On Windows, omit channel to use UUID-based SDP lookup.")
                # Keep the exact Windows connection construction from the
                # user-provided reference script; do not substitute a ctypes
                # SOCKADDR_BTH structure with guessed alignment.
                ws2 = ctypes.WinDLL("ws2_32")
                ws2.connect.argtypes = [ctypes.c_size_t, ctypes.c_char_p, ctypes.c_int]
                ws2.connect.restype = ctypes.c_int
                addr = struct.pack("<HQ16sI", socket.AF_BLUETOOTH, mac_int, SPP_UUID.bytes_le, 0)
                if ws2.connect(sock.fileno(), addr, len(addr)) != 0:
                    err = ws2.WSAGetLastError()
                    raise OSError(err, f"RFCOMM connect failed (Winsock {err}).")
            else:
                if channel is None:
                    raise NotImplementedError("Specify the RFCOMM channel on Linux.")
                sock.settimeout(timeout)
                sock.connect((mac, channel))

            sock.settimeout(0.25)
            self._socket = sock
            self._stop.clear()
            with self._lock:
                self._q = self._reference_q = None
                self._last_sample = self._last_error = None
                self._pitch_axis = _load_pitch_axis()

            self._send(SET_SPATIAL_AUDIO, b"\x01")
            self._send(SPATIAL_AUDIO_CONTROL, bytes([CTRL_ATTACH]))
            self._reader_thread = threading.Thread(target=self._read_loop, daemon=True, name="Buds2Tracking")
            self._reader_thread.start()
            return self
        except Exception:
            sock.close()
            self._socket = None
            raise

    def _send(self, msg_id: int, payload: bytes):
        if self._socket is None:
            raise RuntimeError("Not connected.")
        self._socket.sendall(_encode(msg_id, payload))

    def _read_loop(self):
        buf = bytearray()
        last_keepalive = time.monotonic()
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if now - last_keepalive >= self.keepalive_interval:
                    self._send(SPATIAL_AUDIO_CONTROL, bytes([CTRL_KEEPALIVE]))
                    last_keepalive = now
                try:
                    chunk = self._socket.recv(1024)
                except socket.timeout:
                    continue
                if not chunk:
                    raise ConnectionError("Earbuds closed the RFCOMM connection.")
                buf.extend(chunk)
                for msg_id, payload in _extract_frames(buf):
                    if msg_id != SPATIAL_AUDIO_DATA or not payload:
                        continue
                    kind, data = payload[0], payload[1:]
                    if kind == DATA_GRV and len(data) >= 8:
                        raw = struct.unpack_from("<4h", data)
                        q = _normalize(tuple(v / 10000.0 for v in raw))
                        with self._lock:
                            self._q = q
                            self._last_sample = time.monotonic()
                            if self._reference_q is None:
                                self._reference_q = q
                    elif kind == DATA_WEAR_ON:
                        with self._lock:
                            self._reference_q = self._q
        except Exception as exc:
            if not self._stop.is_set():
                with self._lock:
                    self._last_error = exc
                self._stop.set()

    def _get_q(self, max_age: float = 1.0):
        with self._lock:
            if self._last_error:
                raise ConnectionError(f"Tracking reader stopped: {self._last_error}")
            if self._socket is None:
                raise RuntimeError("Not connected.")
            q, stamp = self._q, self._last_sample
        if q is None:
            raise RuntimeError("No sensor sample yet. Put the earbuds in your ears and enable supported 360 Audio/head tracking.")
        if stamp is None or time.monotonic() - stamp > max_age:
            raise TimeoutError("Head-tracking sample is stale.")
        return q

    def get_accel(self) -> dict:
        """Return estimated gravity vector (m/s²), not raw linear acceleration."""
        gravity = _rotate(WORLD_UP, self._get_q())
        return {"x": gravity[0] * GRAVITY,
                "y": gravity[1] * GRAVITY,
                "z": gravity[2] * GRAVITY}

    def get_roll_pitch_yaw(self) -> dict:
        """Return roll, pitch and yaw in degrees relative to the reference pose."""
        q = self._get_q()
        with self._lock:
            ref = self._reference_q or q
            lat = self._pitch_axis

        # Head-direction yaw/pitch calculation from the supplied reference.
        nose = _normalize(_cross(lat, _rotate(WORLD_UP, ref)))
        start = _rotate(nose, _q_conj(ref))
        current = _rotate(nose, _q_conj(q))
        yaw = math.atan2(start[1]*current[2] - start[2]*current[1],
                         start[1]*current[1] + start[2]*current[2])
        pitch = math.asin(max(-1.0, min(1.0, current[0])))

        # Roll from relative quaternion.
        x, y, z, w = _normalize(_q_mul(_q_conj(ref), q))
        roll = math.atan2(2*(w*x + y*z), 1 - 2*(x*x + y*y))

        return {"roll": math.degrees(roll),
                "pitch": math.degrees(pitch),
                "yaw": math.degrees(yaw)}

    def recenter(self):
        """Make the current head pose the zero/reference pose."""
        q = self._get_q()
        with self._lock:
            self._reference_q = q

    def disconnect(self):
        """Detach the spatial sensor and close RFCOMM."""
        self._stop.set()
        sock = self._socket
        if sock is not None:
            try:
                self._send(SPATIAL_AUDIO_CONTROL, bytes([CTRL_DETACH]))
                self._send(SET_SPATIAL_AUDIO, b"\x00")
            except (OSError, RuntimeError):
                pass
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
            self._socket = None
        thread = self._reader_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.5)
        self._reader_thread = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.disconnect()