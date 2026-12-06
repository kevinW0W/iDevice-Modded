"""Native iOS 27+ mirroring: pymobiledevice3's CoreDevice screen stream with our layer on top.

Runs `pymobiledevice3 developer core-device display serve-web` in-process after patching it:
  * AAC-ELD audio decoded with FFmpeg (PyAV) - upstream only supports macOS AudioToolbox.
  * Viewer page gets a phone-first layout, wheel scrolling, system gestures, clipboard sync on,
    and pinch-to-zoom (Ctrl+wheel), which goes to WebDriverAgent because the native HID
    digitizer is single-touch.

Usage: python -m idesktop.native --port 8080 [--wda-port 8100] -- <pymobiledevice3 device args>
"""
from __future__ import annotations

import argparse
from collections.abc import Callable
import http.client
import hmac
import ipaddress
import json
import logging
import re
import secrets
import socket
import ssl
import sys
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .airplay import AirPlayReceiver

log = logging.getLogger("idesktop.native")
LAN_SHARE_PORT = 67 if sys.platform == "win32" else 6700
LAN_SHARE_COOKIE = "idesktop_share"
LAN_SHARE_MAX_BODY = 32 * 1024 * 1024


# ---------------------------------------------------------------------------- audio
class FFmpegAACELDDecoder:
    """Drop-in for pymobiledevice3's AudioToolbox decoder: one AAC-ELD AU -> s16le 48 kHz stereo PCM."""

    # The device's cookie (F8 E6 40 00) says frameLengthFlag=0 (512-sample frames) but the stream
    # is 480-sample ELD; AudioToolbox upstream pins 480 by hand. FFmpeg trusts the ASC, so flip the bit.
    ASC_480 = bytes([0xF8, 0xE6, 0x50, 0x00])
    SILENCE = bytes(480 * 4)

    def __init__(self, magic_cookie: bytes = b"") -> None:
        import av
        self._av = av
        self.ctx = av.CodecContext.create("aac", "r")
        self.ctx.extradata = self.ASC_480
        # FFmpeg's ER-AAC (ELD) path never fills in the output layout/rate itself, so every frame
        # fails its "invalid frame" sanity check (AVERROR_BUG) unless they are preset here.
        self.ctx.layout = "stereo"
        self.ctx.sample_rate = 48000
        self.ctx.open()
        self.res = av.AudioResampler(format="s16", layout="stereo", rate=48000)
        self._logged = False

    _dumped = 0

    def decode(self, au: bytes) -> bytes:
        import os
        dump = os.environ.get("IDESKTOP_AUDIO_DUMP")
        if dump and len(au) > 4 and FFmpegAACELDDecoder._dumped < 1500:
            FFmpegAACELDDecoder._dumped += 1
            with open(dump, "ab") as f:
                f.write(len(au).to_bytes(4, "big") + au)
        try:
            return self._decode(au)
        except Exception as e:
            if FFmpegAACELDDecoder._dumped < 400:
                FFmpegAACELDDecoder._dumped += 1
                log.warning("audio decode error %s: %s (len %d, head %s)", type(e).__name__, e, len(au), au[:12].hex())
            raise

    def _decode(self, au: bytes) -> bytes:
        if len(au) <= 4:  # the encoder's tiny "nothing playing" frames
            return self.SILENCE
        out = bytearray()
        for frame in self.ctx.decode(self._av.Packet(au)):
            if not self._logged:
                log.info("audio: FFmpeg AAC-ELD %d samples/frame @ %d Hz, %s",
                         frame.samples, frame.sample_rate, frame.layout.name)
                self._logged = True
            for r in self.res.resample(frame):
                out += bytes(r.planes[0])[: r.samples * 4]
        return bytes(out)


# ---------------------------------------------------------------------------- viewer layer
from . import viewer_layer  # HEAD_INJECT / BODY_INJECT live there (hot-reloaded)



class _Automation:
    """WebDriverAgent on/off. While it runs iOS shows its "Automation Running" overlay, and holding
    both volume buttons ends it - so that's honoured as "off" instead of relaunching, and the
    viewer can switch it on/off too. The choice is remembered in the config ("automation")."""
    available = False   # a WDA bundle is known
    wanted = True
    running = False
    run_task = None
    changed = None      # asyncio.Event, created on the stream's loop

    @classmethod
    def load(cls) -> None:
        from . import device
        cls.wanted = bool(device.load_config().get("automation", True))

    @classmethod
    def set(cls, on: bool) -> None:
        from . import device
        cls.wanted = on
        cfg = device.load_config()
        cfg["automation"] = on
        device.save_config(cfg)
        if cls.changed is not None:
            cls.changed.set()
        if not on and cls.run_task is not None:
            cls.run_task.cancel()   # ends the XCUITest session -> iOS removes the overlay

    @classmethod
    async def stop_then_exit(cls, code: int) -> None:
        """Stop AirPlay and end the WDA runner before exiting.

        This uses os._exit after ending the runner, so normal atexit handlers won't run.
        """
        import asyncio
        import os
        receiver = AIRPLAY_RECEIVER
        if receiver is not None:
            try:
                receiver.close()
            except Exception:
                log.exception("Could not stop the AirPlay receiver before exiting")
        task = cls.run_task
        if task is not None and not task.done():
            log.info("stopping WebDriverAgent before exiting")
            # Ending the XCUITest session alone leaves iOS to wind the runner down in its own time
            # (the notice lingered); killing the runner process makes iOS drop it at once.
            try:
                await asyncio.wait_for(cls._kill_runner(), 3)
            except Exception as e:
                log.info("could not kill the WebDriverAgent runner: %s: %s", type(e).__name__, e)
            task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(asyncio.gather(task, return_exceptions=True)), 1.5)
            except Exception:
                pass
        os._exit(code)

    server = None   # the stream server, for its tunnel (set by _keep_wda_running)

    @classmethod
    async def _kill_runner(cls) -> None:
        """SIGKILL the WebDriverAgent runner app on the phone (CoreDevice appservice)."""
        from pymobiledevice3.remote.core_device.app_service import AppServiceService

        def mentions_runner(v) -> bool:
            if isinstance(v, dict):
                return any(mentions_runner(x) for x in v.values())
            if isinstance(v, (list, tuple)):
                return any(mentions_runner(x) for x in v)
            return isinstance(v, str) and "WebDriverAgentRunner" in v

        async with AppServiceService(cls.server._rsd) as svc:
            for p in await svc.list_processes():
                pid = p.get("processIdentifier")
                if pid and mentions_runner(p):
                    log.info("killing WebDriverAgent runner (pid %s) on the phone", pid)
                    await svc.send_signal_to_process(int(pid), 9)

    @classmethod
    def state(cls) -> dict:
        state = {"available": cls.available, "wanted": cls.wanted, "running": cls.running}
        if SHARE_MANAGER is not None:
            state["share_wda_video"] = bool(SHARE_MANAGER.state()["wda_video"])
        return state


