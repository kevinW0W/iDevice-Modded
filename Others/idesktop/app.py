"""One-click launcher: native iOS 27 mirror (HEVC stream + live touch + keyboard + audio) in an
Edge/Chrome app window, falling back to the classic WDA/Tk viewer on older iOS or on failure.

    python -m idesktop              # native if possible, else classic
    python -m idesktop --classic    # force the classic Tk viewer
"""
from __future__ import annotations

import argparse
import ctypes
import atexit
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from ctypes import wintypes
from pathlib import Path

import requests

from . import device
from .device import CONFIG_DIR, DeviceManager, pmd, tunneld_devices, usbmuxd_running
from . import window_position

LOGS = CONFIG_DIR / "logs"
APP_WINDOW_POSITION = CONFIG_DIR / "app-window-position.json"
NATIVE_MIN_IOS = 27
CAMERA_BUSY = "camera-busy"
keyboard_capture_process = None
_MUTEX = None


def start_keyboard_capture() -> None:
    global keyboard_capture_process
    if os.name != "nt":
        return
    hook = Path(__file__).with_name("keyboard_capture.py")
    if not hook.exists() or keyboard_capture_process is not None:
        return
    keyboard_capture_process = subprocess.Popen([sys.executable, str(hook)],
                                                creationflags=subprocess.CREATE_NO_WINDOW)

    def stop_keyboard_capture() -> None:
        if keyboard_capture_process is not None:
            keyboard_capture_process.terminate()

    atexit.register(stop_keyboard_capture)


def msg(text: str, title: str = "iDesktop", error: bool = False, retry: bool = False,
        yes_no: bool = False) -> bool:
    """Show a message box (the launcher usually runs windowless). Return whether the requested
    Retry or Yes action was chosen."""
    print(text, flush=True)
    if os.name != "nt":
        if sys.platform != "linux":
            return False
        try:
            import tkinter as tk
            from tkinter import messagebox
        except ImportError as e:
            print(f"Could not show a dialog: {e}", flush=True)
            return False
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as e:
            print(f"Could not show a dialog: {e}", flush=True)
            return False
        try:
            if yes_no:
                return messagebox.askyesno(title, text, parent=root)
            if retry:
                return messagebox.askretrycancel(title, text, parent=root)
            if error:
                messagebox.showerror(title, text, parent=root)
            else:
                messagebox.showinfo(title, text, parent=root)
            return False
        finally:
            root.destroy()
    buttons = 0x04 if yes_no else 0x05 if retry else 0  # MB_YESNO / MB_RETRYCANCEL
    flags = (0x10 if error else 0x40) | buttons
    response = ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x40000)
    return response == (6 if yes_no else 4)  # topmost; IDYES / IDRETRY


def restart_usbmuxd(log=print) -> bool:
    """Ask Windows for elevation, restart Apple's device service, and wait for it to return."""
    if os.name != "nt":
        return False
    log("Requesting an Apple Mobile Device Service restart...")
    script = "Restart-Service -Name 'Apple Mobile Device Service' -Force -ErrorAction Stop"
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", "powershell.exe", f'-NoProfile -Command "{script}"', None, 0,
    )
    if result <= 32:
        log("Windows did not start the elevated service restart.")
        return False
    saw_stop = False
    for _ in range(100):
        running = usbmuxd_running()
        if not running:
            saw_stop = True
        elif saw_stop:
            log("Apple Mobile Device Service restarted.")
            return True
        time.sleep(0.25)
    if usbmuxd_running():
        # Some service builds restart too quickly for the local port poll to catch the brief stop.
        log("Apple Mobile Device Service is responding; retrying device discovery.")
        return True
    log("Apple Mobile Device Service did not report a completed restart.")
    return False


