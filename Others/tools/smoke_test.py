"""Exercise code paths that only run with a phone / viewer window, as far as possible without
either: catches missing names and broken wiring that compiling alone doesn't (no phone needed).
Usage: python tools/smoke_test.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

failures = []


def check(name, fn):
    try:
        fn()
        print("PASS", name)
    except Exception as e:  # noqa: BLE001 - report everything
        failures.append(name)
        print("FAIL", name, f"{type(e).__name__}: {e}")


def winshape_without_window():
    from idesktop import winshape
    winshape._hwnd = None
    winshape.TITLE = "iDesktop smoke test (no such window)"
    assert winshape.find_window() is None
    for spec in ({"dpr": 1, "maximize": True, "shapes": [{"x": 0, "y": 0, "w": 10, "h": 10, "r": 2}]},
                 {"off": True}):
        try:
            winshape.apply_layout(spec)
        except RuntimeError as e:
            assert "not found" in str(e)
        else:
            raise AssertionError("expected 'viewer window not found'")
    winshape.move_by(1, 1)      # no window: quietly nothing
    winshape.command("min")


def winshape_minimized_layout_is_deferred():
    from unittest.mock import patch

    from idesktop import winshape
    with patch.object(winshape, "find_window", return_value=1), \
            patch.object(winshape.user32, "IsIconic", return_value=True):
        result = winshape._apply({"dpr": 1, "maximize": True, "shapes": []})
    assert result == {"ok": True, "deferred": True}


def keyboard_capture_blocks_win_l_without_command_capture():
    import ctypes
    from unittest.mock import call, patch

    from idesktop import keyboard_capture

    hook = keyboard_capture
    original_locked = hook.locked
    try:
        hook.pressed.clear()
        hook.translated_win_keys.clear()
        hook.blocked_host_shortcut_keys.clear()
        hook.locked = False

        def send(vk, message):
            event = hook.KBDLLHOOKSTRUCT(vkCode=vk)
            return hook.hook(0, message, ctypes.addressof(event))

        with patch.object(hook, "viewer_is_foreground", return_value=True), \
                patch.object(hook.user32, "keybd_event") as keybd_event, \
                patch.object(hook.user32, "CallNextHookEx", return_value=0):
            assert send(0x5B, hook.WM_KEYDOWN) == 0
            assert send(hook.VK_L, hook.WM_KEYDOWN) == 1
            assert send(hook.VK_L, hook.WM_KEYUP) == 1
            assert send(0x5B, hook.WM_KEYUP) == 0

            hook.pressed.clear()
            hook.blocked_host_shortcut_keys.clear()
            assert send(hook.VK_L, hook.WM_KEYDOWN) == 0
            assert send(0x5C, hook.WM_KEYDOWN) == 1
            assert send(0x5C, hook.WM_KEYUP) == 1
            assert send(hook.VK_L, hook.WM_KEYUP) == 0
            keybd_event.assert_not_called()

            hook.pressed.clear()
            hook.blocked_host_shortcut_keys.clear()
            hook.locked = True
            assert send(0x5B, hook.WM_KEYDOWN) == 1
            assert send(hook.VK_L, hook.WM_KEYDOWN) == 0
            assert send(hook.VK_L, hook.WM_KEYUP) == 0
            assert send(0x5B, hook.WM_KEYUP) == 1
            assert keybd_event.call_args_list == [
                call(
                    hook.WIN_TO_COMMAND_KEY[0x5B],
                    hook.user32.MapVirtualKeyW(hook.WIN_TO_COMMAND_KEY[0x5B], hook.MAPVK_VK_TO_VSC),
                    0,
                    0,
                ),
                call(
                    hook.WIN_TO_COMMAND_KEY[0x5B],
                    hook.user32.MapVirtualKeyW(hook.WIN_TO_COMMAND_KEY[0x5B], hook.MAPVK_VK_TO_VSC),
                    hook.KEYEVENTF_KEYUP,
                    0,
                ),
            ]
            assert hook.user32.MapVirtualKeyW(hook.WIN_TO_COMMAND_KEY[0x5B], hook.MAPVK_VK_TO_VSC) != 0
    finally:
        hook.locked = original_locked
        hook.pressed.clear()
        hook.translated_win_keys.clear()
        hook.blocked_host_shortcut_keys.clear()


def native_patches_apply():
    from pymobiledevice3.remote.core_device import screen_stream as ss

    from idesktop import native
    native.patch_screen_stream(18091, "com.example.wda", 18100)
    native.patch_wifi_fallback("192.0.2.1")
    native.patch_userspace_dial_timeout()
    from pymobiledevice3.remote import userspace_tunnel as ut
    assert ut.UserspaceTun.connect_tcp.__module__ == "idesktop.native"
    assert hasattr(ut, "pytcp_socket") and hasattr(ut, "AF_INET6") and hasattr(ut, "SOCK_STREAM")
    from pmd_net_addr import Ip6Address
    from pmd_pytcp.socket import tcp__socket
    ports = {tcp__socket.pick_local_port_for(local_ip=Ip6Address("fd00::2"), remote_ip=Ip6Address("fd00::1"),
                                             remote_port=8100) for _ in range(6)}
    assert len(ports) > 1, "source ports must not repeat per destination"
    assert "keyboard" in ss._NAMED_BUTTONS
    html = native.build_html(ss.VIEWER_HTML if isinstance(ss.VIEWER_HTML, bytes) else ss.VIEWER_HTML.encode(), 18091)
    assert b"<title>iDesktop</title>" in html and b"127.0.0.1:18091" in html
    assert (
        b"e.key === '?' && !e.ctrlKey && !e.metaKey && !e.altKey && "
        b"!keyboardCaptureOn() && !document.body.classList.contains('ext-compact')"
    ) in ss.VIEWER_JS_TEMPLATE
    assert b"document.getElementById('help-toggle').addEventListener('click'" in ss.VIEWER_JS_TEMPLATE


def lan_share_proxy_rules():
    from idesktop import native

    ports = {"viewer": 18080, "ext": 18081, "ctl": 18082, "mjpeg": 18083, "airplay": 18084}
    page = (
        b"<head></head>"
        b"http://127.0.0.1:18081/mjpeg "
        b"http://127.0.0.1:18082/automation "
        b"http://127.0.0.1:18083/?t=1 "
        b"http://127.0.0.1:18084/status "
        b"const extOrigin = 'http://127.0.0.1:18081';"
    )
    rewritten = native._rewrite_shared_html(page, ports)
    assert b"http://127.0.0.1:18081" not in rewritten
    assert b"http://127.0.0.1:18082" not in rewritten
    assert b"http://127.0.0.1:18083" not in rewritten
    assert b"http://127.0.0.1:18084" not in rewritten
    assert b"/__idesktop/ext/mjpeg" in rewritten
    assert b"/__idesktop/ctl/automation" in rewritten
    assert b"/__idesktop/mjpeg/?t=1" in rewritten
    assert b"/__idesktop/airplay/status" in rewritten
    assert b"const extOrigin = '/__idesktop/ext';" in rewritten
    assert b'name="idesktop-shared-viewer"' in rewritten
    legacy_ua = (
        "Mozilla/5.0 (iPad; CPU OS 12_5_7 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/12.1.2 Mobile/15E148 Safari/604.1"
    )
    assert native._uses_ios12_legacy_viewer(legacy_ua)
    assert not native._uses_ios12_legacy_viewer(
        "Mozilla/5.0 (iPad; CPU OS 13_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1"
    )
    legacy_page = native._legacy_shared_viewer_html()
    assert b"/__idesktop/ext/mjpeg" in legacy_page and b"/__idesktop/mjpeg/" in legacy_page
    assert b"touchstart" in legacy_page and b"touchend" in legacy_page
    assert b"WebCodecs" not in legacy_page and b"=> " not in legacy_page
    overlap_ports = {"viewer": 18070, "ext": 1810, "ctl": 18101, "mjpeg": 18102, "airplay": 18103}
    overlap_page = native._rewrite_shared_html(
        b"http://127.0.0.1:1810/helper http://127.0.0.1:18101/automation",
        overlap_ports,
    )
    assert b"/__idesktop/ext/helper" in overlap_page
    assert b"/__idesktop/ctl/automation" in overlap_page

    assert native._share_target("/codec", ports) == (18080, "/codec")
    assert native._share_target("/button?name=home", ports) == (18080, "/button?name=home")
    assert native._share_target("/__idesktop/ext/log", ports) == (18081, "/log")
    assert native._share_target("/__idesktop/ext/orientation", ports) == (18081, "/orientation")
    assert native._share_target("/__idesktop/ext/mjpeg", ports) == (18081, "/mjpeg")
    assert native._share_target("/__idesktop/ctl/automation", ports) == (18082, "/automation")
    assert native._share_target("/__idesktop/mjpeg/?t=1", ports) == (18083, "/?t=1")
    assert native._share_target("/__idesktop/airplay/status", ports) == (18084, "/status")
    for path in ("/__idesktop/ext/window/cmd", "/__idesktop/ctl/share", "/__idesktop/ctl/shutdown"):
        try:
            native._share_target(path, ports)
        except PermissionError:
            pass
        else:
            raise AssertionError(f"host-only route was exposed: {path}")
    try:
        native._share_target("/__idesktop/unknown", ports)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("unknown proxy prefix was accepted")

    manager = native.LanShareManager(ports, lambda: None)
    manager._token = "active-share-token"
    assert manager.accepts("active-share-token")
    assert not manager.accepts("invalid-token")
    assert not manager.accepts(None)


def airplay_rtp_relay_contract():
    import json
    import os
    import subprocess
    import tempfile
    from pathlib import Path
    from unittest.mock import patch
    from urllib.request import urlopen

    from idesktop.airplay import (
        AirPlayReceiver,
        H264RtpDepacketizer,
        _h264_access_unit_has_idr,
        _rtp_l16_to_s16le,
    )

    def rtp(payload, sequence, marker=False):
        return (
            bytes((0x80, 96 | (0x80 if marker else 0)))
            + sequence.to_bytes(2, "big")
            + bytes(8)
            + payload
        )

    parser = H264RtpDepacketizer()
    assert parser.push(rtp(b"\x65\xaa", 1, True)) == b"\x00\x00\x00\x01\x65\xaa"
    assert _h264_access_unit_has_idr(b"\x00\x00\x00\x01\x67\x01\x00\x00\x00\x01\x65\xaa")
    assert not _h264_access_unit_has_idr(b"\x00\x00\x00\x01\x41\xaa")

    parser = H264RtpDepacketizer()
    packets = (
        rtp(b"\x7c\x85\xaa", 10),
        rtp(b"\x7c\x05\xbb", 11),
        rtp(b"\x7c\x45\xcc", 12, True),
    )
    result = None
    for packet in packets:
        result = parser.push(packet)
    assert result == b"\x00\x00\x00\x01\x65\xaa\xbb\xcc"

    assert _rtp_l16_to_s16le(rtp(b"\x12\x34\xfe\xdc", 20, True)) == b"\x34\x12\xdc\xfe"
    audio_rtp = (
        bytes((0xB0, 0xE0))
        + (21).to_bytes(2, "big")
        + bytes(8)
        + b"\xbe\xde\x00\x01\x01\x02\x03\x04"
        + b"\x12\x34\xfe\xdc\x00\x02"
    )
    assert _rtp_l16_to_s16le(audio_rtp) == b"\x34\x12\xdc\xfe"
    assert _rtp_l16_to_s16le(rtp(b"\x12\x34", 22, True)) is None

    if os.name == "nt":
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "uxplay-windows" / "_internal" / "bin" / "uxplay.exe"
            executable.parent.mkdir(parents=True)
            executable.touch()
            app_module = Path(directory) / "app" / "idesktop" / "airplay.py"
            app_module.parent.mkdir(parents=True)
            with patch("idesktop.airplay.__file__", str(app_module)), \
                    patch.dict(os.environ, {"IDESKTOP_UXPLAY": "", "ProgramFiles(x86)": directory}), \
                    patch("idesktop.airplay.shutil.which", return_value=None):
                assert AirPlayReceiver._find_executable() == executable

        with tempfile.TemporaryDirectory() as directory:
            app_root = Path(directory) / "app"
            bundled = app_root / "uxplay" / "bin" / "uxplay.exe"
            bundled.parent.mkdir(parents=True)
            bundled.touch()
            app_module = app_root / "idesktop" / "airplay.py"
            app_module.parent.mkdir(parents=True)
            app_module.touch()
            with patch("idesktop.airplay.__file__", str(app_module)), \
                    patch.dict(os.environ, {"IDESKTOP_UXPLAY": ""}), \
                    patch("idesktop.airplay.shutil.which", return_value="C:\\tools\\uxplay.exe"):
                assert AirPlayReceiver._find_executable() == bundled

            override = Path(directory) / "custom-uxplay.exe"
            override.touch()
            with patch.dict(os.environ, {"IDESKTOP_UXPLAY": str(override)}):
                assert AirPlayReceiver._find_executable() == override

    with patch(
        "idesktop.airplay.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout="UxPlay 1.72\nUsage: uxplay"),
    ):
        try:
            AirPlayReceiver._ensure_vrtp_support(Path("uxplay.exe"), {})
        except RuntimeError as error:
            assert "UxPlay 1.72" in str(error) and "-vrtp" in str(error)
        else:
            raise AssertionError("UxPlay without -vrtp support was accepted")
    with patch(
        "idesktop.airplay.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout="UxPlay 1.74\n-vrtp <pipeline>"),
    ):
        AirPlayReceiver._ensure_vrtp_support(Path("uxplay.exe"), {})

    with tempfile.TemporaryDirectory() as directory:
        receiver = AirPlayReceiver("Caf\u00e9 \U0001f4f1", Path(directory) / "airplay.log")
        try:
            assert receiver.airplay_name == "iDevice Cafe"
            runtime_root = Path(directory) / "uxplay"
            executable = runtime_root / "bin" / "uxplay.exe"
            plugin_dir = runtime_root / "lib" / "gstreamer-1.0"
            scanner = runtime_root / "libexec" / "gstreamer-1.0" / "gst-plugin-scanner.exe"
            plugin_dir.mkdir(parents=True)
            scanner.parent.mkdir(parents=True)
            scanner.touch()
            env = receiver._runtime_environment(executable)
            assert env["GST_PLUGIN_SYSTEM_PATH_1_0"] == str(plugin_dir)
            assert env["GST_PLUGIN_SCANNER_1_0"] == str(scanner)
            assert env["GST_REGISTRY_1_0"] == str(Path(directory) / "gstreamer-registry.bin")
            with urlopen(f"http://127.0.0.1:{receiver.http_port}/status", timeout=2) as response:
                status = json.loads(response.read())
            assert status == {"enabled": False, "has_frame": False, "name": "iDevice Cafe"}
            with urlopen(f"http://127.0.0.1:{receiver.http_port}/audio.bin", timeout=2) as response:
                assert response.headers["Transfer-Encoding"] == "chunked"
                pcm = b"\x34\x12\xdc\xfe"
                receiver._broadcast_audio_pcm(pcm)
                assert response.read(4 + len(pcm)) == len(pcm).to_bytes(4, "big") + pcm
        finally:
            receiver.close()

    with tempfile.TemporaryDirectory() as directory:
        receiver = AirPlayReceiver("\u65e5\u672c", Path(directory) / "airplay.log")
        try:
            assert receiver.airplay_name == "iDevice iPhone"
        finally:
            receiver.close()

    class FakeProcess:
        running = True
        returncode = None

        def poll(self):
            return None if self.running else 0

        def terminate(self):
            self.running = False

        def wait(self, timeout=None):
            return 0

        def kill(self):
            self.running = False

    with tempfile.TemporaryDirectory() as directory:
        receiver = AirPlayReceiver("Test Phone", Path(directory) / "airplay.log")
        process = FakeProcess()
        try:
            with patch.object(AirPlayReceiver, "_ensure_vrtp_support"), \
                    patch("idesktop.airplay.subprocess.Popen", return_value=process) as popen:
                receiver.start()
                args = popen.call_args.args[0]
                audio_pipeline = args[args.index("-artp") + 1]
                assert audio_pipeline.startswith("pt=96 ! udpsink host=127.0.0.1 port=")
                assert audio_pipeline.rsplit("port=", 1)[1].isdigit()
        finally:
            receiver.close()


def airplay_audio_source_switch():
    from idesktop import native
    from pymobiledevice3.remote.core_device import screen_stream

    patched = native._patch_viewer_audio_source(screen_stream.VIEWER_JS_TEMPLATE)
    assert b"window.__idesktop_set_audio_source" in patched
    assert b"fetch(audioSourceUrl, { signal: audioAbort.signal })" in patched
    assert b"audioCtx.createBuffer(2, frames, audioSourceRate)" in patched
    assert native._patch_viewer_audio_source(patched) == patched


def airplay_shutdown_before_exit():
    import asyncio
    from unittest.mock import patch

    from idesktop import native

    class Receiver:
        closed = False

        def close(self):
            self.closed = True

    receiver = Receiver()
    previous_receiver = native.AIRPLAY_RECEIVER
    previous_task = native._Automation.run_task
    try:
        native.AIRPLAY_RECEIVER = receiver
        native._Automation.run_task = None
        with patch("os._exit") as process_exit:
            asyncio.run(native._Automation.stop_then_exit(17))
        assert receiver.closed
        process_exit.assert_called_once_with(17)
    finally:
        native.AIRPLAY_RECEIVER = previous_receiver
        native._Automation.run_task = previous_task


def launcher_shutdown_uses_control_port():
    import io
    import tempfile
    from pathlib import Path
    from unittest.mock import patch

    from idesktop import app

    class Process:
        returncode = None

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            self.returncode = 0
            return 0

        def terminate(self):
            self.returncode = -15

    class ClosedWindow:
        pid = 123

        def poll(self):
            return 0

    class Response:
        def close(self):
            pass

    children = [Process(), Process()]
    control_port = 28101
    with tempfile.TemporaryDirectory() as directory:
        with patch.object(app, "LOGS", Path(directory)), \
                patch.object(app.device, "free_port", side_effect=[18080, 18091, 18100, control_port]), \
                patch.object(app.subprocess, "Popen", side_effect=children) as popen, \
                patch.object(app, "_alive", return_value=True), \
                patch.object(app, "open_app_window", return_value=ClosedWindow()), \
                patch("builtins.open", side_effect=lambda *args, **kwargs: io.BytesIO()), \
                patch("urllib.request.urlopen", return_value=Response()) as urlopen:
            assert app.run_native("device", ["--udid", "device"], None, log=lambda _: None)

    shutdown_request = urlopen.call_args.args[0]
    assert shutdown_request.full_url == f"http://127.0.0.1:{control_port}/shutdown"
    stream_args = popen.call_args_list[1].args[0]
    assert stream_args[stream_args.index("--ctl-port") + 1] == str(control_port)


def lan_share_listener_lifecycle():
    import http.client
    import http.server
    import ssl
    import threading
    import time
    from urllib.parse import parse_qs, urlsplit
    from unittest.mock import patch

    from idesktop import native
    from pymobiledevice3.remote.core_device import screen_stream

    class Upstream(http.server.BaseHTTPRequestHandler):
        ext_port = 0

        def do_GET(self):
            if self.path == "/stream":
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                self.server.stream_started.set()
                chunk = b"x" * 1024
                while not self.server.stream_stop.is_set():
                    try:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode() + chunk + b"\r\n")
                        self.wfile.flush()
                    except OSError:
                        break
                    self.server.stream_stop.wait(0.02)
                return
            elif self.path == "/":
                body = f"<html><head></head><body>http://127.0.0.1:{self.ext_port}/helper</body></html>".encode()
                content_type = "text/html"
            else:
                body = self.path.encode()
                content_type = "text/plain"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    upstreams = [http.server.ThreadingHTTPServer(("127.0.0.1", 0), Upstream) for _ in range(5)]
    upstreams[0].stream_started = threading.Event()
    upstreams[0].stream_stop = threading.Event()
    for upstream in upstreams:
        threading.Thread(target=upstream.serve_forever, daemon=True).start()
    ports = {
        "viewer": upstreams[0].server_address[1],
        "ext": upstreams[1].server_address[1],
        "ctl": upstreams[2].server_address[1],
        "mjpeg": upstreams[3].server_address[1],
        "airplay": upstreams[4].server_address[1],
    }
    Upstream.ext_port = ports["ext"]
    manager = native.LanShareManager(
        ports,
        lambda: screen_stream._build_self_signed_ssl_context("0.0.0.0"),
        port=0,
    )
    try:
        with patch("idesktop.native._local_ipv4", return_value="127.0.0.1"):
            share_url = manager.start()
        assert manager.state()["public"] is False, "token protection should be the default"
        assert manager.state()["wda_video"] is False, "WDA video support should be opt-in"
        parsed = urlsplit(share_url)
        token = parse_qs(parsed.query)["token"][0]
        context = ssl._create_unverified_context()

        def request(path, cookie=None, user_agent=None):
            connection = http.client.HTTPSConnection(parsed.hostname, parsed.port, context=context, timeout=5)
            headers = {"Cookie": cookie} if cookie else {}
            if user_agent:
                headers["User-Agent"] = user_agent
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            result = response.status, response.getheaders(), response.read()
            connection.close()
            return result

        status, _, _ = request("/codec")
        assert status == 403, f"unauthenticated request returned {status}"
        status, headers, _ = request("/?token=" + token)
        assert status == 303, f"share token did not redirect: {status}"
        cookie = next(value for name, value in headers if name.lower() == "set-cookie").split(";", 1)[0]
        status, _, _ = request("/")
        assert status == 403, f"missing cookie returned {status}"
        status, _, page = request("/", cookie)
        assert status == 200 and b"/__idesktop/ext/helper" in page, f"HTML was not rewritten: {status} {page!r}"
        assert b"http://127.0.0.1:" not in page, f"loopback URL remained in shared HTML: {page!r}"
        legacy_ua = "Mozilla/5.0 (iPad; CPU OS 12_5_7 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1"
        status, _, legacy_page = request("/", cookie, legacy_ua)
        assert status == 200 and b"iDesktop - low-bandwidth viewer" in legacy_page
        assert b"/__idesktop/ext/mjpeg" in legacy_page and b"/touch" in legacy_page
        assert b"WebCodecs" not in legacy_page, "iOS 12 page still includes the HEVC viewer"
        assert b"Enable WDA Video support in the host Share IP settings" in legacy_page
        assert request("/codec", cookie)[0] == 200, "viewer requests were not proxied"
        assert request("/__idesktop/ext/allowed", cookie)[2] == b"/allowed"
        assert request("/__idesktop/ctl/status", cookie)[2] == b"/status"
        assert request("/__idesktop/ext/mjpeg", cookie)[0] == 403
        assert request("/__idesktop/mjpeg/?t=1", cookie)[0] == 403
        manager.set_wda_video_support(True)
        assert manager.state()["wda_video"] is True
        previous_share_manager = native.SHARE_MANAGER
        native.SHARE_MANAGER = manager
        try:
            assert native._Automation.state()["share_wda_video"] is True
        finally:
            native.SHARE_MANAGER = previous_share_manager
        assert request("/__idesktop/ext/mjpeg", cookie)[0] == 200
        assert request("/__idesktop/mjpeg/?t=1", cookie)[2] == b"/?t=1"
        manager.set_wda_video_support(False)
        assert request("/__idesktop/mjpeg/?t=1", cookie)[0] == 403
        assert request("/__idesktop/airplay/status", cookie)[2] == b"/status"
        assert request("/__idesktop/ext/window/cmd", cookie)[0] == 403, "host window control was exposed"
        stream_connection = http.client.HTTPSConnection(
            parsed.hostname, parsed.port, context=context, timeout=5
        )
        stream_connection.request("GET", "/stream", headers={"Cookie": cookie})
        stream_response = stream_connection.getresponse()
        assert stream_response.status == 200
        assert upstreams[0].stream_started.wait(2), "stream request did not reach the viewer"
        started = time.monotonic()
        assert stream_response.read(1) == b"x", "proxied stream did not deliver media data"
        first_byte_delay = time.monotonic() - started
        assert first_byte_delay < 0.8, f"proxied stream buffered its first chunk for {first_byte_delay:.2f}s"
        manager.stop()
        assert not manager.accepts(token), "stop sharing did not revoke the token"
        try:
            stream_response.read()
        except TimeoutError as e:
            raise AssertionError("active stream remained open after sharing stopped") from e
        except (OSError, http.client.HTTPException):
            pass
        finally:
            stream_connection.close()
        with patch("idesktop.native._local_ipv4", return_value="127.0.0.1"):
            public_url = manager.start(allow_public=True)
        public_parsed = urlsplit(public_url)
        assert not parse_qs(public_parsed.query), "public URL unexpectedly contains an access token"
        assert manager.state()["public"] is True, "public access was not reflected in share state"
        assert request("/codec")[0] == 200, "public sharing still required a token"
        token_url = manager.set_public_access(False)
        new_token = parse_qs(urlsplit(token_url).query).get("token", [None])[0]
        assert new_token and manager.accepts(new_token), "switching back did not issue a fresh token"
        assert manager.state()["public"] is False, "token protection did not resume"
        assert request("/codec")[0] == 403, "token-protected mode allowed an unauthenticated request"
        manager.stop()
        assert manager.state()["public"] is False, "stopping sharing did not disable public access"
        assert manager.state()["wda_video"] is False, "stopping sharing did not disable WDA video support"
    finally:
        manager.stop()
        for upstream in upstreams:
            upstream.shutdown()
            upstream.server_close()
    assert manager.state()["enabled"] is False


def audio_decoder_opens():
    from idesktop.native import FFmpegAACELDDecoder
    d = FFmpegAACELDDecoder()
    assert d.decode(b"\x00\x00") == FFmpegAACELDDecoder.SILENCE


def wda_fallback_uses_smooth_preset():
    import io
    from unittest.mock import Mock, patch

    from idesktop.native import Helper

    wda = Mock()
    handler = object.__new__(Helper)
    handler.path = "/mjpeg"
    handler.headers = {"Content-Length": "0"}
    handler.rfile = io.BytesIO()
    with patch.object(Helper, "wda", return_value=wda), patch.object(Helper, "_reply"):
        Helper.do_POST(handler)
    wda.configure_stream.assert_called_once_with(fps=30, scale=55, quality=45)


def helpers_import():
    from idesktop import app, controller, device, wda
    assert device.CONFIG_DIR.name == "iDesktop"
    assert callable(controller.main) and hasattr(wda, "WDA")
    assert app._centered_window_bounds((0, 0, 1920, 1080)) == (468, 900, 726, 90)
    assert app._centered_window_bounds((0, 0, 2880, 1620), scale=1.5) == (468, 900, 726, 90)
    assert app._centered_window_bounds((100, 50, 2020, 1130)) == (468, 900, 826, 140)
    displays = [(0, 0, 1920, 1040), (1920, 0, 3840, 1040)]
    assert app._app_window_bounds(displays, 1, (2100, 90)) == (468, 900, 2100, 90)
    assert app._app_window_bounds(displays, 1, (5000, 900)) == (468, 900, 3372, 140)
    native = __import__("idesktop.native", fromlist=["x"])
    assert (app.RECONNECT_EXIT, app.DISCONNECT_EXIT, app.RECONNECT_FLAG) ==         (native.RECONNECT_EXIT, native.DISCONNECT_EXIT, native.RECONNECT_FLAG)


def root_launcher_wiring():
    repo = ROOT.parent
    launcher = (repo / "iDesktop.bat").read_text(encoding="utf-8")
    nested_launcher = (ROOT / "iDesktop.bat").read_text(encoding="utf-8")
    installer = (ROOT / "installer" / "idesktop.iss").read_text(encoding="utf-8")
    powershell_installer = (ROOT / "install.ps1").read_text(encoding="utf-8")

    assert "set \"IDESKTOP_CODE_HOME=%IDESKTOP_HOME%Others\"" in launcher
    assert "-m idesktop.splash %*" in launcher
    assert 'call "%~dp0..\\iDesktop.bat" %*' in nested_launcher
    assert 'Source: "{#ProjectRoot}\\..\\iDesktop.bat"; DestDir: "{app}"' in installer
    assert 'Filename: "{code:GetPythonwExe}"; Parameters: "-m idesktop.splash"' in installer
    assert "Result := ExpandConstant('{app}\\runtime\\pythonw.exe')" in installer
    assert "Result := ExpandConstant('{app}\\runtime\\Scripts\\pythonw.exe')" in installer
    assert "$launcher = Join-Path $src '..\\iDesktop.bat'" in powershell_installer
    assert "$s.TargetPath = Join-Path $Venv 'Scripts\\pythonw.exe'" in powershell_installer
    assert "$s.Arguments = '-m idesktop.splash'" in powershell_installer
    assert not (repo / "iDesktop.vbs").exists()


def installer_uses_fork_branding():
    installer = (ROOT / "installer" / "idesktop.iss").read_text(encoding="utf-8")
    builder = (ROOT / "tools" / "build_installer.py").read_text(encoding="utf-8")
    assert '#define AppName "iDevice Modded"' in installer
    assert "VersionInfoProductName=iDevice Modded" in installer
    assert '"iDevice-Modded-Setup-" + AppVersion + "-x64"' in installer
    assert 'f"iDevice-Modded-Setup-{version}-x64.exe"' in builder


def installer_bundles_uxplay():
    installer = (ROOT / "installer" / "idesktop.iss").read_text(encoding="utf-8")
    builder = (ROOT / "tools" / "build_installer.py").read_text(encoding="utf-8")
    assert 'Source: "{#ProjectRoot}\\uxplay\\*"; DestDir: "{app}\\uxplay"' in installer
    assert "UXPLAY_COMMIT = " in builder
    assert "UXPLAY_SOURCE_SHA256 = " in builder
    assert "UxPlay-source-" in builder and "UxPlay-LICENSE" in builder
    assert '"mingw-w64-ucrt-x86_64-gst-libav"' in builder
    assert '"mingw-w64-ucrt-x86_64-gst-plugins-bad"' in builder
    assert '"libgstlibav.dll", "libgstvideoparsersbad.dll"' in builder
    assert 'stage = ROOT / "uxplay"' in builder
    assert "_stage_uxplay_runtime(prefix, stage, build_env)" in builder


def installer_configures_airplay_firewall():
    installer = (ROOT / "installer" / "idesktop.iss").read_text(encoding="utf-8")
    assert "procedure ConfigureAirPlayFirewall;" in installer
    assert "profile=private,public remoteip=localsubnet" in installer
    assert "procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);" in installer
    assert "iDevice Modded AirPlay Receiver" in installer


def splash_art_renders():
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    from PIL import Image

    from idesktop import splash
    from idesktop.splash import _center_position, _draw_pill, _make_laptop_frame

    assert _center_position(1920, 1080) == (510, 245)
    work_areas = [(0, 0, 1920, 1040), (1920, 0, 3840, 1040)]
    assert splash._clamp_position(2100, 90, work_areas) == (2100, 90)
    assert splash._clamp_position(5000, 1200, work_areas) == (2940, 450)
    assert splash._clamp_position(-5000, -5000, work_areas) == (0, 0)
    assert splash._taskbar_extended_style(0x80 | 0x100) == 0x40000 | 0x100
    with TemporaryDirectory() as temp_dir:
        position_file = Path(temp_dir) / "splash-position.json"
        with patch.object(splash, "POSITION_FILE", position_file):
            assert splash._load_position() is None
            splash._save_position(2100, 90)
            assert splash._load_position() == (2100, 90)
    splash_source = (ROOT / "idesktop" / "splash.py").read_text(encoding="utf-8")
    assert 'drag_widget.bind("<B1-Motion>", move_splash)' in splash_source
    assert "root.overrideredirect(True)" in splash_source
    assert "iDevice Modded" in splash_source
    assert "minimize_button" in splash_source and "close_button" in splash_source
    assert "command=lambda: _minimize_splash(root)" in splash_source
    assert "_enable_taskbar_button(root)" in splash_source
    assert 'root.tk.call("wm", "frame", root._w)' in splash_source
    assert 'root.attributes("-topmost", True)' not in splash_source
    assert "creationflags=no_window" in splash_source
    preview = Path(__file__).resolve().parents[1] / "assets" / "idesktop-install-preview.png"
    laptop = _make_laptop_frame(Image.open(preview))
    assert laptop.size == (440, 300) and laptop.getbbox() is not None

    class Canvas:
        def __init__(self):
            self.shapes = []

        def create_rectangle(self, *args, **kwargs):
            self.shapes.append(("rectangle", args, kwargs))

        def create_oval(self, *args, **kwargs):
            self.shapes.append(("oval", args, kwargs))

    canvas = Canvas()
    _draw_pill(canvas, 0, 0, 100, 10, "#63a5ff")
    assert [shape[0] for shape in canvas.shapes] == ["rectangle", "oval", "oval"]


def splash_native_taskbar_minimize():
    if sys.platform != "win32":
        return

    import ctypes
    import tkinter as tk
    from ctypes import wintypes

    from idesktop import splash

    root = tk.Tk()
    try:
        root.withdraw()
        root.title("iDesktop splash test")
        root.overrideredirect(True)
        root.geometry("320x200+40+40")
        root.deiconify()
        root.update_idletasks()
        child_hwnd = root.winfo_id()
        top_hwnd = splash._toplevel_hwnd(root)
        assert child_hwnd != top_hwnd

        user32 = ctypes.windll.user32
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.GetWindowLongW.restype = ctypes.c_long
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        child_class = ctypes.create_unicode_buffer(128)
        top_class = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(child_hwnd, child_class, len(child_class))
        user32.GetClassNameW(top_hwnd, top_class, len(top_class))
        assert child_class.value == "TkChild" and top_class.value == "TkTopLevel"

        splash._enable_taskbar_button(root)
        style = user32.GetWindowLongW(top_hwnd, splash._GWL_EXSTYLE)
        assert style & splash._WS_EX_APPWINDOW
        assert not style & splash._WS_EX_TOOLWINDOW
        assert not user32.GetWindowLongW(child_hwnd, splash._GWL_EXSTYLE) & splash._WS_EX_APPWINDOW

        icon_path = ROOT / "assets" / "idesktop.ico"
        splash._set_taskbar_icons(root, icon_path)
        user32.SendMessageW.argtypes = [
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_ssize_t,
        ]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        assert user32.SendMessageW(top_hwnd, splash._WM_GETICON, splash._ICON_BIG, 0)
        assert user32.SendMessageW(top_hwnd, splash._WM_GETICON, splash._ICON_SMALL, 0)

        splash._minimize_splash(root)
        assert user32.IsIconic(top_hwnd)
        user32.ShowWindow(top_hwnd, 9)
        root.update_idletasks()
        assert not user32.IsIconic(top_hwnd) and user32.IsWindowVisible(top_hwnd)
    finally:
        root.destroy()


check("winshape without a window", winshape_without_window)
check("minimized window layout is deferred", winshape_minimized_layout_is_deferred)
check("Windows Win+L is blocked when Command capture is off", keyboard_capture_blocks_win_l_without_command_capture)
check("native patches apply", native_patches_apply)
check("LAN share proxy routing and token checks", lan_share_proxy_rules)
check("AirPlay H.264 relay contract", airplay_rtp_relay_contract)
check("AirPlay audio RTP relay and source switching", airplay_audio_source_switch)
check("AirPlay receiver stops before stream process exit", airplay_shutdown_before_exit)
check("launcher shuts down stream on its control port", launcher_shutdown_uses_control_port)
check("LAN share HTTPS listener lifecycle", lan_share_listener_lifecycle)
check("audio decoder opens", audio_decoder_opens)
check("WDA fallback uses the Smooth stream preset", wda_fallback_uses_smooth_preset)
check("modules import", helpers_import)
check("root launcher targets and installed shortcuts", root_launcher_wiring)
check("installer uses fork branding", installer_uses_fork_branding)
check("installer bundles standalone UxPlay", installer_bundles_uxplay)
check("installer configures AirPlay firewall", installer_configures_airplay_firewall)
check("splash artwork and rounded progress render", splash_art_renders)
check("splash taskbar button minimizes and restores", splash_native_taskbar_minimize)
sys.exit(1 if failures else 0)