async def _keep_wda_running(server, bundle: str) -> None:
    """Run the WDA XCUITest runner on the stream's own tunnel (a second tunnel to the same phone
    tears the first one down). Relaunch it after a failure; leave it off when the user stopped it
    on the phone (it had been running fine) or switched it off in the viewer."""
    import asyncio
    from pymobiledevice3.services.dvt.testmanaged.xcuitest import TestConfig, XCUITestService

    A = _Automation
    A.available, A.changed, A.server = True, asyncio.Event(), server
    loop = asyncio.get_running_loop()
    while True:
        if not A.wanted:
            A.running = False
            A.changed.clear()
            await A.changed.wait()
            continue
        provider = server._rsd  # re-read: the server swaps in a fresh tunnel after reconnects
        t0 = loop.time()
        try:
            cfg = await TestConfig.create_for(provider, runner_bundle_id=bundle)
            log.info("launching WebDriverAgent (%s) on the stream tunnel", bundle)
            A.run_task = asyncio.create_task(XCUITestService(provider).run(cfg))
            A.running = True
            try:
                await A.run_task
            except asyncio.CancelledError:
                if A.run_task.cancelled() and not A.wanted:
                    log.info("WebDriverAgent switched off from the viewer")
                    continue
                raise
            finally:
                A.running, A.run_task = False, None
            if A.wanted and loop.time() - t0 > 20:
                log.info("WebDriverAgent was stopped on the phone; leaving automation off")
                A.set(False)
                continue
            log.warning("WebDriverAgent runner exited; relaunching")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("WebDriverAgent runner failed: %s: %s; retrying in 5s", type(e).__name__, e)
        await asyncio.sleep(5)


async def _audio_watchdog(server) -> None:
    """Restart the audio session when its RTP stops. iOS sends tiny packets even for silence, but
    ends the session during a call without telling us; upstream then believes it's still running
    and the PC stays silent after the call. Restarting fails (code 9022) until the call is over,
    so keep trying with a back-off."""
    import asyncio

    loop = asyncio.get_running_loop()
    last, quiet_since = -1, None
    while True:
        await asyncio.sleep(2)
        if not server._audio_subscribers or server._audio_service is None:
            last, quiet_since = -1, None
            continue
        n = server._audio_rtp_packets_received
        if n != last:
            last, quiet_since = n, None
            continue
        quiet_since = quiet_since or loop.time()
        if loop.time() - quiet_since < 6:
            continue
        log.info("audio went quiet; restarting the audio session")
        try:
            await server._stop_audio_stream()
            await server._ensure_audio_stream()
        except Exception as e:
            log.info("audio restart not possible yet (%s); retrying", type(e).__name__)
            await asyncio.sleep(6)
        last, quiet_since = -1, None


def _share_target(path: str, ports: dict[str, int]) -> tuple[int, str]:
    """Resolve only the viewer's known local services; never accept an upstream host from a client."""
    split = urlsplit(path)
    if unquote(split.path) != split.path:
        raise ValueError("Encoded paths are not supported.")
    for prefix, service in (
        ("/__idesktop/ext", "ext"),
        ("/__idesktop/ctl", "ctl"),
        ("/__idesktop/mjpeg", "mjpeg"),
        ("/__idesktop/airplay", "airplay"),
    ):
        if split.path == prefix or split.path.startswith(prefix + "/"):
            remainder = split.path[len(prefix):] or "/"
            segments = remainder.strip("/").split("/")
            if service == "ext" and segments[0] == "window":
                raise PermissionError("Host window controls are unavailable from a shared viewer.")
            if service == "ctl" and remainder in ("/share", "/shutdown"):
                raise PermissionError("Host sharing controls are unavailable from a shared viewer.")
            upstream_path = remainder + (("?" + split.query) if split.query else "")
            return ports[service], upstream_path
    if split.path.startswith("/__idesktop/"):
        raise FileNotFoundError("Unknown shared-viewer service path.")
    viewer_path = split.path or "/"
    return ports["viewer"], viewer_path + (("?" + split.query) if split.query else "")


def _rewrite_shared_html(body: bytes, ports: dict[str, int]) -> bytes:
    for service in ("ext", "ctl", "mjpeg", "airplay"):
        old = re.escape(f"http://127.0.0.1:{ports[service]}".encode())
        body = re.sub(old + rb"(?=[/?#'\"\s);]|$)", f"/__idesktop/{service}".encode(), body)
    marker = b"</head>"
    if marker in body:
        body = body.replace(marker, b'<meta name="idesktop-shared-viewer" content="true">' + marker, 1)
    return body


_IOS_12_USER_AGENT = re.compile(r"\b(?:iPhone|iPad|iPod)\b.*?\bOS 12(?:[_\d]+)*\b", re.IGNORECASE)


def _uses_ios12_legacy_viewer(user_agent: str) -> bool:
    return bool(_IOS_12_USER_AGENT.search(user_agent))


def _legacy_shared_viewer_html() -> bytes:
    return b"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="idesktop-shared-viewer" content="true">