def single_instance() -> bool:
    """Named mutex: a second launch would open a second tunnel and knock out the first session."""
    global _MUTEX
    if sys.platform == "linux":
        import fcntl
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        _MUTEX = open(CONFIG_DIR / "launcher.lock", "a+", encoding="utf-8")
        try:
            fcntl.flock(_MUTEX, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            _MUTEX.close()
            _MUTEX = None
            return False
        return True
    if os.name != "nt":
        return True
    _MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\idesktop-launcher")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


# ------------------------------------------------------------------ Apple service (iTunes)
def ensure_usbmuxd(log=print) -> bool:
    """Check that the platform's iPhone USB multiplexing service is available."""
    if usbmuxd_running():
        return True
    if sys.platform == "linux":
        log("usbmuxd is not running. Install the usbmuxd package and make sure its service is active.")
        return False
    log("Starting Apple's device service so Windows can talk to the iPhone...")
    title = "iTunes"
    try:
        # The Store "Apple Devices" app and the Store iTunes both run the service only while open.
        found = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "foreach ($n in 'AppleInc.AppleDevices','AppleInc.iTunes') { $p = Get-AppxPackage $n; "
                                "if ($p) { $id = (Get-AppxPackageManifest $p).Package.Applications.Application.Id; "
                                "Write-Output \"$($p.PackageFamilyName)!$id\"; break } }"],
                               capture_output=True, text=True, timeout=30,
                               creationflags=device.CREATE_NO_WINDOW).stdout.strip().splitlines()
        if found:
            title = "Apple Devices" if "AppleDevices" in found[0] else "iTunes"
            os.startfile(f"shell:AppsFolder\\{found[0].split()[0]}")
        else:
            itunes = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "iTunes" / "iTunes.exe"
            if not itunes.exists():
                return False
            subprocess.Popen([str(itunes)])
    except Exception as e:
        log(f"Could not start iTunes: {e}")
        return False
    for _ in range(120):
        if usbmuxd_running():
            _minimize_window(title)
            return True
        time.sleep(0.5)
    return False


def _minimize_window(title: str) -> None:
    try:
        import win32con
        import win32gui
        for _ in range(10):
            h = win32gui.FindWindow(None, title)
            if h:
                win32gui.ShowWindow(h, win32con.SW_MINIMIZE)
                return
            time.sleep(0.5)
    except Exception:
        pass


# ------------------------------------------------------------------ browser window
def find_browser() -> str | None:
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    local = os.environ.get("LOCALAPPDATA", "")
    for p in (fr"{pf86}\Microsoft\Edge\Application\msedge.exe", fr"{pf}\Microsoft\Edge\Application\msedge.exe",
              fr"{pf}\Google\Chrome\Application\chrome.exe", fr"{local}\Google\Chrome\Application\chrome.exe"):
        if Path(p).exists():
            return p
    return shutil.which("msedge") or shutil.which("chrome")


def _centered_window_bounds(
    work_area: tuple[int, int, int, int],
    scale: float = 1.0,
    max_height: int = 900,
    margin: int = 10,
) -> tuple[int, int, int, int]:
    left, top, right, bottom = (int(value / scale) for value in work_area)
    work_width = max(1, right - left)
    work_height = max(1, bottom - top)
    height = min(max_height, max(1, work_height - 2 * margin),
                 max(1, int((work_width - 2 * margin) / 0.52)))
    width = max(1, int(height * 0.52))
    x = left + (work_width - width) // 2
    y = top + (work_height - height) // 2
    return width, height, x, y


def _app_window_bounds(
    work_areas: list[tuple[int, int, int, int]],
    scale: float,
    saved_position: tuple[int, int] | None,
) -> tuple[int, int, int, int]:
    width, height, x, y = _centered_window_bounds(work_areas[0], scale)
    if saved_position is not None:
        logical_areas = [tuple(int(value / scale) for value in area) for area in work_areas]
        x, y = window_position.clamp_position(*saved_position, logical_areas, width, height)
    return width, height, x, y


def _browser_window_position(process_id: int) -> tuple[int, int] | None:
    if os.name != "nt":
        return None

    user32 = ctypes.windll.user32
    position = None
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL

    @callback_type
    def visit(hwnd, _data):
        nonlocal position
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        process = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process))
        if process.value != process_id:
            return True
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, len(title))
        if title.value != "iDesktop" and not title.value.startswith("iDesktop ("):
            return True
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        position = (rect.left, rect.top)
        return False

    user32.EnumWindows(visit, 0)
    return position


def _save_browser_window_position(process_id: int) -> None:
    position = _browser_window_position(process_id)
    if position is not None and window_position.load_position(APP_WINDOW_POSITION) != position:
        window_position.save_position(APP_WINDOW_POSITION, *position)


