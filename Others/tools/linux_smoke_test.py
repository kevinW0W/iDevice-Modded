"""Check Linux-specific paths without requiring a connected phone or a Linux host."""
import io
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from idesktop import app, device, native


def test_xdg_config_location():
    xdg_config = Path.home() / "idesktop-test-config"
    with patch.object(device.sys, "platform", "linux"), \
            patch.dict(os.environ, {"XDG_CONFIG_HOME": str(xdg_config)}):
        assert device._config_dir() == xdg_config / "iDesktop"


def test_default_browser():
    with patch.object(app.sys, "platform", "linux"), \
            patch.object(app.webbrowser, "open", return_value=True) as open_browser, \
            patch.object(app, "find_browser", side_effect=AssertionError("must use system default")):
        assert app.open_app_window("http://127.0.0.1:8080/") is None
    open_browser.assert_called_once_with("http://127.0.0.1:8080/", new=1)


def test_default_browser_failure_is_reported():
    with patch.object(app.sys, "platform", "linux"), \
            patch.object(app.webbrowser, "open", return_value=False):
        try:
            app.open_app_window("http://127.0.0.1:8080/")
        except RuntimeError as error:
            assert "default browser" in str(error)
        else:
            raise AssertionError("opening failure must be reported")


def test_usbmuxd_uses_linux_unix_socket():
    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def settimeout(self, _timeout):
            pass

        def connect_ex(self, address):
            self.address = address
            return 0

    sock = FakeSocket()
    with patch.object(device.sys, "platform", "linux"), \
            patch.object(device.socket, "AF_UNIX", 1, create=True), \
            patch.object(device.socket, "socket", return_value=sock):
        assert device.usbmuxd_running()
    assert sock.address in ("/var/run/usbmuxd", "/run/usbmuxd")


def test_linux_wifi_host_discovery():
    output = "2: wlan0    inet 192.168.20.12/24 brd 192.168.20.255 scope global wlan0\n"
    completed = subprocess.CompletedProcess(["ip"], 0, stdout=output, stderr="")
    with patch.object(device.sys, "platform", "linux"), \
            patch.object(device.shutil, "which", return_value="/usr/sbin/ip"), \
            patch.object(device.subprocess, "run", return_value=completed):
        hosts = device._lan_hosts()
    assert "192.168.20.1" in hosts and "192.168.20.254" in hosts
    assert "192.168.20.12" not in hosts


def test_linux_viewer_hides_windows_floating_controls():
    with patch.object(native.sys, "platform", "linux"):
        html = native.build_html(b"<html><head></head><body></body></html>", 8081)
    assert b".ext-fab,#ext-to-compact{display:none!important}" in html


def test_linux_quit_stops_stream_through_control_port():
    payload = b'{"cmd":"close"}'
    handler = object.__new__(native.Helper)
    handler.path = "/window/cmd"
    handler.headers = {"Content-Length": str(len(payload))}
    handler.rfile = io.BytesIO(payload)
    handler._reply = lambda *args: args
    with patch.object(native.sys, "platform", "linux"), \
            patch.object(native, "CTL_PORT", 18091), \
            patch("urllib.request.urlopen") as urlopen:
        assert native.Helper.do_POST(handler) == (200,)
    request = urlopen.call_args.args[0]
    assert request.full_url == "http://127.0.0.1:18091/shutdown"


def main():
    tests = [
        test_xdg_config_location,
        test_default_browser,
        test_default_browser_failure_is_reported,
        test_usbmuxd_uses_linux_unix_socket,
        test_linux_wifi_host_discovery,
        test_linux_viewer_hides_windows_floating_controls,
        test_linux_quit_stops_stream_through_control_port,
    ]
    for test in tests:
        test()
        print("PASS", test.__name__)


if __name__ == "__main__":
    main()
