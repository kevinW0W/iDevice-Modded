<p align="center">
  <img src="assets/idesktop.png" width="128" alt="iDesktop icon">
</p>

<h1 align="center">iDesktop</h1>

<p align="center">
  <b>Use your iPhone from your desktop.</b><br>
  A live phone mirror with PC controls, optional floating frame, and USB or Wi-Fi connectivity.
</p>

> **Community fork:** This project is based on [realxhabib/iDesktop](https://github.com/realxhabib/iDesktop),
> originally published under the GNU GPL-3.0 license. Original authors and contributors retain credit
> for their work; changes in this fork are maintained separately.

<p align="center">
  <a href="https://github.com/kevinW0W/iDevice-Modded/actions/workflows/ci.yml"><img src="https://github.com/kevinW0W/iDevice-Modded/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="GPL-3.0"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4" alt="Windows 10 | 11">
</p>

<!-- Add a screenshot or GIF here, e.g. docs/screenshot.png -->

## Features

- **Live screen mirroring**: stream your iPhone to Windows with touch input, keyboard support, and audio.
- **Phone-shaped window**: use the full viewer or a movable floating phone with working side buttons.
- **Pro Notch toggle**: turn the Dynamic Island overlay on or off. It follows the live mirror when the phone rotates and in floating mode.
- **Desktop controls**: tap, swipe, scroll, type, and use shortcuts for Home, App Switcher, Control Center, Notifications, Spotlight, Siri, and more.
- **Audio and clipboard**: play phone audio on the PC and sync text and images both ways.
- **USB or Wi-Fi**: connect by cable first, then use a paired phone over the same network.
- **LAN browser sharing**: optionally open the live viewer on another device over HTTPS, with interactive controls.
- **Display tools**: the mirror auto-fits in the available viewer space and the control dock stays centered beneath it. **More** expands or collapses the side panels; also includes auto-rotate, pinch zoom, screenshots, Desktop Mode, and a full-screen Big Screen view.

Everything runs locally; LAN sharing is off until you enable it and does not use a cloud service.

### Share the viewer on your local network

With a live mirror open, select **Share IP** in the classic HD toolbar, or **More > Share IP** in
Floating Phone mode. By default iDesktop starts an HTTPS listener and copies a temporary,
token-protected link. Windows uses TCP port **67** (also written **0067**); Linux keeps TCP port **6700**. A popup
shows the IP:port and the full link; the classic window also shows
the active IP:port in its top bar. Open the full link on another device on your local network. The
browser will warn that the certificate is self-signed; accept it only if you trust this PC and the
network. The link allows interactive viewing and control, so share it only with people you trust.
The **Allow Public (unsafe)** checkbox is off by default. Turn it on before starting sharing to
remove the access token: anyone who can reach the PC's IP address and port—including through a
router port-forward—can view and control the phone until you stop sharing. Use this only on a
trusted network. The sharing popup also has this checkbox and an **Apply** button;
applying a changed mode issues a fresh link and disconnects existing viewers.
The popup's **Allow H.264 (Airplay)** option starts the bundled UxPlay AirPlay receiver named
`iDevice <Device name>`. The advertised name is normalized to ASCII for Windows UxPlay compatibility;
if the device name has no ASCII characters, the receiver is named `iDevice iPhone`. When an AirPlay
mirror is connected, browsers that fail the HEVC support check use its H.264 video, relayed as MJPEG.
When the viewer's **Sound** control is enabled, audio switches to the AirPlay feed while connected
and returns to the native stream audio after disconnect. HEVC-capable browsers keep using the normal
video stream.
The **WDA Video support** checkbox enables the shared viewer's lower-rate WebDriverAgent fallback
when AirPlay has no picture or iOS pauses HD. Automation must already be running on the phone;
enabling this option does not start it. The fallback uses the Smooth MJPEG preset and reconnects
after a stalled feed.
The Windows installer includes UxPlay and its GStreamer runtime, so no separate UxPlay installation
is needed. Building the installer also stages the generated runtime in `Others\uxplay`, so a
source-checkout launch uses it too; this generated folder is rebuilt from the pinned source and is
ignored by Git. Set `IDESKTOP_UXPLAY` only if you want to override the bundled receiver, then restart
iDesktop and choose `iDevice <Device name>` from the iPhone's **Screen Mirroring** menu. The installer
adds a UxPlay-specific inbound firewall rule for the **Private** and **Public** profiles, restricted
to the local subnet, and removes it on uninstall. Devices on the same subnet can reach the receiver
even when Windows classifies that network as Public, so use AirPlay only on networks you trust. A
source-checkout launch needs the same rule for `Others\uxplay\bin\uxplay.exe`. The installed UxPlay
source archive, license, and runtime notices are kept under the app's `uxplay\licenses` directory.

In Floating Phone mode the sharing popup opens in a separate window, like Game Key Mapping; in
Classic mode it stays as a dialog in the viewer.
The shared page keeps the Classic HD layout. Select **Floating Phone** to open the mirror with its
phone tools in Document PiP, or in a separate floating window on browsers without Document PiP.
iDesktop lets you resize the floating window; the phone and tools adapt to its new size. If popups
are blocked, the browser may fall back to video-only PiP; use the browser tab for phone tools in
that mode. On mobile browsers, Floating Phone uses
video-only PiP when available; the PiP video is for viewing, and touch controls remain in the tab.
Select **Stop sharing** in the host viewer to revoke the link and close the listener. If prompted,
allow iDesktop through the firewall on a trusted **Private** network only. The selected port must
be available; iDesktop reports an error instead of switching to another port if Windows reserves it.

HEVC is decoded by the browser/device opening the link. Windows may need Microsoft's HEVC Video
Extensions; other devices need a browser with HEVC WebCodecs support.
Safari/WebKit desktop browsers without Document PiP can use the separate-window fallback. Mobile
Safari uses video PiP where its WebKit APIs and canvas video capture are available. iOS 12/iPadOS 12
cannot decode this viewer's HEVC WebCodecs stream. Shared links open a low-bandwidth MJPEG
compatibility viewer on iOS 12/iPadOS 12 instead; it supports taps and drags but requires
WebDriverAgent and the Share IP **WDA Video support** option, and does not include the full viewer's
audio or advanced controls.

## Requirements

| | |
|---|---|
| PC | 64-bit Windows 10 (1809+) or Windows 11, with Microsoft Edge (preinstalled); or experimental Linux support (see the [Linux guide](../Linux/README.md)) |
| iPhone | **iOS 27 or newer** for the HD mirror. iOS 17-26 only gets Lite mode (needs the [extra](#optional-extra-webdriveragent)). |
| Apple driver | The [Apple Devices](https://apps.microsoft.com/detail/9NP83LWLPZ9K) app or iTunes from the Microsoft Store (the installer gets it for you) |
| Video | A GPU that decodes HEVC, plus Microsoft's [HEVC Video Extensions](https://apps.microsoft.com/detail/9NMZLZ57R3T7) on most PCs |
| Cable | A USB cable for the first start; after that, Wi-Fi works too |

Tested on an iPhone 16 Pro Max running iOS 27.0.1 and on Windows 11. Reports from other setups are very welcome; please [open an issue](../../issues).

Linux support is experimental and uses the same Python application source with Linux-specific
device, browser, and packaging paths. The `.deb` package targets Ubuntu 24.04 x86_64; other
distributions are not yet tested. The floating phone window and Windows-specific window
controls are not available on Linux.

## Install

Download and run the latest **iDevice-Modded-Setup** from the [GitHub Releases](https://github.com/kevinW0W/iDevice-Modded/releases) page. The installer uses the iDevice Modded name and branded setup UI and installs to **Program Files** (64-bit Windows; administrator permission required).

It detects compatible 64-bit Python 3.13 installations and reuses one when available, creating an app-local virtual environment instead of installing Python again. Otherwise, it can install its bundled private Python 3.13 runtime. The packages in `requirements.txt` are bundled and installed offline without changing your system Python. The installer offers Start Menu and desktop shortcuts, plus optional Apple Devices installation from the Microsoft Store. Its framed iDesktop artwork is embedded and shown during installation. Uninstall iDevice Modded from **Settings > Apps** or the Start Menu; your settings and logs in `%APPDATA%\iDesktop` are kept.

The existing no-admin PowerShell install remains available for development:

```powershell
irm https://raw.githubusercontent.com/kevinW0W/iDevice-Modded/main/Others/install.ps1 | iex
```

The application source, build tools, and project files live in `Others`. Start Menu and desktop
shortcuts launch the app through the windowless Python runtime directly, without an extra launcher
script. The splash opens centered on first launch, remembers its last position, and returns to a
connected monitor if the display layout changes. It uses custom draggable window chrome with
matching minimize and close buttons, and does not stay above other apps. While startup continues,
its taskbar button lets you restore the splash after minimizing it. The Edge app window also
remembers its position, restores to a connected monitor, and opens centered on first launch in the
usable desktop area, accounting for the taskbar and display scaling. The floating mirror stays
minimized until you restore it. The root batch remains available for launching from a checkout or
the installed app directory.

To build the Windows installer locally, install Inno Setup 6, 64-bit Python 3.13, and MSYS2 on
Windows. In an MSYS2 UCRT64 environment, install `mingw-w64-ucrt-x86_64-cmake`,
`mingw-w64-ucrt-x86_64-gcc`, `mingw-w64-ucrt-x86_64-ninja`,
`mingw-w64-ucrt-x86_64-libplist`, `mingw-w64-ucrt-x86_64-gstreamer`,
`mingw-w64-ucrt-x86_64-gst-plugins-base`, and `mingw-w64-ucrt-x86_64-gst-plugins-good`.
Then run `python tools\build_installer.py` from `Others`. The build verifies Python's official
installer checksum, builds a pinned UxPlay source revision, and puts UxPlay, its GStreamer runtime,
the source archive and license materials, Python, and dependency wheels inside the generated
`dist\iDevice-Modded-Setup-<version>-x64.exe`.

The GitHub Actions **Create Installer** workflow builds the Windows installer and Ubuntu 24.04
Linux package for the same project version. It runs automatically when a version tag is pushed.
To publish manually without pushing a tag, update the version in `pyproject.toml`,
`idesktop/__init__.py`, and `installer/idesktop.iss`, commit and push those changes to `main`, then
run **Create Installer** from the Actions tab with `main` selected and `release_tag` left blank.
The workflow creates the matching `v<version>` tag and release with both platform assets. To
rebuild an existing release, provide its matching tag in `release_tag`.

## First start

1. Plug the iPhone in with a cable and unlock it.
2. Open **iDesktop**. A laptop-style splash shows startup progress and recent log lines while it connects. It remembers its last position, and will be brought back on-screen if its monitor is disconnected. Drag it by the custom header, or use its custom minimize button to send it to the taskbar; click its taskbar button to restore it while startup continues.
3. Follow the prompts. They appear only the first time:
   - **Trust This Computer?** Tap *Trust* on the iPhone and enter your passcode.
   - **Developer Mode** (the HD mirror needs it): on the iPhone, open Settings > Privacy & Security > Developer Mode and turn it on. The phone restarts. Then tap *Turn On* and click *Retry*.
   - iDesktop downloads Apple's developer disk image for your iOS version (about 20 MB).

The phone then appears on your desktop. From now on, opening iDesktop goes straight to it.

## Using it

| | |
|---|---|
| Tap / swipe | Click / drag on the screen |
| Scroll | Mouse wheel (Shift+wheel scrolls sideways) |
| Home / App Switcher | The bar under the phone: click for Home; double-click, drag it up or right-click for the App Switcher |
| Long press | Right-click (hold it as long as you like; right-drag to move icons) |
| Home | Middle-click the screen, or Ctrl+H |
| Move the phone | Drag its rim |
| Controls | The round **⋯** button next to the phone, Ctrl+M, or right-click the rim |
| Mirror cutout | Cycle between the iPhone 12 notch, Pro Dynamic Island, and hidden; the overlay appears on the mirror and in normal, floating, and browser PiP views |
| Bigger / smaller | Ctrl+↑ / Ctrl+↓ |
| Side buttons | Click (or hold) the buttons on the rim: action, volume, power |
| Desktop Mode | Controls > Desktop Mode: extra-small, iPad-like text (click again to restore your text size) |
| Screenshot | Ctrl+P, saved to Downloads at full resolution |
| Keyboard | Just type. Win = ⌘, Ctrl+L = lock, Ctrl+[ / ] = volume, Ctrl+S = Siri. While iDesktop is focused, Ctrl+Alt+Shift+Win toggles Windows-key Command capture; Win+L is blocked to prevent locking Windows. Outside iDesktop the Windows key works normally. |
| Game key mappings | **Key Mapping** in the toolbar or **Controls > Game Key Mapping**: place tap targets and a WASD stick on the phone screen. |
| Passcode keypad | **Passcode** in the toolbar opens iDesktop's custom keypad; in Floating Phone use **⋯ > Passcode**. It does not wake the phone or read/save the passcode. |
| On screen Keyboard | In the Classic window, find it in the **Device** panel directly below **Screenshot**; in Floating Phone, choose **⋯ > On screen Keyboard**. Its blue highlight reflects the last toggle sent by iDesktop; iOS does not report the true keyboard state, so toggling it directly on the phone can desynchronize the indicator. |
| Custom keyboard | Click **Passkeys** in the toolbar, or **⋯ > Passkeys** in Floating Phone, to open a QWERTY keyboard that types into the focused iPhone field. It includes letters, numbers, symbols, Shift, Backspace, Space, and Return. It sends key presses to the phone and does not access saved Apple Passkeys. |
| Classic window | Controls > Classic window (toolbar, accessibility and clipboard panels) |

### Floating controls

The floating controls are stacked vertically beside the phone: **⋯**, pushpin, then minimize. The window is kept above other windows when iDesktop starts. Click the pushpin to toggle always-on-top; your choice is saved for next time. The minus button minimizes. Click **⋯** (or press Ctrl+M) for the other controls, including **Pro Notch: on/off**. Hover over a button in the app for a reminder.

| Button | What it does |
|---|---|
| **Home** | Goes to the home screen. Same as middle-clicking the screen, or Ctrl+H. |
| **App Switcher** | Shows your recent apps (a double press of Home). |
| **Back** | Swipes in from the left edge, which is "back" in most apps. |
| **Control Center** | Swipes down from the top-right corner. |
| **Notifications** | Swipes down from the top-left corner. |
| **Spotlight** | Opens search on the home screen. |
| **Siri** | Holds the side button to start Siri (Ctrl+S). |
| **Passcode** | Opens iDesktop's custom keypad for entering the iPhone passcode when iOS hides its own keys. It does not wake the phone or reveal/store the passcode. |
| **On screen Keyboard** | Shows or hides the iPhone's built-in software keyboard in a focused text field. |
| **Passkeys** | Opens the custom QWERTY keyboard for typing into the focused iPhone field. It sends key presses to the phone; it does not read or use saved Apple Passkeys. |
| **Game Key Mapping** | Opens the shared tap-target and WASD-stick editor; it opens in a separate window while floating. |
| **Zoom in / Zoom out** | A two-finger pinch at the centre of the screen. Ctrl + mouse wheel pinches where the mouse is. *Needs Automation.* |
| **Screenshot** | Saves the phone's screen to Downloads at full resolution (Ctrl+P). |
| **Desktop Mode** | Switches the phone to extra-small text, so apps fit more on screen, a bit like an iPad. Click again to restore your text size. |
| **PC sound: on / off** | Plays (or stops playing) the phone's sound through this PC. Turning it on also sets the iPhone volume to 0%. iOS may mute the mirrored PC audio at zero volume. |
| **Sound on PC only** | Sets the iPhone volume to 0% without raising it again. iOS may also mute audio mirrored to this PC. |
| **Pro Notch: on/off** | Shows or hides the Pro-style Dynamic Island overlay. It follows the mirrored screen's orientation in normal and floating views; it does not change the iPhone display or saved screenshots. |
| **Dim phone** | Turns the phone's own screen down to minimum brightness. The mirror on your PC stays fully bright, so you can use the phone from the PC while it sits there almost dark. Click again (*Undim phone*) to bring it back. For near-black, also turn on Settings > Accessibility > Display & Text Size > *Reduce White Point*; you can put it on a triple-click with Accessibility Shortcut. |
| **Automation: on / off** | Turns the [WebDriverAgent](#optional-extra-webdriveragent) helper on or off (see below). |
| **Bigger / Smaller** | Resizes the phone (Ctrl+↑ / Ctrl+↓). |
| **Scroll speed** | How far one mouse-wheel notch scrolls: click to cycle Slowest, Slow, Normal, Fast, Fastest (remembered). |
| **Refresh** | Reloads the viewer and reconnects the picture, if it ever looks frozen while taps still work (same as F5). iDesktop also does this by itself after reconnecting. |
| **Classic window** | Switches to a normal window with a toolbar, accessibility settings, a clipboard panel and Big Screen. |
| **Disconnect** | Stops mirroring and releases the phone (its "Automation Running" notice goes away too), but keeps the floating phone on your desktop with a **Reconnect** button. |
| **Minimize / Quit** | Minimizes or closes iDesktop. Quitting also ends Automation on the phone, so its "Automation Running" notice goes away; it starts again next time if you left it on. |

### Automation

**Automation** is the WebDriverAgent helper running on your phone. It's Apple's UI-testing tool, installed as an [optional extra](#optional-extra-webdriveragent). In short:

| | Automation off (or not installed) | Automation on |
|---|---|---|
| HD mirror, touch, scrolling, keyboard, sound, clipboard | ✅ | ✅ |
| Dim phone, Desktop Mode, screenshots, wireless | ✅ | ✅ |
| Auto-rotate for landscape apps | – | ✅ |
| Pinch zoom (Zoom in/out, Ctrl + wheel) | – | ✅ |
| Keep using the phone during calls ([Lite mode](#lite-mode)) | "Paused during your call" message | ✅ |
| "Automation Running" notice on the phone | none | shown |

The buttons that need it look dimmed in the controls while it's off. In detail, iDesktop uses it for:

- **Auto-rotate:** the mirror turns sideways when an app goes landscape.
- **Pinch zoom.**
- **[Lite mode](#lite-mode) during calls:** iOS stops sending the HD video while a call or the camera is active; iDesktop switches to Automation's own screen feed so you can keep using the phone until HD returns.

While Automation is on, iOS shows an **"Automation Running"** notice on the phone. Switch it off in the controls, or hold both volume buttons on the phone, and the notice goes away. Auto-rotate, pinch and the call backup pause until you switch it back on. Everything else keeps working: the HD mirror, touch, scrolling, keyboard and sound. iDesktop remembers your choice.

If you haven't installed the WebDriverAgent extra, the Automation button doesn't appear at all.

### Passcode keypad

iOS hides its passcode keypad from screen mirroring, so on the lock screen or the "Enable UI Automation" prompt you'd see the prompt but no keys. iDesktop puts its own keypad over the phone's screen when needed, or on demand with **Controls > Passcode**. Opening that control only shows the custom keypad; it does not wake the phone. If the passcode-entry screen is not up yet, use **Show it** on the custom keypad. Its keys type the digits on the phone; click them at any pace. iOS checks 4- and 6-digit codes by itself; for any other length (or a letters passcode, typed on your PC keyboard) press Done or Enter at the end. Each new code first clears anything stray clicks already typed. Your PC keyboard's number keys and Enter work too. iDesktop does not read or save your passcode.

### Lite mode

During a phone or FaceTime call (or whenever an app is using the camera or microphone), iOS stops sending the HD video. With Automation on, iDesktop switches to **Lite mode** by itself: the phone stays live on your desktop and you keep controlling it as normal, at a lower frame rate and resolution. HD comes back automatically once the call ends. Without Automation you'll see a "paused during your call" message until then.

### Game key mappings

Open **Key Mapping** in the toolbar to edit directly in the Classic viewer. In Floating mode, choose **Controls > Game Key Mapping** to open a separate editor window and keep the phone uncluttered. Add a mapping, click the live preview to place its target, select **Record key**, then press a key and save. Choose an action for a tap, hold, long press, double tap, or swipe; swipe mappings have a separately editable end point. Drag targets to reposition them, and use **Place WASD stick** for continuous directional input. The saved layout is shared by HD, Lite, and floating views on this PC.

The viewer's native touch input is single-finger: only one control can touch the phone at a time. WASD steers one continuous touch; a mapped action releases it while tapping, holding, or swiping its target, then resumes steering if a direction key is still held. Mappings are saved locally in the viewer and are not organized into per-game profiles.

### Sound

Sound comes through the PC automatically, from any app except Apple Music, whose protected audio iOS won't share. The phone keeps playing too, because iOS has no "PC only" switch. Turning **PC sound** on (or **Controls > Sound on PC only**) sets the iPhone's volume to 0% and does not raise it afterward. iOS may also mute the audio mirrored to the PC at zero volume.

### Wireless

There's nothing extra to set up: start iDesktop once with the cable, and from then on it also starts with no cable. Keep the PC and iPhone on the same network (any Wi-Fi, or the PC on the iPhone's own Personal Hotspot); iDesktop finds the phone even if its address or the network changes. If the connection drops (Wi-Fi hiccup, phone restarted, cable pulled), the window stays open and the mirror reconnects by itself.

Video over Wi-Fi depends on your network; a cable gives the lowest latency.

### Optional extra: WebDriverAgent

These features need Appium's [WebDriverAgent](https://github.com/appium/WebDriverAgent) sideloaded onto the phone with your Apple ID:
- Pinch zoom
- Auto-rotate for landscape apps
- **[Lite mode](#lite-mode)**, which keeps working during phone and FaceTime calls (iOS pauses the HD mirror while the camera or microphone is in use)

To set it up:

```powershell
powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\iDesktop\app\extras\install-wda.ps1"
```

You can [download the unsigned WebDriverAgent 16.12.8 IPA](https://github.com/kevinW0W/iDevice-Modded/releases/download/v0.1.0/WebDriverAgent-16.12.8-unsigned.ipa) directly from the release and sign it with your own Apple ID in [Sideloadly](https://sideloadly.io). Or run the script above; it downloads Appium's [official WebDriverAgent runner package](https://github.com/appium/WebDriverAgent/releases/download/v16.12.8/WebDriverAgentRunner-Runner.zip), builds `WebDriverAgent.ipa` in `%APPDATA%\iDesktop`, and opens its location. The IPA is unsigned and must be sideloaded with your own Apple ID. With a free Apple ID the app has to be re-sideloaded every 7 days; with a paid developer account, once a year.

## Troubleshooting

For detailed, step-by-step fixes, start with the [Q_A.md troubleshooting guide](Q_A.md). If the issue
continues, use the [bug report form](../.github/ISSUE_TEMPLATE/bug_report.yml) and review logs before
sharing them.

| Problem | Fix |
|---|---|
| "No iPhone found" | Use a data cable (not charge-only), unlock the phone, and make sure the Apple Devices app or iTunes is installed. |
| Window title says "iDesktop (Lite mode)" and the old toolbar layout appears | This is the classic WebDriverAgent fallback, not a separate Lite edition. It appears when HD mirroring cannot start; see `%APPDATA%\iDesktop\logs\native.log` for the cause. If it says no iPhone on USB, reconnect the phone, unlock it, and tap **Trust This Computer**. |
| Trust prompt never appears / "Don't Trust" was tapped | Unplug. On the iPhone: Settings > General > Transfer or Reset iPhone > Reset > *Reset Location & Privacy*. Plug in again. |
| No Developer Mode setting on the iPhone | Start iDesktop once with the cable; that makes iOS show it. |
| Black screen, "cannot decode the HD video" | Install [HEVC Video Extensions](https://apps.microsoft.com/detail/9NMZLZ57R3T7) and reopen iDesktop. |
| HD stops during a call | iOS blocks screen streaming while the camera or mic is in use. HD comes back by itself after the call; with the WebDriverAgent extra you keep using the phone in [Lite mode](#lite-mode) meanwhile. |
| Won't start without the cable | Start it once with the cable (that sets up Wi-Fi pairing), keep both on the same network, and unlock the phone. Networks that isolate devices from each other (guest or hotel Wi-Fi) won't work. |
| A passcode prompt shows no number pad | iOS hides passcode keypads from mirroring. iDesktop shows its own keypad for "Enable UI Automation", and (with Automation on) when you click the mirror while the phone is locked. You can always type the digits on your PC keyboard and press Enter. |
| Picture frozen, but taps still work | Click **Refresh** in the controls (or press F5 in the iDesktop window). |
| Something else | Logs are in `%APPDATA%\iDesktop\logs`. Please attach `native.log` and `launcher.log` to an [issue](../../issues). |

## How it works

iOS 27 includes CoreDevice's *DisplayService*, the same screen stream Xcode's device mirror uses. iDesktop uses [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) to open a no-admin, in-process tunnel to the phone, over USB or Wi-Fi (RemotePairing), and runs its `serve-web` viewer, which provides HEVC video over RTP, HID touch and keyboard, and AAC-ELD audio. iDesktop adds:

- **The viewer layer** (`idesktop/viewer_layer.py`):
  - The floating phone UI and controls.
  - In-order touch delivery, so drags stay drags.
  - Sharp drawing at window resolution, and a workaround for Edge's HEVC size bug.
  - Gestures, auto-rotate, Big Screen and Desktop Mode.
- **Windows audio** (`idesktop/native.py`): an FFmpeg AAC-ELD decoder (upstream only supports macOS), a stall watchdog that survives calls, a Wi-Fi fallback straight to the phone's IP (no Bonjour needed), and a WebDriverAgent relay through the same tunnel.
- **The floating window** (`idesktop/winshape.py`): Edge runs maximized and is clipped to the phone's shape with a window region. Maximized windows get no shadow or border, and the region makes everything outside the phone click-through.
- **The launcher** (`idesktop/app.py`): first-run setup, picking USB or Wi-Fi, and falling back to the Lite-mode WebDriverAgent viewer (`idesktop/controller.py`).

## Development

```powershell
git clone https://github.com/kevinW0W/iDevice-Modded.git
cd iDevice-Modded\Others
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m idesktop
```

- `python tools/e2e_test.py` tests the classic viewer against a mock WebDriverAgent; no phone needed.
- `python tools/check_viewer_js.py` syntax-checks the injected JavaScript (needs Node.js).
- `viewer_layer.py` is hot-reloaded: save it and the open viewer reloads itself without dropping the stream.
- Set `IDESKTOP_DEVTOOLS=9333` before starting to enable Edge DevTools for `tools/cdp.py`.

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

- This community fork is based on [realxhabib/iDesktop](https://github.com/realxhabib/iDesktop). The upstream project and its contributors retain attribution for their original work; this fork preserves the GPL-3.0-or-later license.
- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) by doronz88 and contributors (GPL-3.0) does all the talking to the phone; iDesktop wouldn't exist without it.
- [Appium WebDriverAgent](https://github.com/appium/WebDriverAgent) (BSD-3-Clause) for the optional extra.
- [PyAV](https://github.com/PyAV-Org/PyAV) / FFmpeg for audio decoding.

## License

iDesktop is free software under the [GNU GPL v3.0 or later](LICENSE).

iDesktop is not affiliated with or endorsed by Apple Inc. iPhone, iOS and Xcode are trademarks of Apple Inc.