def open_app_window(url: str) -> subprocess.Popen | None:
    if sys.platform == "linux":
        if not webbrowser.open(url, new=1):
            raise RuntimeError("Could not open the viewer in the system's default browser.")
        return None
    exe = find_browser()
    if not exe:
        os.startfile(url)
        return None
    profile = CONFIG_DIR / "browser-profile"
    # Center on the primary work area, or restore the last location on any connected monitor.
    work_areas = [(0, 0, 1280, 900)]
    scale = 1.0
    try:
        work_areas = window_position.monitor_work_areas()
        scale = ctypes.windll.shcore.GetScaleFactorForDevice(0) / 100 or 1
    except Exception:
        pass
    if not work_areas:
        work_areas = [(0, 0, 1280, 900)]
    saved_position = window_position.load_position(APP_WINDOW_POSITION)
    w, h, x, y = _app_window_bounds(work_areas, scale, saved_position)
    # A dedicated profile means this process owns the window: it exits when the window closes.
    extra = []
    if os.environ.get("IDESKTOP_DEVTOOLS"):  # debugging only: tools/cdp.py talks to this port
        extra.append(f"--remote-debugging-port={os.environ['IDESKTOP_DEVTOOLS']}")
    return subprocess.Popen([exe, f"--app={url}", f"--window-size={w},{h}", f"--window-position={x},{y}",
                             f"--user-data-dir={profile}",
                             "--no-first-run", "--no-default-browser-check",
                             "--autoplay-policy=no-user-gesture-required",
                             # Keep decoding while the window is in the background/covered: if
                             # Edge throttles it, coming back shows a stale frame and "Stream
                             # offline" until the next keyframe.
                             "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                             "--disable-background-timer-throttling",
                             # Edge signs this private profile into the Windows account and syncs
                             # the user's extensions into it, which then open their own windows.
                             "--disable-extensions", "--disable-component-extensions-with-background-pages",
                             "--disable-sync", *extra])


# ------------------------------------------------------------------ native session
def _alive(url: str) -> bool:
    try:
        return requests.get(url, timeout=1.5).ok
    except Exception:
        return False


RECONNECT_EXIT = 3   # native.py exits with this when its tunnel to the phone dies
DISCONNECT_EXIT = 4  # ...and with this when the user clicked Disconnect
RECONNECT_FLAG = "reconnect.request"
USB_RECONNECT_GRACE = 12


def run_native(udid: str, transport: list[str], wda_bundle: str | None, wifi_host: str | None = None,
               log=print, retarget=None) -> bool:
    """Run the HD stream in an app window. When the phone drops (Wi-Fi gone, cable pulled, phone
    restarted) the stream process exits and, while the window stays open, `retarget()` is polled
    for a fresh (transport, wifi_host) and the stream restarted on the same port; the page
    reconnects by itself."""
    procs: list[subprocess.Popen] = []
    port, ext_port, wda_port = device.free_port(8080), device.free_port(8091), device.free_port(8100)
    ctl_port = device.free_port(ext_port + 10)
    cwd = str(Path(__file__).resolve().parents[1])
    LOGS.mkdir(parents=True, exist_ok=True)

    def start_stream(tr: list[str], host: str | None) -> subprocess.Popen:
        # WDA is reached through the stream's own tunnel (the stream process relays it on
        # wda_port), so it keeps working over Wi-Fi after the cable is pulled.
        args = ["-m", "idesktop.native", "--port", str(port), "--ext-port", str(ext_port),
                "--wda-port", str(wda_port)]
        if ctl_port:
            args += ["--ctl-port", str(ctl_port)]
        if wda_bundle:
            args += ["--wda-bundle", wda_bundle]
        if host:
            args += ["--wifi-host", host]  # used only if the USB route fails
        f = open(LOGS / "native.log", "w", encoding="utf-8", errors="replace")
        return subprocess.Popen([device._python(), *args, "--", *tr], stdout=f, stderr=subprocess.STDOUT,
                                env=device._env(), cwd=cwd, creationflags=device.CREATE_NO_WINDOW)

    try:
        hf = open(LOGS / "helper.log", "w", encoding="utf-8", errors="replace")
        helper_args = [device._python(), "-m", "idesktop.native", "--helper-only",
                       "--ext-port", str(ext_port), "--wda-port", str(wda_port)]
        if ctl_port:
            helper_args += ["--ctl-port", str(ctl_port)]
        procs.append(subprocess.Popen(helper_args,
                                      stdout=hf, stderr=subprocess.STDOUT, env=device._env(), cwd=cwd,
                                      creationflags=device.CREATE_NO_WINDOW))
        stream = start_stream(transport, wifi_host)
        procs.append(stream)
        url = f"http://127.0.0.1:{port}/"
        log("Starting the screen stream...")
        for _ in range(60):
            if stream.poll() is not None:
                tail = (LOGS / "native.log").read_text(errors="replace")[-1500:]
                log("Native stream failed to start:\n" + tail)
                if "camera or microphone is in use" in tail:
                    return CAMERA_BUSY
                return False
            if _alive(url):
                break
            time.sleep(0.5)
        else:
            return False
        log(f"Streaming at {url}")
        win = open_app_window(url)

        def browser_open() -> bool:
            return win is None or win.poll() is None

        while browser_open():
            if win is not None:
                _save_browser_window_position(win.pid)
            time.sleep(1)
            if stream.poll() is None:
                continue
            if win is None and stream.returncode == 0:
                return True
            if stream.returncode == DISCONNECT_EXIT:
                # The user clicked Disconnect: phone released, window kept. Wait for Reconnect
                # (the viewer asks the helper, which drops a flag file) or for the window to close.
                log("Disconnected by the user; waiting for Reconnect...")
                flag = CONFIG_DIR / RECONNECT_FLAG
                flag.unlink(missing_ok=True)
                while browser_open() and not flag.exists():
                    if win is not None:
                        _save_browser_window_position(win.pid)
                    time.sleep(0.5)
                flag.unlink(missing_ok=True)
                if not browser_open():
                    break
            log(f"Lost the phone (stream exit code {stream.returncode}); reconnecting...")
            nxt = None
            while browser_open() and nxt is None:
                if win is not None:
                    _save_browser_window_position(win.pid)
                try:
                    nxt = retarget() if retarget else (transport, wifi_host)
                except Exception as e:
                    log(f"reconnect: {e}")
                if nxt is None:
                    time.sleep(4)
            if nxt is None:
                break
            stream = start_stream(*nxt)
            procs.append(stream)
            for _ in range(40):  # don't spin if it dies straight away (e.g. phone still locked)
                if stream.poll() is not None or _alive(url):
                    break
                time.sleep(0.5)
            if stream.poll() is not None:
                time.sleep(4)
        return True
    finally:
        # Quitting: let the stream end Automation on the phone first (a killed process leaves the
        # WDA runner and its "Automation Running" notice going), then stop everything.
        live = [p for p in procs if p.poll() is None]
        if live:
            try:
                import urllib.request
                urllib.request.urlopen(urllib.request.Request(
                    f"http://127.0.0.1:{ctl_port}/shutdown", data=b"{}", method="POST"), timeout=2).close()
                procs[-1].wait(timeout=6)
            except Exception as error:
                log(f"Graceful stream shutdown failed: {error}")
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass


