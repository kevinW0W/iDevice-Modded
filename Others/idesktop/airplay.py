"""Optional UxPlay receiver and H.264-to-MJPEG relay for LAN viewers."""
from __future__ import annotations

import io
import json
import logging
import os
from pathlib import Path
import queue
import re
import shutil
import socket
import subprocess
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


log = logging.getLogger("idesktop.airplay")
_START_CODE = b"\x00\x00\x00\x01"
_VIDEO_QUEUE_SIZE = 12


class H264RtpDepacketizer:
    def __init__(self) -> None:
        self._expected_sequence: int | None = None
        self._fragment: bytearray | None = None
        self._access_unit: list[bytes] = []

    def push(self, packet: bytes) -> bytes | None:
        if len(packet) < 12 or packet[0] >> 6 != 2 or packet[1] & 0x7F != 96:
            return None
        offset = 12 + (packet[0] & 0x0F) * 4
        if offset > len(packet):
            return None
        if packet[0] & 0x10:
            if offset + 4 > len(packet):
                return None
            offset += 4 + int.from_bytes(packet[offset + 2:offset + 4], "big") * 4
        end = len(packet)
        if packet[0] & 0x20:
            padding = packet[-1]
            if not padding or padding > end - offset:
                return None
            end -= padding
        if offset >= end:
            return None

        sequence = int.from_bytes(packet[2:4], "big")
        if self._expected_sequence is not None and sequence != self._expected_sequence:
            self._fragment = None
            self._access_unit.clear()
        self._expected_sequence = (sequence + 1) & 0xFFFF

        payload = packet[offset:end]
        nal_type = payload[0] & 0x1F
        if 1 <= nal_type <= 23:
            self._access_unit.append(payload)
        elif nal_type == 24:
            pos = 1
            while pos + 2 <= len(payload):
                size = int.from_bytes(payload[pos:pos + 2], "big")
                pos += 2
                if size == 0 or pos + size > len(payload):
                    self._access_unit.clear()
                    break
                self._access_unit.append(payload[pos:pos + size])
                pos += size
            if pos != len(payload):
                self._access_unit.clear()
        elif nal_type == 28 and len(payload) >= 2:
            start = bool(payload[1] & 0x80)
            finish = bool(payload[1] & 0x40)
            header = bytes([(payload[0] & 0xE0) | (payload[1] & 0x1F)])
            if start:
                self._fragment = bytearray(header + payload[2:])
            elif self._fragment is not None:
                self._fragment.extend(payload[2:])
            if finish and self._fragment is not None:
                self._access_unit.append(bytes(self._fragment))
                self._fragment = None
        else:
            self._access_unit.clear()
            self._fragment = None

        if not packet[1] & 0x80:
            return None
        if self._fragment is not None or not self._access_unit:
            self._access_unit.clear()
            self._fragment = None
            return None
        access_unit = b"".join(_START_CODE + nal for nal in self._access_unit)
        self._access_unit.clear()
        return access_unit


def _rtp_l16_to_s16le(packet: bytes) -> bytes | None:
    if len(packet) < 12 or packet[0] >> 6 != 2 or packet[1] & 0x7F != 96:
        return None
    offset = 12 + (packet[0] & 0x0F) * 4
    if offset > len(packet):
        return None
    if packet[0] & 0x10:
        if offset + 4 > len(packet):
            return None
        offset += 4 + int.from_bytes(packet[offset + 2:offset + 4], "big") * 4
    end = len(packet)
    if packet[0] & 0x20:
        padding = packet[-1]
        if not padding or padding > end - offset:
            return None
        end -= padding
    payload = packet[offset:end]
    if not payload or len(payload) % 4:
        return None
    pcm = bytearray(len(payload))
    pcm[0::2] = payload[1::2]
    pcm[1::2] = payload[0::2]
    return bytes(pcm)


def _h264_access_unit_has_idr(access_unit: bytes) -> bool:
    return any(
        nal and nal[0] & 0x1F == 5
        for nal in access_unit.split(_START_CODE)[1:]
    )


class _AirPlayHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = True

    def __init__(self, receiver: AirPlayReceiver) -> None:
        self.receiver = receiver
        super().__init__(("127.0.0.1", 0), _AirPlayRequestHandler)