<title>iDesktop legacy viewer</title>
<style>
html,body{height:100%;margin:0;background:#090b10;color:#f4f6fb;font:16px -apple-system,BlinkMacSystemFont,sans-serif}
body{display:flex;flex-direction:column;overflow:hidden}
header{padding:10px 14px;background:#151923}
h1{font-size:17px;margin:0 0 4px}
#status{font-size:13px;color:#b8c2d2;margin:0}
#stage{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;background:#000}
#screen{display:block;max-width:100%;max-height:100%;width:auto;height:auto;touch-action:none}
</style></head>
<body><header><h1>iDesktop - low-bandwidth viewer</h1>
<p id="status">Starting the compatible screen feed...</p></header>
<main id="stage"><img id="screen" alt="iPhone screen"></main>
<script>
(function(){
  var status=document.getElementById('status');
  var screen=document.getElementById('screen');
  var queue=[],sending=false,active=false,last={x:0,y:0},lastMove=0;
  function show(message){status.textContent=message;}
  function processQueue(){
    if(sending||!queue.length)return;
    sending=true;
    var point=queue.shift(),request=new XMLHttpRequest();
    request.open('POST','/touch',true);
    request.setRequestHeader('Content-Type','application/json');
    request.onreadystatechange=function(){
      if(request.readyState!==4)return;
      sending=false;
      if(request.status&&request.status!==200)show('Touch control failed ('+request.status+').');
      processQueue();
    };
    request.onerror=function(){sending=false;show('Touch control disconnected.');processQueue();};
    request.send(JSON.stringify(point));
  }
  function sendTouch(type,point){
    var value={type:type,x:point.x,y:point.y};
    if(type==='contact'&&queue.length&&queue[queue.length-1].type==='contact')
      queue[queue.length-1]=value;
    else queue.push(value);
    processQueue();
  }
  function coordinates(touch){
    var rect=screen.getBoundingClientRect();
    if(!rect.width||!rect.height)return last;
    return {
      x:Math.max(0,Math.min(65535,Math.round((touch.clientX-rect.left)/rect.width*65535))),
      y:Math.max(0,Math.min(65535,Math.round((touch.clientY-rect.top)/rect.height*65535)))
    };
  }
  function release(touch){
    if(!active)return;
    if(touch)last=coordinates(touch);
    active=false;
    sendTouch('release',last);
  }
  screen.addEventListener('touchstart',function(event){
    event.preventDefault();
    if(event.touches.length!==1){release(event.changedTouches[0]);return;}
    active=true;last=coordinates(event.changedTouches[0]);lastMove=0;
    sendTouch('contact',last);
  },false);
  screen.addEventListener('touchmove',function(event){
    if(!active)return;
    event.preventDefault();
    if(event.touches.length!==1){release(event.changedTouches[0]);return;}
    var now=Date.now();
    if(now-lastMove<45)return;
    lastMove=now;last=coordinates(event.changedTouches[0]);sendTouch('contact',last);
  },false);
  screen.addEventListener('touchend',function(event){event.preventDefault();release(event.changedTouches[0]);},false);
  screen.addEventListener('touchcancel',function(event){release(event.changedTouches[0]);},false);
  window.addEventListener('blur',function(){release(null);},false);
  screen.onload=function(){show('Connected. Tap or drag on the screen to control the iPhone.');};
  screen.onerror=function(){show('The compatible screen feed stopped. Reload this page to retry.');};
  var request=new XMLHttpRequest();
  request.open('POST','/__idesktop/ext/mjpeg',true);
  request.setRequestHeader('Content-Type','application/json');
  request.onreadystatechange=function(){
    if(request.readyState!==4)return;
    if(request.status!==200){
      show(request.status===503?'WebDriverAgent is unavailable; the compatible screen feed cannot start.':
        request.status===403?'Enable WDA Video support in the host Share IP settings to use this feed.':
        'Could not start the compatible screen feed ('+request.status+').');
      return;
    }
    screen.src='/__idesktop/mjpeg/?legacy='+Date.now();
  };
  request.onerror=function(){show('Could not reach iDesktop to start the screen feed.');};
  request.send('{}');
})();
</script></body></html>"""


def _local_ipv4() -> str:
    candidates: list[str] = []
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))
        candidates.append(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    try:
        candidates.extend(
            result[4][0] for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        )
    except OSError:
        pass
    addresses = list(dict.fromkeys(candidates))
    for prefer_private in (True, False):
        for value in addresses:
            address = ipaddress.IPv4Address(value)
            if address.is_loopback or address.is_link_local:
                continue
            if address.is_private == prefer_private:
                return str(address)
    raise RuntimeError("No active IPv4 network address was found. Connect this PC to a local network and try again.")


class LanShareManager:
    def __init__(
        self,
        ports: dict[str, int],
        ssl_context_factory: Callable[[], ssl.SSLContext],
        port: int = LAN_SHARE_PORT,
        airplay: AirPlayReceiver | None = None,
    ) -> None:
        self.ports = ports
        self.ssl_context_factory = ssl_context_factory
        self.port = port
        self.airplay = airplay
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._token: str | None = None
        self._allow_public = False
        self._wda_video = False
        self._url: str | None = None
        self._client_sockets: set[socket.socket] = set()
        self._upstream_connections: set[http.client.HTTPConnection] = set()

    def state(self) -> dict[str, str | bool | None]:
        with self._lock:
            state: dict[str, str | bool | None] = {
                "enabled": self._server is not None,
                "public": self._server is not None and self._allow_public,
                "wda_video": self._server is not None and self._wda_video,
                "url": self._url,
                "airplay": bool(self.airplay and self.airplay.state()["enabled"]),
            }
            if self.airplay:
                state["airplay_name"] = self.airplay.airplay_name
            return state

    def accepts(self, token: str | None) -> bool:
        with self._lock:
            active = self._token
            return bool(active and token and hmac.compare_digest(active, token))

    def allows_public_access(self) -> bool:
        with self._lock:
            return self._server is not None and self._allow_public

    def register_client(self, connection: socket.socket) -> bool:
        with self._lock:
            if self._server is None or (self._token is None and not self._allow_public):
                return False
            self._client_sockets.add(connection)
            return True

    def unregister_client(self, connection: socket.socket) -> None:
        with self._lock:
            self._client_sockets.discard(connection)

    def register_upstream(self, connection: http.client.HTTPConnection) -> bool:
        with self._lock:
            if self._server is None or (self._token is None and not self._allow_public):
                return False
            self._upstream_connections.add(connection)
            return True

    def unregister_upstream(self, connection: http.client.HTTPConnection) -> None:
        with self._lock:
            self._upstream_connections.discard(connection)

    def start(self, allow_public: bool = False, allow_wda_video: bool = False) -> str:
        with self._lock:
            if self._server is not None:
                if self._url is None:
                    raise RuntimeError("LAN sharing is active without a share URL.")
                return self._url
            ip = _local_ipv4()
            token = None if allow_public else secrets.token_urlsafe(32)
            server = None
            try:
                context = self.ssl_context_factory()
                server = _LanShareHTTPServer(self, self.port)
                self.port = server.server_address[1]
                server.socket = context.wrap_socket(server.socket, server_side=True)
                thread = threading.Thread(target=server.serve_forever, name="idesktop-lan-share", daemon=True)
                self._server = server
                self._thread = thread
                self._token = token
                self._allow_public = allow_public
                self._wda_video = allow_wda_video
                thread.start()
                self._url = f"https://{ip}:{self.port}/" + (f"?token={token}" if token else "")
                log.info("LAN browser sharing started on https://%s:%d", ip, self.port)
                return self._url
            except OSError as e:
                self._server = None
                self._thread = None
                self._token = None
                self._allow_public = False
                self._wda_video = False
                self._url = None
                if server is not None:
                    server.server_close()
                log.warning("LAN share could not bind TCP port %d: %s", self.port, e)
                raise RuntimeError(f"TCP port {self.port} is unavailable or reserved: {e}") from e
            except Exception:
                self._server = None
                self._thread = None
                self._token = None
                self._allow_public = False
                self._wda_video = False
                self._url = None
                if server is not None:
                    server.server_close()
                raise

    def set_public_access(self, allow_public: bool) -> str:
        with self._lock:
            if self._server is None or self._url is None:
                raise RuntimeError("LAN sharing is not active.")
            if self._allow_public == allow_public:
                return self._url
            host = urlsplit(self._url).hostname
            if not host:
                raise RuntimeError("LAN sharing has an invalid access URL.")
            self._token = None if allow_public else secrets.token_urlsafe(32)
            self._allow_public = allow_public
            self._url = f"https://{host}:{self.port}/" + (
                f"?token={self._token}" if self._token else ""
            )
            updated_url = self._url
            client_sockets = tuple(self._client_sockets)
            upstream_connections = tuple(self._upstream_connections)
            self._client_sockets.clear()
            self._upstream_connections.clear()
        for connection in upstream_connections:
            upstream_socket = connection.sock
            if upstream_socket is not None:
                try:
                    upstream_socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            connection.close()
        for connection in client_sockets:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
        return updated_url

    def set_wda_video_support(self, enabled: bool) -> None:
        with self._lock:
            if self._server is None:
                raise RuntimeError("LAN sharing is not active.")
            self._wda_video = enabled

    def stop(self) -> None:
        with self._lock:
            server, thread = self._server, self._thread
            client_sockets = tuple(self._client_sockets)
            upstream_connections = tuple(self._upstream_connections)
            self._server = None
            self._thread = None
            self._token = None
            self._allow_public = False
            self._wda_video = False
            self._url = None
            self._client_sockets.clear()
            self._upstream_connections.clear()
        if server is not None:
            server.shutdown()
            server.server_close()
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=3)
            log.info("LAN browser sharing stopped")
        for connection in upstream_connections:
            upstream_socket = connection.sock
            if upstream_socket is not None:
                try:
                    upstream_socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            connection.close()
        for connection in client_sockets:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
        if self.airplay is not None:
            self.airplay.stop()


class _LanShareHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = True

    def __init__(self, manager: LanShareManager, port: int) -> None:
        self.manager = manager
        super().__init__(("0.0.0.0", port), _LanShareRequestHandler)


class _LanShareRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "iDesktopLAN"
    _hop_headers = {
        "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
        "te", "trailers", "transfer-encoding", "upgrade",
    }

    @property
    def manager(self) -> LanShareManager:
        return self.server.manager

    def log_message(self, fmt: str, *args) -> None:
        log.info("LAN share %s %s", self.command, urlsplit(self.path).path)

    def setup(self) -> None:
        super().setup()
        self._client_registered = self.manager.register_client(self.connection)

    def handle(self) -> None:
        if self._client_registered:
            super().handle()

    def finish(self) -> None:
        try:
            try:
                super().finish()
            except OSError:
                if self.manager.state()["enabled"]:
                    raise
        finally:
            self.manager.unregister_client(self.connection)

    def _send_json_error(self, code: int, message: str) -> None:
        body = json.dumps({"error": message}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def _authorized(self) -> bool:
        if self.manager.allows_public_access():
            return True
        split = urlsplit(self.path)
        query_token = parse_qs(split.query).get("token", [])
        if split.path == "/" and query_token and self.manager.accepts(query_token[0]):
            self.send_response(303)
            self.send_header(
                "Set-Cookie",
                f"{LAN_SHARE_COOKIE}={query_token[0]}; Path=/; Secure; HttpOnly; SameSite=Strict",
            )
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return False
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            self._send_json_error(403, "This LAN share link is invalid or has expired.")
            return False
        morsel = cookies.get(LAN_SHARE_COOKIE)
        if morsel and self.manager.accepts(morsel.value):
            return True
        self._send_json_error(403, "This LAN share link is invalid or has expired.")
        return False

    def _proxy(self) -> None:
        if not self._authorized():
            return
        path = urlsplit(self.path).path
        is_wda_video_request = (
            path == "/__idesktop/ext/mjpeg"
            or path == "/__idesktop/mjpeg"
            or path.startswith("/__idesktop/mjpeg/")
        )
        if is_wda_video_request and not self.manager.state()["wda_video"]:
            self._send_json_error(403, "WDA Video support is disabled for this share.")
            return
        try:
            target_port, target_path = _share_target(self.path, self.manager.ports)
        except PermissionError as e:
            self._send_json_error(403, str(e))
            return
        except (FileNotFoundError, ValueError) as e:
            self._send_json_error(404, str(e))
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json_error(400, "Invalid request body length.")
            return
        if length < 0:
            self._send_json_error(400, "Invalid request body length.")
            return
        if length > LAN_SHARE_MAX_BODY:
            self._send_json_error(413, "Request body exceeds the 32 MB limit.")
            return
        if self.headers.get("Transfer-Encoding"):
            self._send_json_error(501, "Chunked request bodies are not supported.")
            return
        body = self.rfile.read(length) if length else None
        if body is not None and len(body) != length:
            self._send_json_error(400, "Request body ended before its declared length.")
            return

        headers = {
            name: value for name, value in self.headers.items()
            if name.lower() not in self._hop_headers
            and name.lower() not in ("host", "cookie", "authorization", "origin", "accept-encoding")
        }
        connection = http.client.HTTPConnection("127.0.0.1", target_port)
        if not self.manager.register_upstream(connection):
            connection.close()
            return
        response_started = False
        try:
            connection.request(self.command, target_path, body=body, headers=headers)
            response = connection.getresponse()
            content_type = response.getheader("Content-Type", "")
            is_html = (
                self.command == "GET"
                and target_port == self.manager.ports["viewer"]
                and content_type.lower().startswith("text/html")
            )
            html_body = response.read() if is_html else None
            if html_body is not None:
                if _uses_ios12_legacy_viewer(self.headers.get("User-Agent", "")):
                    html_body = _legacy_shared_viewer_html()
                else:
                    html_body = _rewrite_shared_html(html_body, self.manager.ports)

            self.send_response(response.status, response.reason)
            for name, value in response.getheaders():
                lower = name.lower()
                if lower in self._hop_headers or (is_html and lower == "content-length"):
                    continue
                self.send_header(name, value)
            if html_body is not None:
                self.send_header("Content-Length", str(len(html_body)))
            self.send_header("Connection", "close")
            self.end_headers()
            response_started = True
            self.close_connection = True
            if self.command != "HEAD" and response.status not in (204, 304):
                if html_body is not None:
                    self.wfile.write(html_body)
                else:
                    # read() waits to fill its request size on live streams; read1 forwards available data.
                    while chunk := response.read1(8192):
                        self.wfile.write(chunk)
                        self.wfile.flush()
        except (OSError, http.client.HTTPException, ValueError) as e:
            if self.manager.state()["enabled"]:
                log.warning("LAN share proxy failed for %s: %s", urlsplit(self.path).path, e)
            else:
                log.debug("LAN share request ended during shutdown: %s", e)
            if not response_started:
                self._send_json_error(502, "Could not reach the local viewer service.")
        finally:
            connection.close()
            self.manager.unregister_upstream(connection)

    do_GET = _proxy
    do_HEAD = _proxy
    do_POST = _proxy

    def do_OPTIONS(self) -> None:
        if not self._authorized():
            return
        self.send_response(204)
        self.send_header("Allow", "GET, HEAD, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def do_PUT(self) -> None:
        self._send_json_error(405, "Method not allowed.")

    do_DELETE = do_PUT


async def _control_server(port: int) -> None:
    """Tiny HTTP endpoint for the viewer: GET/POST /automation (CORS, text/plain JSON body)."""
    import asyncio

    async def handle(reader, writer) -> None:
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
            lines = head.decode("latin-1").split("\r\n")
            method, path = (lines[0].split() + ["", ""])[:2]
            length = next((int(l.split(":", 1)[1]) for l in lines[1:] if l.lower().startswith("content-length:")), 0)
            body = await reader.readexactly(length) if length else b""
            route = path.split("?")[0]
            if route == "/automation" and method == "POST":
                _Automation.set(bool(json.loads(body or b"{}").get("on")))
            if route == "/disconnect" and method == "POST":
                # End the stream (and WDA) but keep the window: the launcher waits for /reconnect.
                log.info("disconnect requested from the viewer")
                asyncio.get_running_loop().call_later(
                    0.3, lambda: asyncio.ensure_future(_Automation.stop_then_exit(DISCONNECT_EXIT)))
            if route == "/shutdown" and method == "POST":
                # The launcher is quitting (window closed): stop Automation on the phone first.
                log.info("shutdown requested by the launcher")
                asyncio.get_running_loop().call_later(
                    0.1, lambda: asyncio.ensure_future(_Automation.stop_then_exit(0)))
            if route == "/share":
                manager = SHARE_MANAGER
                try:
                    if manager is None:
                        raise RuntimeError("LAN sharing is unavailable.")
                    if method == "POST":
                        request = json.loads(body or b"{}")
                        if not isinstance(request, dict) or not isinstance(request.get("enabled"), bool):
                            raise ValueError("The enabled field must be true or false.")
                        allow_public = request.get("allow_public", False)
                        if not isinstance(allow_public, bool):
                            raise ValueError("The allow_public field must be true or false.")
                        allow_h264 = request.get("allow_h264", bool(manager.state()["airplay"]))
                        if not isinstance(allow_h264, bool):
                            raise ValueError("The allow_h264 field must be true or false.")
                        allow_wda_video = request.get("allow_wda_video", bool(manager.state()["wda_video"]))
                        if not isinstance(allow_wda_video, bool):
                            raise ValueError("The allow_wda_video field must be true or false.")
                        if request["enabled"]:
                            if allow_h264 and manager.airplay is None:
                                raise RuntimeError("The AirPlay receiver is unavailable.")
                            airplay_started = bool(allow_h264 and not manager.state()["airplay"])
                            if airplay_started:
                                manager.airplay.start()
                            try:
                                if manager.state()["enabled"]:
                                    manager.set_public_access(allow_public)
                                    manager.set_wda_video_support(allow_wda_video)
                                else:
                                    manager.start(
                                        allow_public=allow_public,
                                        allow_wda_video=allow_wda_video,
                                    )
                            except Exception:
                                if airplay_started and manager.airplay is not None:
                                    manager.airplay.stop()
                                raise
                            if not allow_h264 and manager.airplay is not None:
                                manager.airplay.stop()
                        else:
                            manager.stop()
                    elif method != "GET":
                        raise ValueError("Only GET and POST are supported.")
                    code = "200 OK"
                    out = json.dumps(manager.state()).encode()
                except ValueError as e:
                    code = "400 Bad Request"
                    out = json.dumps({"error": str(e)}).encode()
                except (OSError, RuntimeError) as e:
                    code = "503 Service Unavailable"
                    out = json.dumps({"error": str(e)}).encode()
                writer.write(f"HTTP/1.1 {code}\r\nAccess-Control-Allow-Origin: *\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {len(out)}\r\nConnection: close\r\n\r\n".encode() + out)
                await writer.drain()
                return
            code = "200 OK" if route in ("/automation", "/status", "/disconnect", "/shutdown") else "404 Not Found"
            if route == "/status":
                # iOS refuses to (re)start the stream during calls; upstream keeps retrying.
                now = time.time()
                out = json.dumps({"call_blocked": now - CALL_BLOCKED_AT < 45,
                                  # recent real stall (keyframe didn't help) or call block
                                  "stalled": now - max(STALLED_AT, CALL_BLOCKED_AT) < 45,
                                  "wda_mjpeg_age": (
                                      time.monotonic() - WDA_MJPEG_LAST_DATA
                                      if WDA_MJPEG_LAST_DATA else None
                                  )}).encode()
            else:
                out = json.dumps(_Automation.state()).encode()
            writer.write(f"HTTP/1.1 {code}\r\nAccess-Control-Allow-Origin: *\r\nContent-Type: application/json\r\n"
                         f"Content-Length: {len(out)}\r\nConnection: close\r\n\r\n".encode() + out)
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()

    srv = await asyncio.start_server(handle, "127.0.0.1", port)
    async with srv:
        await srv.serve_forever()


CTL_PORT = 0   # set in patch_screen_stream; the viewer page gets it via build_html
SHARE_MANAGER: LanShareManager | None = None
AIRPLAY_RECEIVER: AirPlayReceiver | None = None
# Changes every time the stream process starts. It's part of the page, so an open viewer's
# self-update check sees a "new page" after a reconnect and reloads - its old video connection
# died with the previous process.
BOOT_ID = str(int(time.time() * 1000))
MJPEG_PORT = 0   # local relay to WDA's MJPEG feed (device port 9100)
CALL_BLOCKED_AT = 0.0
STALLED_AT = 0.0        # last time a keyframe request failed to revive the video   # last time iOS refused the stream because of a call
WDA_MJPEG_LAST_DATA = 0.0


async def _wda_relay(server, port: int, device_port: int = 8100) -> None:
    """127.0.0.1:<port> -> WebDriverAgent on the phone, through the stream's own CoreDevice tunnel.

    The tunnel survives losing the cable (it carries on over Wi-Fi), a usbmux port forward does
    not; and with --userspace the tunnel only exists inside this process, so relay it here."""
    import asyncio

    async def pump(reader, writer, idle_timeout: float | None = None) -> None:
        try:
            while True:
                if idle_timeout is None:
                    data = await reader.read(65536)
                else:
                    data = await asyncio.wait_for(reader.read(65536), timeout=idle_timeout)
                if not data:
                    break
                if idle_timeout is not None:
                    global WDA_MJPEG_LAST_DATA
                    WDA_MJPEG_LAST_DATA = time.monotonic()
                writer.write(data)
                if idle_timeout is None:
                    await writer.drain()
                else:
                    await asyncio.wait_for(writer.drain(), timeout=idle_timeout)
        except asyncio.TimeoutError:
            log.warning("WDA MJPEG relay idle for %.0f seconds; closing it for retry", idle_timeout)
        except Exception as e:
            log.debug("WDA relay connection ended: %s", e)
        finally:
            try:
                writer.close()
            except Exception:
                pass

    async def handle(creader, cwriter) -> None:
        try:
            rsd = server._rsd  # re-read: rebound after reconnects
            opener = getattr(rsd, "open_connection", None) or asyncio.open_connection
            dreader, dwriter = await opener(rsd.service.address[0], device_port)
        except Exception as e:
            log.debug("WDA relay connect failed: %s", e)
            cwriter.close()
            return
        pumps = (
            asyncio.create_task(pump(creader, dwriter)),
            asyncio.create_task(pump(dreader, cwriter, 8.0 if device_port == 9100 else None)),
        )
        try:
            await asyncio.wait(pumps, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in pumps:
                task.cancel()
            await asyncio.gather(*pumps, return_exceptions=True)

    srv = await asyncio.start_server(handle, "127.0.0.1", port)
    log.info("WebDriverAgent relay on 127.0.0.1:%d (through the stream tunnel)", port)
    async with srv:
        await srv.serve_forever()


DIAL_TIMEOUT = 6.0   # seconds for one device-side TCP connect through the userspace tunnel


def patch_userspace_dial_timeout() -> None:
    """Fix device-side connects in the userspace tunnel: random source ports, and a timeout.

    pymobiledevice3's dial plane answers the local client as soon as its relay socket connects,
    then awaits PyTCP's connect to the phone with no timeout. Every so often the phone stops
    answering new SYNs (existing connections keep working) and each new connection - a WDA
    request through _wda_relay, say - hangs forever while retries pile up. Give each connect
    DIAL_TIMEOUT, retry once on a fresh socket (a new ephemeral port may get through), then fail
    so the relay closes the client at once instead of leaving it hanging."""
    import asyncio
    from pmd_pytcp.socket import socket__bind_helpers as bind_helpers
    from pmd_pytcp.socket import tcp__socket
    from pymobiledevice3.remote import userspace_tunnel as ut

    # The root cause: pmd-pytcp's connect() picks the source port with RFC 6056 Algorithm 3 but
    # leaves out its per-destination counter, so every connection to device:port starts at the
    # same port and takes the first free one. Once a connection closes, the next reuses its
    # exact 4-tuple while iOS still holds the old one (TIME_WAIT), and iOS ignores the SYN. A
    # random free port per connection (RFC 6056 §3.3.1) avoids that.
    def pick_local_port_for(*, local_ip, remote_ip, remote_port):
        return bind_helpers.pick_local_port()

    tcp__socket.pick_local_port_for = pick_local_port_for

    async def connect_tcp(self, addr: str, port: int):
        for attempt in (1, 2):
            s = ut.pytcp_socket(ut.AF_INET6, ut.SOCK_STREAM)
            try:
                await asyncio.wait_for(s.connect((addr, port)), DIAL_TIMEOUT)
                return s
            except asyncio.TimeoutError:
                log.warning("tunnel dial to device port %d timed out after %.0f s (attempt %d)",
                            port, DIAL_TIMEOUT, attempt)
                try:
                    s.close()
                except Exception:
                    pass
            except BaseException:
                try:
                    s.close()
                except Exception:
                    pass
                raise
        raise ConnectionError(f"device port {port} not answering through the tunnel")

    ut.UserspaceTun.connect_tcp = connect_tcp


REMOTEPAIRING_PORTS = (49152, 49153, 49154, 49155, 49156)


def patch_wifi_fallback(host: str) -> None:
    """No cable: open the no-admin userspace tunnel over Wi-Fi, straight to the phone's IP.

    pymobiledevice3's no-root provider uses CoreDeviceProxy over a usbmux lockdown (USB only: the
    phone refuses that tunnel over the network) and otherwise looks the phone's RemotePairing
    service up by Bonjour, which needs multicast DNS that many home routers don't pass. So dial
    RemotePairing directly at <ip>:49152 (the usual port), using the pairing record created
    while plugged in (`lockdown remotepairing --pair`, see device.ensure_wifi_pairing)."""
    import socket

    from pymobiledevice3.remote import tunnel_service
    from pymobiledevice3.remote import userspace_tunnel as ut

    orig = ut._create_no_root_tunnel_provider

    def find_port() -> int:
        for port in REMOTEPAIRING_PORTS:
            with socket.socket() as s:
                s.settimeout(2)
                if s.connect_ex((host, port)) == 0:
                    return port
        raise ConnectionError(f"the iPhone at {host} doesn't answer on Wi-Fi (RemotePairing port closed)")

    async def provider(serial, autopair, remotepairing_fallback=True):
        try:
            return await orig(serial, autopair, remotepairing_fallback)
        except Exception as e:
            log.info("no USB route to the phone (%s); connecting over Wi-Fi to %s", type(e).__name__, host)
        port = find_port()
        svc = await tunnel_service.create_core_device_tunnel_service_using_remotepairing(
            serial, host, port, autopair=False)
        return svc, None

    ut._create_no_root_tunnel_provider = provider


async def _mount_ddi(rsd) -> None:
    """The developer disk image is gone after every phone restart; mount it through the tunnel
    (works over Wi-Fi too). Already mounted is the normal case."""
    from pymobiledevice3.services.mobile_image_mounter import auto_mount
    try:
        await auto_mount(rsd)
        log.info("developer disk image mounted")
    except Exception as e:
        if "already" not in str(e).lower() and type(e).__name__ != "AlreadyMountedError":
            log.warning("developer disk image: %s: %s", type(e).__name__, e)


RECONNECT_EXIT = 3  # app.py restarts the stream (and finds the phone again) on this code
DISCONNECT_EXIT = 4  # the user disconnected: app.py waits for a reconnect request (helper /reconnect)
RECONNECT_FLAG = "reconnect.request"   # file in the config dir that the helper drops on /reconnect


def _exit_when_tunnel_dies() -> None:
    """With the userspace tunnel the stream can't recover by itself once the phone drops (Wi-Fi
    lost, cable pulled, phone restarted): exit so the launcher reconnects while the window stays."""
    import os

    class Watch(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            global CALL_BLOCKED_AT
            msg = record.getMessage()
            if record.exc_info and record.exc_info[1] is not None:
                msg += " " + str(record.exc_info[1])
            if "userspace tunnel transport closed" in msg or "userspace dial plane is closed" in msg:
                threading.Timer(1.0, lambda: os._exit(RECONNECT_EXIT)).start()
            if "code 9022" in msg or "camera or microphone is in use" in msg:
                CALL_BLOCKED_AT = time.time()   # the viewer explains it (see /status)
            return True

    for name in ("pymobiledevice3.remote.userspace_tunnel", "pymobiledevice3.remote.core_device.screen_stream",
                 "idesktop.native"):
        logging.getLogger(name).addFilter(Watch())


def patch_screen_stream(
    ext_port: int,
    wda_bundle: str | None = None,
    wda_port: int = 8100,
    ctl_port: int = 0,
    http_port: int = 8080,
) -> None:
    import asyncio
    from pymobiledevice3.remote.core_device import screen_stream as ss

    ss.VIEWER_JS_TEMPLATE = _patch_viewer_audio_source(
        _patch_viewer_help_shortcut(ss.VIEWER_JS_TEMPLATE)
    )
    global CTL_PORT, MJPEG_PORT, SHARE_MANAGER, AIRPLAY_RECEIVER
    from .device import free_port
    from . import device
    CTL_PORT = ctl_port or free_port(ext_port + 10)
    MJPEG_PORT = free_port(ext_port + 20)
    if AIRPLAY_RECEIVER is not None:
        AIRPLAY_RECEIVER.close()
    AIRPLAY_RECEIVER = AirPlayReceiver(
        str(device.load_config().get("device_name") or "iPhone"),
        device.CONFIG_DIR / "logs" / "airplay.log",
    )
    import atexit
    atexit.register(AIRPLAY_RECEIVER.close)
    SHARE_MANAGER = LanShareManager(
        {"viewer": http_port, "ext": ext_port, "ctl": CTL_PORT, "mjpeg": MJPEG_PORT,
         "airplay": AIRPLAY_RECEIVER.http_port},
        lambda: ss._build_self_signed_ssl_context("0.0.0.0"),
        airplay=AIRPLAY_RECEIVER,
    )
    _Automation.load()
    ss.AACELDDecoder = FFmpegAACELDDecoder
    # iOS hides the on-screen keyboard while a hardware keyboard (ours) is attached; the
    # keyboard's Eject key (Consumer 0xB8) toggles it back, as on Apple's Magic Keyboard.
    ss._NAMED_BUTTONS.setdefault("keyboard", (0x0C, 0xB8, 0.05))
    # Keyboard brightness keys (Consumer 0x6F/0x70), which iOS obeys like a Magic Keyboard's. The
    # backlight is applied after screen capture, so the mirror stays bright while the phone dims.
    ss._NAMED_BUTTONS.setdefault("brightness-up", (0x0C, 0x6F, 0.05))
    ss._NAMED_BUTTONS.setdefault("brightness-down", (0x0C, 0x70, 0.05))
    # Upstream refuses /audio.bin off macOS because it assumes AudioToolbox; FFmpeg covers it here.
    ss.ScreenStreamServer._missing_audio_deps = staticmethod(lambda: [])
    orig_serve = ss.ScreenStreamServer.serve

    async def serve(self, *a, **kw):
        await _mount_ddi(self._rsd)
        self._ext_tasks = [asyncio.create_task(_wda_relay(self, wda_port)),
                           asyncio.create_task(_control_server(CTL_PORT)),
                           asyncio.create_task(_audio_watchdog(self)),
                           # WDA's own MJPEG screen feed: the viewer falls back to it while iOS
                           # sends no HD video (calls), then goes back to HD.
                           asyncio.create_task(_wda_relay(self, MJPEG_PORT, device_port=9100))]
        if wda_bundle:
            self._ext_tasks.append(asyncio.create_task(_keep_wda_running(self, wda_bundle)))
        return await orig_serve(self, *a, **kw)

    ss.ScreenStreamServer.serve = serve
    _exit_when_tunnel_dies()

    # Started during a call (camera/mic in use)? Upstream exits; instead serve anyway: the viewer
    # shows the floating phone with "paused during your call" (and the basic feed with
    # Automation), and the stream comes up lazily once iOS allows it again.
    orig_eager = ss.ScreenStreamServer._eager_stream_start
    in_use = getattr(ss, "is_media_in_use_error", None) or (lambda e: "9022" in str(e))

    async def eager_stream_start(self):
        global CALL_BLOCKED_AT
        try:
            await orig_eager(self)
        except Exception as e:
            if not in_use(e):
                raise
            CALL_BLOCKED_AT = time.time()
            log.info("camera/microphone in use (call?) - serving anyway; HD starts once iOS allows it")

    ss.ScreenStreamServer._eager_stream_start = eager_stream_start
    _patch_stall_watchdog(ss)
    upstream_html = ss.VIEWER_HTML
    ss.VIEWER_HTML = build_html(upstream_html, ext_port)
    orig_send = ss.ScreenStreamServer._send_static

    def send_static(writer, body, content_type):
        if content_type.startswith(b"text/html"):
            try:
                body = build_html(upstream_html, ext_port)  # pick up viewer_layer.py edits on reload
            except Exception:
                log.exception("viewer layer reload failed; serving the last good page")
        return orig_send(writer, body, content_type)

    ss.ScreenStreamServer._send_static = staticmethod(send_static)


_watchdog_fired_at = 0.0


def _patch_stall_watchdog(ss) -> None:
    """Upstream restarts the media stream whenever no frame arrives for 5 s -- which is what a
    perfectly healthy stream does on a still screen. Outside a call that restart is harmless;
    during a call iOS refuses to start a new stream ("A phone or VoIP call is currently in
    progress", code 9022), so HD dies the first time the screen sits still. Ask for a keyframe
    first and only fall through to the restart if that doesn't bring frames back."""
    import asyncio
    import time

    class _WatchdogTap(logging.Filter):
        def filter(self, record):
            global _watchdog_fired_at
            if str(record.msg).startswith("no AU progress"):
                _watchdog_fired_at = time.monotonic()
            return True

    ss.logger.addFilter(_WatchdogTap())
    orig = ss.ScreenStreamServer._ensure_fresh_stream

    async def ensure_fresh_stream(self, force: bool = False):
        global _watchdog_fired_at
        if force and time.monotonic() - _watchdog_fired_at < 1.0:
            _watchdog_fired_at = 0.0
            before = self._last_good_au_t
            for attempt in range(2):
                try:
                    self._fire_decoder_refresh(asyncio.get_running_loop().time(), reason="idle-check")
                except Exception:
                    log.debug("keyframe request failed", exc_info=True)
                for _ in range(20):
                    await asyncio.sleep(0.1)
                    if self._last_good_au_t != before:
                        log.info("stream was just idle (still screen); keyframe revived it - no restart")
                        self._consecutive_restarts = 0
                        return None
            global STALLED_AT
            STALLED_AT = time.time()   # a real stall, not just a still screen (see /status)
            log.warning("keyframe request didn't revive the stream; restarting it")
        return await orig(self, force)

    ss.ScreenStreamServer._ensure_fresh_stream = ensure_fresh_stream


def build_html(upstream: bytes, ext_port: int) -> bytes:
    import importlib
    layer = importlib.reload(viewer_layer)
    html = upstream.replace(b"</head>", layer.HEAD_INJECT.encode() + b"</head>", 1)
    if sys.platform == "linux":
        html = html.replace(
            b"</head>",
            b"<style>.ext-fab,#ext-to-compact{display:none!important}</style></head>",
            1,
        )
    body = (layer.BODY_INJECT.replace("__EXT_PORT__", str(ext_port)).replace("__CTL_PORT__", str(CTL_PORT))
            .replace("__BOOT_ID__", BOOT_ID)
            .replace("__MJPEG_PORT__", str(MJPEG_PORT))
            .replace("__AIRPLAY_PORT__", str(AIRPLAY_RECEIVER.http_port if AIRPLAY_RECEIVER else 0)))
    html = html.replace(b"</body>", body.encode() + b"</body>", 1)
    return html.replace(b"<title>pymobiledevice3 screen</title>", b"<title>iDesktop</title>")


def _patch_viewer_help_shortcut(script: bytes) -> bytes:
    shortcut = b"if (e.key === '?' && !e.ctrlKey && !e.metaKey && !e.altKey) {"
    disabled_shortcut = (
        b"if (e.key === '?' && !e.ctrlKey && !e.metaKey && !e.altKey && "
        b"!keyboardCaptureOn() && !document.body.classList.contains('ext-compact')) {"
    )
    if script.count(shortcut) == 1 and disabled_shortcut not in script:
        return script.replace(shortcut, disabled_shortcut, 1)
    if script.count(disabled_shortcut) == 1 and shortcut not in script:
        return script
    raise RuntimeError("Could not uniquely locate the upstream viewer Help shortcut.")


def _patch_viewer_audio_source(script: bytes) -> bytes:
    audio_state = (
        b"let audioCtx = null;\n"
        b"let audioAbort = null;\n"
        b"let audioActive = false;\n"
        b"let audioReconnectPending = false;"
    )
    fetch_source = b"fetch('/audio.bin', { signal: audioAbort.signal })"
    audio_buffer = b"audioCtx.createBuffer(2, frames, 48000)"
    patched_fetch = b"fetch(audioSourceUrl, { signal: audioAbort.signal })"
    patched_buffer = b"audioCtx.createBuffer(2, frames, audioSourceRate)"
    bridge = b"""
let audioSourceUrl = '/audio.bin';
let audioSourceRate = 48000;
window.__idesktop_set_audio_source = (url, rate) => {
    const allowedUrl = url === '/audio.bin' ||
        url === '/__idesktop/airplay/audio.bin' ||
        /^http:\\/\\/127\\.0\\.0\\.1:\\d+\\/audio\\.bin$/.test(url);
    if (!allowedUrl || (rate !== 48000 && rate !== 44100)) return;
    if (audioSourceUrl === url && audioSourceRate === rate) return;
    audioSourceUrl = url;
    audioSourceRate = rate;
    if (audioActive && audioAbort) audioAbort.abort();
};
"""
    already_patched = (
        script.count(audio_state) == 1
        and script.count(patched_fetch) == 1
        and script.count(patched_buffer) == 1
        and script.count(b"window.__idesktop_set_audio_source") == 1
    )
    if already_patched:
        return script
    if (
        script.count(audio_state) != 1
        or script.count(fetch_source) != 1
        or script.count(audio_buffer) != 1
        or b"audioSourceUrl" in script
        or b"audioSourceRate" in script
    ):
        raise RuntimeError("Could not uniquely locate the upstream viewer audio source.")
    script = script.replace(audio_state, audio_state + bridge, 1)
    script = script.replace(fetch_source, patched_fetch, 1)
    return script.replace(audio_buffer, patched_buffer, 1)


# ---------------------------------------------------------------------------- helper (pinch via WDA)
class Helper(BaseHTTPRequestHandler):
    wda_port = 8100
    _wda = None
    _lock = threading.Lock()

    def log_message(self, *a):
        pass

    def _reply(self, code: int, body: str = "ok"):
        b = body.encode()
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    @classmethod
    def wda(cls):
        from .wda import WDA
        with cls._lock:
            if cls._wda is None:
                w = WDA("127.0.0.1", cls.wda_port)
                w.new_session()
                w.refresh_size()
                # Orientation reads the root element only: keep page-source snapshots shallow.
                w._s("POST", "/appium/settings", {"settings": {"snapshotMaxDepth": 1}})
                cls._wda = w
            return cls._wda

    def do_GET(self):
        if self.path == "/health":
            return self._reply(200)
        if self.path == "/orientation":
            return self._reply(200, json.dumps(Orientation.state))
        self._reply(404, "not found")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._reply(400, "bad json")
        if self.path == "/log":  # the viewer page reports its JS errors here
            log.warning("page: %s", str(body.get("msg"))[:800])
            return self._reply(200)
        if self.path.startswith("/window/"):
            if sys.platform == "linux":
                if self.path == "/window/cmd" and body.get("cmd") == "close":
                    import urllib.request
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{CTL_PORT}/shutdown", data=b"{}", method="POST"
                    )
                    try:
                        urllib.request.urlopen(request, timeout=2).close()
                    except OSError as e:
                        return self._reply(503, f"Could not stop the viewer: {e}")
                    return self._reply(200)
                return self._reply(501, "Floating window controls are available on Windows only.")
            from . import winshape
            if self.path != "/window/move":
                log.info("%s %s", self.path, json.dumps(body)[:300])
            try:
                if self.path == "/window/layout":
                    return self._reply(200, json.dumps(winshape.apply_layout(body)))
                if self.path == "/window/move":
                    winshape.move_by(body.get("dx", 0), body.get("dy", 0))
                    return self._reply(200)
                if self.path == "/window/cmd":
                    cmd = str(body.get("cmd"))
                    if cmd == "pin-status":
                        if not winshape.find_window():
                            return self._reply(503, "viewer window not found")
                        return self._reply(200, json.dumps({"pinned": winshape.pin_enabled()}))
                    if not winshape.command(cmd):
                        return self._reply(503, "viewer window not found")
                    return self._reply(200)
            except Exception as e:
                return self._reply(503, f"{type(e).__name__}: {e}")
            return self._reply(404, "not found")
        if self.path == "/reconnect":
            # The stream process is gone while disconnected, so the launcher watches for this file.
            from . import device
            (device.CONFIG_DIR / RECONNECT_FLAG).write_text("1")
            return self._reply(200)
        if self.path == "/mjpeg":
            # Match the controller's Smooth preset to keep the fallback responsive.
            try:
                self.wda().configure_stream(fps=30, scale=55, quality=45)
                return self._reply(200)
            except Exception:
                Helper._wda = None
                return self._reply(503, "needs WebDriverAgent - an optional extra, see the README")
        if self.path == "/volume":
            # Keep this endpoint consistent with the viewer shortcut: zero volume may also mute
            # audio mirrored from iOS, so never send a volume-up press after reaching zero.
            try:
                w = self.wda()
                for _ in range(17):
                    w._s("POST", "/wda/pressButton", {"name": "volumeDown"})
                return self._reply(200)
            except Exception:
                Helper._wda = None
                return self._reply(503, "needs WebDriverAgent - an optional extra, see the README")
        if self.path == "/app-switcher":
            # Edge swipes from the HID digitizer never reach iOS's system gesture recognizer
            # (home / App Switcher); XCTest's synthesized touches do.
            try:
                self.wda().app_switcher()
                return self._reply(200)
            except Exception:
                Helper._wda = None
                return self._reply(503, "needs Automation (WebDriverAgent)")
        if self.path != "/pinch":
            return self._reply(404, "not found")
        try:
            w = self.wda()
            W, H = w.size
            w.pinch(float(body["x"]) * W, float(body["y"]) * H, float(body["scale"]))
            self._reply(200)
        except Exception:
            Helper._wda = None  # force a fresh session next time
            self._reply(503, "needs WebDriverAgent - an optional extra, see the README")