def pick_transport(dm: DeviceManager, log=print, quiet: bool = False,
                   usb_only: bool = False) -> tuple[str, list[str], str, str | None] | None:
    """Returns (udid, device args, iOS version, Wi-Fi fallback IP) or None.
    quiet avoids setup dialogs; usb_only delays wireless fallback during reconnect."""
    usb = []
    try:
        usb = dm.list_usb()
    except Exception as e:
        log(str(e))
    if usb:
        d = usb[0]
        udid = d.get("UniqueDeviceID") or d.get("Identifier")
        dm.cfg.update(udid=udid, product_type=d.get("ProductType"), device_name=d.get("DeviceName"))
        device.save_config(dm.cfg)
        while True:
            try:
                device.prepare_usb_device(udid, log)
                break
            except device.SetupNeeded as e:
                if quiet:
                    log(f"reconnect: {e}")
                    return None
                if not msg(str(e), "iDesktop setup", retry=True):
                    raise SystemExit(0)
        pmd("lockdown", "wifi-connections", "on", "--udid", udid, timeout=20)
        device.ensure_wifi_pairing(udid)  # so the next start can be cable-free
        log(f"Found {d.get('DeviceName', 'iPhone')} over USB; using the wired userspace tunnel.")
        return udid, ["--userspace", "--udid", udid], str(d.get("ProductVersion", "0")), None
    if usb_only:
        return None
    # No cable: the no-admin tunnel can still be dialled over Wi-Fi straight to the phone's last
    # known IP (native.patch_wifi_fallback); needs "Wi-Fi connections" on, set while plugged in.
    ios = str(dm.cfg.get("ios", "0"))
    if dm.cfg.get("udid") and ios.split(".")[0].isdigit() and int(ios.split(".")[0]) >= NATIVE_MIN_IOS:
        ip = device.find_phone_on_wifi(dm.cfg["udid"], dm.cfg.get("ip"), log)
        if ip:
            log(f"No USB iPhone found; connecting over Wi-Fi to {ip}...")
            dm.cfg["ip"] = ip
            device.save_config(dm.cfg)
            return dm.cfg["udid"], ["--userspace", "--udid", dm.cfg["udid"]], ios, ip
    if quiet:
        return None  # never pop an admin prompt from a background reconnect
    # Older iOS: a running tunneld (admin) can reach the phone over Wi-Fi.
    td = tunneld_devices()
    if td is None and dm.cfg.get("udid"):
        log("No USB iPhone found; trying Wi-Fi (needs the admin tunnel)...")
        device.start_tunneld_elevated(log)
        for _ in range(20):
            td = tunneld_devices()
            if td:
                break
            time.sleep(1)
    if td:
        udid = dm.cfg.get("udid") if dm.cfg.get("udid") in td else next(iter(td))
        return udid, ["--tunnel", udid], str(dm.cfg.get("ios", "27")), None
    return None