class _AirPlayRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "iDesktopAirPlay"

    @property
    def receiver(self) -> AirPlayReceiver:
        return self.server.receiver

    def log_message(self, fmt: str, *args) -> None:
        log.debug("AirPlay relay %s %s", self.command, urlsplit(self.path).path)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/status":
            body = json.dumps(self.receiver.state()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/audio.bin":
            self._serve_audio()
            return
        if path != "/mjpeg":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        sequence = -1
        try:
            while not self.receiver._http_stopping.is_set():
                with self.receiver._frame_lock:
                    frame = self.receiver._latest_jpeg
                    current_sequence = self.receiver._frame_sequence
                if frame is not None and current_sequence != sequence:
                    self.wfile.write(
                        b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                        + str(len(frame)).encode()
                        + b"\r\n\r\n"
                        + frame
                        + b"\r\n"
                    )
                    self.wfile.flush()
                    sequence = current_sequence
                else:
                    self.receiver._http_stopping.wait(0.03)
        except OSError:
            pass

    def _serve_audio(self) -> None:
        subscriber: queue.Queue[bytes] = queue.Queue(maxsize=64)
        with self.receiver._audio_subscribers_lock:
            self.receiver._audio_subscribers.add(subscriber)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            while not self.receiver._http_stopping.is_set():
                try:
                    message = subscriber.get(timeout=0.25)
                except queue.Empty:
                    continue
                self.wfile.write(f"{len(message):X}\r\n".encode("ascii") + message + b"\r\n")
                self.wfile.flush()
        except OSError:
            pass
        finally:
            with self.receiver._audio_subscribers_lock:
                self.receiver._audio_subscribers.discard(subscriber)
            try:
                self.wfile.write(b"0\r\n\r\n")
            except OSError:
                pass


class AirPlayReceiver:
    def __init__(self, device_name: str, log_path: Path) -> None:
        self.device_name = device_name.strip() or "iPhone"
        ascii_name = unicodedata.normalize("NFKD", self.device_name).encode("ascii", "ignore").decode("ascii")
        ascii_name = " ".join(ascii_name.split())
        self.airplay_name = f"iDevice {ascii_name or 'iPhone'}"
        self.log_path = log_path
        self._lock = threading.RLock()
        self._frame_lock = threading.Lock()
        self._audio_subscribers_lock = threading.Lock()
        self._audio_subscribers: set[queue.Queue[bytes]] = set()
        self._process: subprocess.Popen | None = None
        self._log_file = None
        self._udp_socket: socket.socket | None = None
        self._audio_udp_socket: socket.socket | None = None
        self._receiver_thread: threading.Thread | None = None
        self._decoder_thread: threading.Thread | None = None
        self._audio_thread: threading.Thread | None = None
        self._video_access_units: queue.Queue[bytes] = queue.Queue(maxsize=_VIDEO_QUEUE_SIZE)
        self._video_waiting_for_idr = False
        self._receiver_stopping = threading.Event()
        self._http_stopping = threading.Event()
        self._latest_jpeg: bytes | None = None
        self._frame_sequence = 0
        self._last_frame_at = 0.0
        self._http_server = _AirPlayHTTPServer(self)
        self._http_thread = threading.Thread(
            target=self._http_server.serve_forever,
            name="idesktop-airplay-http",
            daemon=True,
        )
        self._http_thread.start()
        self.http_port = self._http_server.server_address[1]

    @staticmethod
    def _find_executable() -> Path:
        override = os.environ.get("IDESKTOP_UXPLAY")
        if override:
            executable = Path(override).expanduser()
            if executable.is_file():
                return executable
            raise RuntimeError(f"IDESKTOP_UXPLAY does not point to a file: {executable}")
        if os.name == "nt":
            bundled = Path(__file__).resolve().parents[1] / "uxplay" / "bin" / "uxplay.exe"
            if bundled.is_file():
                return bundled
        found = shutil.which("uxplay") or shutil.which("uxplay.exe")
        if found:
            return Path(found)
        if os.name == "nt":
            program_files = os.environ.get("ProgramFiles(x86)") or os.environ.get("ProgramFiles")
            if program_files:
                candidate = Path(program_files) / "uxplay-windows" / "_internal" / "bin" / "uxplay.exe"
                if candidate.is_file():
                    return candidate
            root = Path(os.environ.get("MSYS2_ROOT", r"C:\msys64"))
            for environment in ("ucrt64", "mingw64", "clang64"):
                candidate = root / environment / "bin" / "uxplay.exe"
                if candidate.is_file():
                    return candidate
        raise RuntimeError(
            "UxPlay was not found. Install UxPlay with its GStreamer runtime, "
            "or set IDESKTOP_UXPLAY to the uxplay executable."
        )

    def _runtime_environment(self, executable: Path) -> dict[str, str]:
        env = os.environ.copy()
        env["PATH"] = str(executable.parent) + os.pathsep + env.get("PATH", "")

        bundle_root = executable.parent.parent
        plugin_dir = bundle_root / "lib" / "gstreamer-1.0"
        if plugin_dir.is_dir():
            plugin_path = str(plugin_dir)
            env["GST_PLUGIN_PATH_1_0"] = plugin_path
            env["GST_PLUGIN_SYSTEM_PATH_1_0"] = plugin_path
            env["GST_PLUGIN_PATH"] = plugin_path
            env["GST_PLUGIN_SYSTEM_PATH"] = plugin_path
            env["GST_REGISTRY_1_0"] = str(self.log_path.parent / "gstreamer-registry.bin")
            env["GST_REGISTRY"] = env["GST_REGISTRY_1_0"]

        scanner = bundle_root / "libexec" / "gstreamer-1.0" / "gst-plugin-scanner.exe"
        if scanner.is_file():
            env["GST_PLUGIN_SCANNER_1_0"] = str(scanner)
            env["GST_PLUGIN_SCANNER"] = str(scanner)
        openssl_modules = bundle_root / "lib" / "ossl-modules"
        if openssl_modules.is_dir():
            env["OPENSSL_MODULES"] = str(openssl_modules)
        openssl_config = bundle_root / "etc" / "ssl" / "openssl.cnf"
        if openssl_config.is_file():
            env["OPENSSL_CONF"] = str(openssl_config)
        schemas = bundle_root / "share" / "glib-2.0" / "schemas"
        if schemas.is_dir():
            env["GSETTINGS_SCHEMA_DIR"] = str(schemas)
        return env

    def state(self) -> dict[str, str | bool]:
        with self._lock:
            process = self._process
            running = process is not None and process.poll() is None
            with self._frame_lock:
                has_frame = running and time.monotonic() - self._last_frame_at < 3.0
            return {
                "enabled": running,
                "has_frame": has_frame,
                "name": self.airplay_name,
            }

    @staticmethod
    def _ensure_vrtp_support(executable: Path, env: dict[str, str]) -> None:
        try:
            result = subprocess.run(
                [str(executable), "-h"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=5,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"Could not check UxPlay options: {error}") from error
        output = result.stdout or ""
        if "-vrtp" not in output:
            version = re.search(r"\bUxPlay\s+([\w.-]+)", output, re.IGNORECASE)
            version_note = f" {version.group(1)}" if version else ""
            raise RuntimeError(
                f"UxPlay{version_note} does not support the required -vrtp option. "
                "Install a build whose `uxplay -h` output lists -vrtp."
            )

    def start(self) -> None:
        with self._lock:
            if self._process is not None:
                if self._process.poll() is None:
                    return
                self.stop()
            executable = self._find_executable()
            env = self._runtime_environment(executable)
            self._ensure_vrtp_support(executable, env)
            try:
                import av

                av.CodecContext.create("h264", "r")
            except Exception as error:
                raise RuntimeError(f"H.264 decoding is unavailable in this Python environment: {error}") from error

            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            audio_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            receiver_thread = None
            decoder_thread = None
            audio_thread = None
            log_file = None
            try:
                try:
                    udp.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
                except OSError:
                    log.warning("Could not increase the AirPlay video receive buffer", exc_info=True)
                udp.bind(("127.0.0.1", 0))
                audio_udp.bind(("127.0.0.1", 0))
                udp_port = udp.getsockname()[1]
                audio_udp_port = audio_udp.getsockname()[1]
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                log_file = self.log_path.open("ab")
                video_pipeline = f"config-interval=1 ! udpsink host=127.0.0.1 port={udp_port}"
                audio_pipeline = f"pt=96 ! udpsink host=127.0.0.1 port={audio_udp_port}"
                args = [
                    str(executable),
                    "-n",
                    self.airplay_name,
                    "-vsync",
                    "no",
                    "-vrtp",
                    video_pipeline,
                    "-artp",
                    audio_pipeline,
                ]
                self._receiver_stopping.clear()
                self._udp_socket = udp
                self._audio_udp_socket = audio_udp
                self._latest_jpeg = None
                self._last_frame_at = 0.0
                self._video_access_units = queue.Queue(maxsize=_VIDEO_QUEUE_SIZE)
                self._video_waiting_for_idr = False
                receiver_thread = threading.Thread(
                    target=self._receive_h264,
                    name="idesktop-airplay-h264-rtp",
                    daemon=True,
                )
                decoder_thread = threading.Thread(
                    target=self._decode_h264,
                    name="idesktop-airplay-h264-decode",
                    daemon=True,
                )
                audio_thread = threading.Thread(
                    target=self._receive_audio,
                    name="idesktop-airplay-audio",
                    daemon=True,
                )
                self._receiver_thread = receiver_thread
                self._decoder_thread = decoder_thread
                self._audio_thread = audio_thread
                receiver_thread.start()
                decoder_thread.start()
                audio_thread.start()
                process = subprocess.Popen(
                    args,
                    stdin=subprocess.DEVNULL,
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    env=env,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                time.sleep(0.25)
                if process.poll() is not None:
                    raise RuntimeError(
                        f"UxPlay exited during startup (code {process.returncode}); see {self.log_path}."
                    )
            except Exception:
                self._receiver_stopping.set()
                udp.close()
                audio_udp.close()
                if receiver_thread is not None and receiver_thread.ident is not None:
                    receiver_thread.join(timeout=1)
                if decoder_thread is not None and decoder_thread.ident is not None:
                    decoder_thread.join(timeout=1)
                if audio_thread is not None and audio_thread.ident is not None:
                    audio_thread.join(timeout=1)
                if log_file is not None:
                    log_file.close()
                self._udp_socket = None
                self._audio_udp_socket = None
                self._receiver_thread = None
                self._decoder_thread = None
                self._audio_thread = None
                raise
            self._process = process
            self._log_file = log_file
            log.info("AirPlay receiver started as %s", self.airplay_name)

    def stop(self) -> None:
        with self._lock:
            process, udp, audio_udp, receiver_thread, decoder_thread, audio_thread, log_file = (
                self._process,
                self._udp_socket,
                self._audio_udp_socket,
                self._receiver_thread,
                self._decoder_thread,
                self._audio_thread,
                self._log_file,
            )
            self._process = None
            self._udp_socket = None
            self._audio_udp_socket = None
            self._receiver_thread = None
            self._decoder_thread = None
            self._audio_thread = None
            self._log_file = None
            self._receiver_stopping.set()
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            except OSError:
                if process.poll() is None:
                    raise
        if udp is not None:
            udp.close()
        if audio_udp is not None:
            audio_udp.close()
        if receiver_thread is not None:
            receiver_thread.join(timeout=2)
        if decoder_thread is not None:
            decoder_thread.join(timeout=2)
        if audio_thread is not None:
            audio_thread.join(timeout=2)
        if log_file is not None:
            log_file.close()
        if process is not None:
            log.info("AirPlay receiver stopped")

    def close(self) -> None:
        self.stop()
        self._http_stopping.set()
        self._http_server.shutdown()
        self._http_server.server_close()
        self._http_thread.join(timeout=2)

    def _receive_h264(self) -> None:
        depacketizer = H264RtpDepacketizer()
        udp = self._udp_socket
        if udp is None:
            return
        udp.settimeout(0.5)
        while not self._receiver_stopping.is_set():
            try:
                packet, _ = udp.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                if not self._receiver_stopping.is_set():
                    log.exception("AirPlay RTP receive socket failed")
                return
            access_unit = depacketizer.push(packet)
            if access_unit is None:
                continue
            has_idr = _h264_access_unit_has_idr(access_unit)
            if self._video_waiting_for_idr:
                if not has_idr:
                    continue
                self._video_waiting_for_idr = False
            try:
                self._video_access_units.put_nowait(access_unit)
            except queue.Full:
                self._video_waiting_for_idr = True
                log.warning("AirPlay video decoder fell behind; waiting for the next keyframe")

    def _decode_h264(self) -> None:
        try:
            import av
        except ImportError:
            log.exception("PyAV is required for the AirPlay H.264 relay")
            return
        decoder = av.CodecContext.create("h264", "r")
        while not self._receiver_stopping.is_set():
            try:
                access_unit = self._video_access_units.get(timeout=0.25)
            except queue.Empty:
                continue
            try:
                decoded = decoder.decode(av.Packet(access_unit))
            except av.error.FFmpegError:
                log.debug("AirPlay H.264 decoder rejected an access unit", exc_info=True)
                continue
            for frame in decoded:
                try:
                    image = frame.to_image()
                    output = io.BytesIO()
                    image.save(output, format="JPEG", quality=84)
                except Exception:
                    log.exception("Could not encode an AirPlay frame as JPEG")
                    continue
                with self._frame_lock:
                    self._latest_jpeg = output.getvalue()
                    self._frame_sequence += 1
                    self._last_frame_at = time.monotonic()

    def _receive_audio(self) -> None:
        udp = self._audio_udp_socket
        if udp is None:
            return
        udp.settimeout(0.5)
        while not self._receiver_stopping.is_set():
            try:
                packet, _ = udp.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                if not self._receiver_stopping.is_set():
                    log.exception("AirPlay audio RTP receive socket failed")
                return
            pcm = _rtp_l16_to_s16le(packet)
            if pcm is not None:
                self._broadcast_audio_pcm(pcm)

    def _broadcast_audio_pcm(self, pcm: bytes) -> None:
        if not pcm:
            return
        message = len(pcm).to_bytes(4, "big") + pcm
        with self._audio_subscribers_lock:
            subscribers = tuple(self._audio_subscribers)
        for subscriber in subscribers:
            if subscriber.full():
                try:
                    subscriber.get_nowait()
                except queue.Empty:
                    pass
            try:
                subscriber.put_nowait(message)
            except queue.Full:
                pass