def _remember_wifi_ip(wda_port: int) -> None:
    """Keep the phone's current Wi-Fi IP in the config (WDA reports it), for cable-free starts."""
    import time

    import requests

    from . import device
    while True:
        try:
            ip = (requests.get(f"http://127.0.0.1:{wda_port}/status", timeout=5).json()
                  .get("value", {}).get("ios", {}).get("ip"))
            cfg = device.load_config()
            if ip and not ip.startswith(("127.", "169.254.", "172.20.10.")) and cfg.get("ip") != ip:
                cfg["ip"] = ip
                device.save_config(cfg)
                log.info("phone Wi-Fi IP is %s", ip)
        except Exception:
            pass
        time.sleep(60)


class Orientation(threading.Thread):
    """Tracks the foreground app's *interface* orientation for auto-rotate.

    The HD stream is always a portrait buffer; a landscape app is drawn sideways inside it, so the
    viewer must rotate. The phone's physical orientation is the wrong signal (a portrait-only app
    stays portrait when the phone is turned), so read the frontmost app's root frame from WDA
    (landscape when wider than tall) and use the device rotation only to pick left vs right."""

    state = {"landscape": False, "z": 0, "ok": False}

    def __init__(self, wda_port: int):
        super().__init__(daemon=True)
        self.wda_port = wda_port

    def run(self) -> None:
        import time
        while True:
            try:
                # Share the helper's WebDriverAgent session: WDA keeps one session, so a second
                # client's new session kills the other's (App Switcher, pinch...) mid-request.
                w = Helper.wda()
                root = w._s("GET", "/source?format=json", timeout=4) or {}
                r = root.get("rect") or {}
                z = int((w._s("GET", "/rotation", timeout=4) or {}).get("z", 0))
                # Locked? The viewer then shows its passcode keypad (iOS hides its own from capture).
                try:
                    locked = bool(w._req("GET", "/wda/locked", timeout=4))
                except Exception:
                    locked = False
                Orientation.state = {"landscape": r.get("width", 0) > r.get("height", 0), "z": z, "ok": True,
                                     "locked": locked}
                time.sleep(0.5)
            except Exception:
                Orientation.state = dict(Orientation.state, ok=False)
                Helper._wda = None
                time.sleep(2)