def main() -> None:
    if sys.stdout is None or sys.stderr is None:  # pythonw: keep a log instead of failing silently
        LOGS.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(LOGS / "launcher.log", "w", encoding="utf-8", errors="replace", buffering=1)
    try:
        _main()
    except Exception:
        import traceback
        traceback.print_exc()
        msg("iDesktop hit an error:\n\n" + traceback.format_exc()[-800:], error=True)


def _main() -> None:
    ap = argparse.ArgumentParser(description="Mirror and control an iPhone from your desktop.")
    ap.add_argument("--classic", action="store_true", help="use the WDA/Tk viewer")
    a, rest = ap.parse_known_args()

    if not single_instance():
        msg("iDesktop is already running.")
        return
    start_keyboard_capture()
    if a.classic:
        sys.argv = [sys.argv[0], *rest]
        from .controller import main as classic
        return classic()

    if not ensure_usbmuxd():
        if sys.platform == "linux":
            msg("Couldn't connect to usbmuxd. Install it with your distribution's package manager "
                "and make sure the service is running.", error=True)
        else:
            msg("Couldn't start Apple's device service. Open iTunes once, then try again.", error=True)
        return
    dm = DeviceManager(print)
    pick = pick_transport(dm)
    if not pick:
        if sys.platform == "linux":
            msg("No iPhone found. Connect it over USB, unlock it, and tap Trust on the phone. "
                "Check that usbmuxd is running and the user has permission to access the device.",
                error=True)
            return
        if msg("No iPhone was found. Would you like to restart Apple Mobile Device Service and try again?",
               "iDesktop device check", error=True, yes_no=True):
            if restart_usbmuxd():
                pick = pick_transport(dm)
        if not pick:
            msg("No iPhone found. Plug it in by USB, unlock it, and tap Trust.", error=True)
            return
    udid, transport, ios, wifi_host = pick
    dm.cfg["ios"] = ios
    device.save_config(dm.cfg)

    try:
        major = int(ios.split(".")[0])
    except ValueError:
        major = 0
    if major >= NATIVE_MIN_IOS:
        try:
            bundle = dm.find_wda_bundle(["--udid", udid]) if transport[0] != "--tunnel" else \
                dm.find_wda_bundle(transport)
        except Exception:
            bundle = None
        if bundle:
            dm.cfg["wda_bundle"] = bundle
            device.save_config(dm.cfg)
        else:
            bundle = dm.cfg.get("wda_bundle")  # no cable: the app lookup needs USB; reuse the last one
        usb_wait_started = time.monotonic()

        def retarget():
            nonlocal usb_wait_started
            usb_only = time.monotonic() - usb_wait_started < USB_RECONNECT_GRACE
            pick2 = pick_transport(dm, quiet=True, usb_only=usb_only)
            if pick2:
                usb_wait_started = time.monotonic()
            return (pick2[1], pick2[3]) if pick2 else None

        r = run_native(udid, transport, bundle, wifi_host, retarget=retarget)
        if r is True:
            return
        if not bundle:
            # Basic mode is WebDriverAgent's screenshot stream; without the extra there's no fallback.
            why = ("iOS pauses HD mirroring while a call or an app is using the camera or microphone."
                   if r == CAMERA_BUSY else
                   f"HD mirroring failed to start. Details: {LOGS / 'native.log'}")
            msg(why + "\n\nLite mode (which keeps working during calls) needs the optional WebDriverAgent "
                "extra - see the README. Otherwise, try again after the call.", error=r != CAMERA_BUSY)
            return
        if r == CAMERA_BUSY:
            # iOS blocks the HD mirror while anything holds the camera/mic (calls, FaceTime...).
            # The WDA screenshot stream isn't subject to that, so keep working in basic mode.
            notice = ("HD mirroring is paused by iOS while a call or an app is using the camera/mic. "
                      "Using Lite mode; reopen iDesktop after the call for HD.")
        else:
            notice = f"HD mirroring failed to start; using Lite mode. Details: {LOGS / 'native.log'}"
        rest = [*rest, "--notice", notice]
        print(notice)
    sys.argv = [sys.argv[0], "--autoconnect", *rest]
    from .controller import main as classic
    classic()


if __name__ == "__main__":
    main()