def main() -> None:
    argv = sys.argv[1:]
    dev_args: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, dev_args = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--ext-port", type=int, default=8081)
    ap.add_argument("--wda-port", type=int, default=8100,
                    help="local port for WebDriverAgent (stream: relays it there; helper: uses it)")
    ap.add_argument("--ctl-port", type=int, default=0,
                    help="local control port shared by the stream and helper processes")
    ap.add_argument("--wda-bundle", help="launch this WDA runner on the stream tunnel")
    ap.add_argument("--wifi-host", help="phone's Wi-Fi IP: used when there is no USB route")
    ap.add_argument("--helper-only", action="store_true",
                    help="run only the pinch/orientation helper (separate process, see main())")
    a = ap.parse_args(argv)

    # serve-web takes the device from the RSD options only; --udid is passed via its env var.
    if "--udid" in dev_args:
        i = dev_args.index("--udid")
        import os
        os.environ["PYMOBILEDEVICE3_UDID"] = dev_args[i + 1]
        del dev_args[i:i + 2]

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    if not a.helper_only:
        patch_screen_stream(a.ext_port, a.wda_bundle, a.wda_port, a.ctl_port, a.port)
        patch_userspace_dial_timeout()
        if a.wifi_host:
            patch_wifi_fallback(a.wifi_host)
    if a.helper_only:
        # Separate process on purpose: with --userspace, pymobiledevice3 runs its own network
        # stack in the stream process, and plain localhost HTTP to WDA from there is unreliable.
        global CTL_PORT
        CTL_PORT = a.ctl_port
        Helper.wda_port = a.wda_port
        Orientation(a.wda_port).start()
        threading.Thread(target=_remember_wifi_ip, args=(a.wda_port,), daemon=True).start()
        ThreadingHTTPServer(("127.0.0.1", a.ext_port), Helper).serve_forever()
        return

    from pymobiledevice3.__main__ import main as pmd_main
    sys.argv = ["pymobiledevice3", "developer", "core-device", "display", "serve-web",
                "--http-port", str(a.port), *dev_args]
    sys.exit(pmd_main())


if __name__ == "__main__":
    main()
