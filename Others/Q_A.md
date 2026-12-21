# iDesktop Help and Troubleshooting

This guide covers common setup, connection, display, input, audio, and development problems.
Try the steps in order and stop when the problem is fixed. Menu labels may differ slightly
between Windows releases.

> **Privacy:** logs and screenshots can reveal your Windows username, iPhone name, device
> identifiers, IP addresses, notifications, or messages. Review and redact them before sharing.

## Contents

- [Before you start](#before-you-start)
- [Install and update](#install-and-update)
- [Connect the iPhone](#connect-the-iphone)
- [Mirror and display](#mirror-and-display)
- [Controls and sound](#controls-and-sound)
- [Automation and Lite mode](#automation-and-lite-mode)
- [Accounts and app restrictions](#accounts-and-app-restrictions)
- [Logs and reports](#logs-and-reports)
- [Build and development](#build-and-development)
- [Other platforms](#other-platforms)

## Before you start

### 1. What does iDesktop do?

iDesktop mirrors an iPhone on a Windows PC and sends mouse and keyboard input back to the phone.
It can show the phone in a normal viewer window or a movable floating-phone window. Audio and
clipboard features are also available.

### 2. Which iPhone and iOS versions are supported?

The HD stream uses Apple's CoreDevice DisplayService, available to this project on iOS 27 and
newer. Older iOS versions may use the optional WebDriverAgent-based Lite viewer instead. Results
depend on the exact iOS release and setup; report the model and full version when asking for help.

### 3. What does “Lite mode” mean?

Lite mode is the WebDriverAgent screen-view fallback, not a separate paid or reduced edition.
It may be used on older iOS releases or during calls when iOS blocks the HD stream. It has lower
frame rate and resolution. Install and start the optional WebDriverAgent helper to use it.

### 4. What does the startup splash do?

The splash stays visible while iDesktop starts and connects to the phone. Its progress indicator
is animated, not an exact percentage. The log panel shows recent startup messages; if the app
stops, leave the splash open and use those messages when troubleshooting.

### 5. What are the minimum PC requirements?

Use 64-bit Windows 10 version 1809 or newer, or Windows 11, and Microsoft Edge. HD video also
requires a GPU that can decode HEVC; many PCs need Microsoft's HEVC Video Extensions. The Windows
installer includes the app's Python dependencies.

### 6. Do I need Python before installing?

The Windows installer looks for compatible 64-bit Python 3.13 and reuses it when available.
Otherwise it can install its bundled Python privately. The PowerShell development installer has
different runtime handling; follow its own prompts and consult [Install and update](#install-and-update).

### 7. Does iDesktop send my screen or data to a cloud service?

The app's phone connection and viewer run locally between your PC and iPhone. The installer may
use the Microsoft Store for the optional Apple Devices app, and first-run iOS setup can download
Apple developer support files. Do not share logs publicly without checking them for personal data.

### 8. Which cable should I use?

Use a USB cable that supports data, not a charge-only cable. Connect directly to a working PC port
while diagnosing; avoid hubs and docks until a direct connection succeeds.

## Install and update

### 9. Where should I download the installer?

Use the setup executable attached to a release of the repository you trust. Check that the release
belongs to the intended project and avoid installers from file-sharing mirrors or unsolicited links.

### 10. Windows says the installer is from an unknown publisher. Is that a failure?

This project may distribute unsigned setup builds, so Windows can show a reputation warning.
Before proceeding, verify the download came from the expected GitHub release and that the file name
matches the release. Cancel if the source is uncertain.

### 11. Setup asks for administrator permission. Why?

The Windows installer targets Program Files and registers an uninstall entry, which require
administrator permission. If you do not want an elevated install, use the project's PowerShell
installer instead and follow its per-user setup instructions.

### 12. The installer says Python 3.13 is already installed. What does that mean?

The bundled wheelhouse is built for 64-bit Python 3.13, so the installer only reuses a compatible
runtime. If the checkbox is unchecked, setup creates a private iDesktop virtual environment using
that detected interpreter; your system interpreter is not used to install the app's packages.

### 13. Python detection looks wrong or the checkbox is disabled. What can I do?

1. Open PowerShell and run `py -0p` to list registered Python runtimes.
2. Check that a 64-bit Python 3.13 interpreter runs with `py -3.13-64 -c "import struct,sys; print(sys.version); print(struct.calcsize('P')*8)"`.
3. If the command reports another version or 32 bits, leave the bundled-Python option enabled.
4. Do not remove another Python installation just to satisfy iDesktop.

### 14. Dependency installation failed during setup. What should I collect?

1. Open `%APPDATA%\iDesktop\logs`.
2. Read `installer-dependencies.log` and, if Python setup ran, `python-install.log`.
3. Note the displayed exit code and the first pip error above the final failure line.
4. Retry the installer once; if the same error returns, attach the relevant redacted logs to a bug report.

### 15. Setup cannot write to Program Files.

Close other setup windows and run the installer using an account allowed to install applications.
Check that security software has not blocked the setup process. Do not work around Windows access
controls by changing permissions on the whole Program Files directory.

### 16. How do I update iDesktop?

Download and run the newer official setup. The installer updates the app in its install location.
Keep `%APPDATA%\iDesktop` intact if you want to preserve pairing/configuration and logs.

### 17. How do I uninstall iDesktop?

Use **Settings > Apps > Installed apps > iDesktop > Uninstall**, or the Start Menu uninstall
shortcut if it was created. The installer may leave user settings and logs in `%APPDATA%\iDesktop`;
remove those separately only if you intentionally want to erase them.

### 18. The Start Menu shortcut is missing.

The installer offers an **Add iDesktop to the Start Menu** option. If it was unchecked, rerun setup
and enable it. You can also launch from the installation directory or create a shortcut to the
installed launcher without moving the app files.

### 19. The desktop shortcut is missing.

The desktop shortcut is optional. Rerun setup and enable the desktop shortcut option, or open
Start and search for iDesktop if its Start Menu shortcut was installed.

### 20. Apple Devices did not install automatically.

1. Install **Apple Devices** from the Microsoft Store.
2. Open it once and allow it to finish setup.
3. Reconnect and unlock the iPhone.
4. If the app is unavailable in your region or Store, consult Apple's supported Windows device
   software options; do not download driver packages from untrusted sites.

## Connect the iPhone

### 21. iDesktop says no iPhone was found.

1. Unlock the iPhone and keep it awake.
2. Connect a known data cable directly to the PC.
3. Accept **Trust This Computer?** on the phone and enter its passcode.
4. Confirm Apple Devices or iTunes is installed.
5. Try another cable and USB port, then restart iDesktop.
6. If it still fails, inspect `launcher.log` in `%APPDATA%\iDesktop\logs`.

### 22. The Trust prompt never appears.

Unlock the iPhone, unplug it, and reconnect it. If **Don't Trust** was selected previously, reset
**Settings > General > Transfer or Reset iPhone > Reset > Reset Location & Privacy**, then reconnect
and choose **Trust**. This resets the phone's privacy trust decisions.

### 23. Windows makes a connection sound, but iDesktop cannot find the phone.

The Windows sound only confirms that something connected over USB; it does not prove that the
cable carries data or that Apple device services are working. Try a data cable, open Apple Devices
to see if it recognizes the phone, then check `launcher.log`.

### 24. USB works in Apple Devices but iDesktop does not connect.

1. Unlock the phone and close other tools that may be controlling it.
2. Reconnect the cable and restart iDesktop.
3. Check `launcher.log` for tunnel, pairing, or service errors.
4. Try Wi-Fi only after a successful wired pairing.
5. Include the exact log error in a bug report after redacting device identifiers.

### 25. How do I set up Wi-Fi?

First connect the iPhone over USB and complete the trust/pairing prompts. Then put the PC and phone
on the same local network and start iDesktop without the cable. Wi-Fi can fail on guest, hotel, or
corporate networks that isolate devices from one another.

### 26. Wi-Fi worked before but stopped after changing networks.

1. Confirm the PC and phone are on the same network or reachable subnet.
2. Turn off guest-network/client isolation if you control the access point.
3. Start iDesktop once over USB if pairing needs to be refreshed.
4. Unlock the phone and allow local-network access if iOS asks.
5. Try again on a trusted private network.

### 27. I changed my iPhone passcode. Does that affect connection?

Unlock the phone with the new passcode and reconnect. If pairing remains unavailable, remove and
re-establish the phone trust relationship by resetting **Location & Privacy** and accepting the
trust prompt again. Be aware this resets other privacy permissions too.

### 28. Is a personal hotspot supported?

The PC and iPhone need local IP connectivity to each other. A personal hotspot can work in some
setups, but carrier, Windows, and hotspot isolation behavior varies. Test with both devices on the
same ordinary private Wi-Fi network first.

### 29. The phone disconnects when the cable is removed.

Wireless use requires successful initial pairing and a reachable network. Verify the phone and PC
remain on the same network, then wait for the launcher to retry. Check `launcher.log` for the
selected transport and any network or tunnel errors.

### 30. A firewall prompt appeared. What should I choose?

Allow iDesktop on a trusted **Private** network if Windows asks and you want Wi-Fi connectivity.
Do not enable broad public-network access unless you understand and need it. Never disable the
firewall entirely as a first troubleshooting step.

## Mirror and display

### 31. The iDesktop window is black.

1. Unlock the phone and wait several seconds.
2. Check whether a phone call, FaceTime call, camera, or microphone session is active.
3. Install Microsoft's HEVC Video Extensions if the log mentions HEVC or decoding.
4. Update Windows and your GPU driver from the PC or GPU manufacturer's official source.
5. Click **Refresh** or press F5.
6. Inspect `native.log` and `launcher.log` for decoder or stream errors.

### 32. The picture is frozen, but taps still work.

The WDA MJPEG fallback now closes and reconnects after its feed stops sending data. In Share IP,
enable **WDA Video support** to allow that lower-rate fallback for shared viewers; Automation must
already be running on the phone. For a native HD freeze, click **Refresh** or press F5. A still phone
screen may produce few video frames; test by changing the screen on the phone. If it remains frozen,
collect `native.log`.

### 33. Video does not decode or says HEVC is unsupported.

The warning checks the browser/device receiving the viewer. On Windows, install
[HEVC Video Extensions](https://apps.microsoft.com/detail/9NMZLZ57R3T7), then reload the viewer and
confirm the GPU and graphics driver support HEVC. On other devices, try an up-to-date browser with
HEVC WebCodecs support. Alternatively, enable **Allow H.264 (Airplay)** in the Share IP popup, then
select the advertised `iDevice <Device name>` receiver from the iPhone's **Screen Mirroring** menu.
The advertised name is normalized to ASCII for Windows UxPlay compatibility; if the device name has
no ASCII characters, it falls back to `iDevice iPhone`.
The Windows installer bundles UxPlay and its GStreamer runtime; no separate install is needed.
Browsers that cannot decode HEVC switch to the AirPlay video feed after the iPhone connects, while
HEVC-capable browsers keep using the normal video stream. If AirPlay has no picture, an already
running Automation session supplies the lower-rate MJPEG fallback in the local viewer. For shared
viewers, enable **WDA Video support** in the host's Share IP popup; it is off by default and does not
start Automation. Floating Phone carries the waiting status and fallback image with it. With
**Sound** enabled, browser audio switches to AirPlay audio while connected, then returns to native
stream audio on disconnect.
`IDESKTOP_UXPLAY` can override the bundled
receiver for development; restart iDesktop after changing it. The installer adds a UxPlay-specific
inbound firewall rule for Private and Public profiles, restricted to the local subnet, and removes
it on uninstall. Other devices on that subnet can reach the receiver, so use AirPlay only on networks
you trust. A source-checkout launch needs the same firewall rule for
`Others\uxplay\bin\uxplay.exe`.

iDesktop cannot install a decoder for every device.

### 34. Mirroring pauses during a phone or FaceTime call.

iOS can stop the HD stream while the camera or microphone is in use. With WebDriverAgent installed
and Automation running, iDesktop can use Lite mode during the pause. Otherwise wait for the call to
end; HD should recover when iOS allows the stream again.

### 35. The mirror looks too small or too large.

Use **Bigger / Smaller** or Ctrl+Up / Ctrl+Down. In the normal window, adjust the browser zoom if
needed. Use **Big Screen** for a monitor-filling view; press Esc to leave it. The viewer requests
browser fullscreen where supported; if the browser blocks it, Big Screen still fills the page and
you can use F11 for browser chrome. In touch browsers, tap near the bottom edge to reveal the
controls.

### 36. The frame notch does not match my iPhone.

The Pro Notch control is a simple **on/off** toggle. When on, the Dynamic Island overlay appears
over the live mirror; when off, it is hidden. The selection is saved, follows screen rotation, and
works in normal, floating, and browser PiP views. It does not change the actual iPhone display.

### 37. The frame looks misaligned or the phone is clipped.

1. Press F5 to reload the viewer layer.
2. Resize the window once, then use **Refresh** if necessary.
3. Exit Big Screen and re-enter it.
4. In floating mode, move the phone away from the screen edge and restore its size with Bigger /
   Smaller.
5. If the issue repeats, include a screenshot and display scaling information in a bug report.

### 38. Floating mode shows a border or captures clicks outside the phone.

Try **Refresh**, then click **Floating Phone** again to leave and re-enter compact mode. Restore the
window if it was maximized or moved between monitors. Include the monitor arrangement and Windows
display scale if the shape remains wrong.

### 39. The phone frame changes but the live picture does not.

The Pro Notch is an overlay drawn above the live mirror; it does not change the phone or the video
stream, and saved screenshots remain unaltered.
If the picture itself is frozen, use the steps for a [black or frozen mirror](#31-the-idesktop-window-is-black).

### 40. Landscape apps appear rotated incorrectly.

Confirm Automation/WebDriverAgent is installed and running. Reconnect the phone and reopen the
landscape app. If it still fails, turn Automation off and on once, then capture `helper.log` and
`native.log`.

## Controls and sound

### 41. Mouse clicks do not reach the iPhone.

Click inside the live screen, not the metal frame or floating controls. Make sure the window is not
showing a disconnected overlay. If only drags fail, update iDesktop and retry with a short drag;
include your mouse type and display scaling if touch mapping remains offset.

### 42. A swipe turns into a tap.

Drag while keeping the pointer held down until the intended endpoint. Avoid releasing immediately
after the first movement. If it happens consistently, reload the page with F5 and describe the
gesture, app, and approximate drag distance in a bug report.

### 43. Right-click does something unexpected.

Right-click on the phone screen performs a long press; holding and dragging can move icons.
Right-click on the floating rim opens the controls. Use the on-screen controls if the target app
uses a context menu in a conflicting way.

### 44. Keyboard shortcuts do not work.

Focus the iDesktop window and try typing in a normal text field. Some shortcuts are intercepted by
Windows or the active app. The Windows key is mapped to Command for iPhone shortcuts while
iDesktop is focused. Toggle Windows-key Command capture with Ctrl+Alt+Shift+Win; outside iDesktop,
the Windows key works normally. Win+L is blocked while iDesktop is focused to prevent locking
Windows.

### 45. The iPhone's on-screen keyboard is hidden.

iOS hides its built-in on-screen keyboard while a hardware keyboard is connected. In the Classic
window, click **On screen Keyboard** in the **Device** panel, directly below **Screenshot**. In
Floating Phone, choose **⋯ > On screen Keyboard**. The blue highlight reflects the last toggle sent
by iDesktop; iOS does not report the actual keyboard state, so toggling it directly on the phone can
desynchronize the indicator. For a separate desktop keyboard that sends typing to the focused iPhone
field, choose **Passkeys** in either menu.
The custom keyboard supports letters, numbers, symbols, Shift, Backspace, Space, and Return. It only
sends key presses and does not access saved Apple Passkeys.

### 46. Audio is missing on the PC.

1. Check that PC audio is enabled in the viewer and Windows output is not muted.
2. Try a different iPhone app; Apple Music may protect audio from screen capture.
3. Check whether the phone is in a call, where iOS may change capture behavior.
4. Inspect `native.log` for AAC decoder or audio-session errors.
5. Confirm the correct Windows playback device is selected.

### 47. “Sound on PC only” makes the phone volume change unexpectedly.

The action sends repeated volume-down presses to reach zero and intentionally does not send a
volume-up press afterward. iOS may also mute audio mirrored to the PC at zero. Use the physical
phone buttons to restore its volume if desired.

### 48. Clipboard synchronization does not work.

Check that clipboard sync is enabled in the full viewer panels. Try plain text first, then a small
image. Some apps block copying or image paste. Do not paste passwords or sensitive data while
testing, and do not attach private clipboard contents to an issue.

### 49. Screenshots are missing.

Use **Screenshot** or Ctrl+P, then check the Windows Downloads folder. If Windows redirects
Downloads to OneDrive, check that location too. Try again after a live frame appears.

### 50. Is there a key mapper like Android uses?

Yes. Use **Key Mapping** in the Classic viewer toolbar, or **Controls > Game Key Mapping** in
Floating mode; the Floating editor opens separately. You can bind keys to tap, hold, long-press,
double-tap, or swipe targets, and place a WASD stick. Mappings are shared across HD, Lite, and
Floating views on this PC. Unlike some Android emulators, iDesktop supports only one active touch
at a time and does not have per-game profiles.

### 51. Is iDesktop compatible with gaming?

Yes, for games that run on the connected iPhone and use touch controls. Use Game Key Mapping to
bind keyboard keys to tap or swipe targets and a WASD stick. It is not an Android emulator or a
full multi-touch controller: only one touch can be active at a time, so games that require
simultaneous multi-touch may not work well. Compatibility also depends on each game's controls and
rules.

## Automation and Lite mode

### 52. What is Automation?

Automation is the optional WebDriverAgent helper running on the iPhone. iDesktop uses it for
features such as auto-rotation, pinch, and the fallback viewer during some calls. It is not required
for basic HD mirroring and touch.

### 53. The Automation button is missing.

The button appears only when iDesktop knows about a WebDriverAgent installation. Follow the
optional WebDriverAgent setup in the README. If it is already installed, restart iDesktop and
check `helper.log` for runner startup errors.

### 54. iOS displays “Automation Running.”

This is iOS's notice while the WebDriverAgent test runner is active. Turn Automation off in
iDesktop or stop/quit the helper. Holding both iPhone volume buttons may also stop the test session.

### 55. Where can I find or download the WebDriverAgent IPA?

Download the [unsigned WebDriverAgent 16.12.8 IPA](https://github.com/kevinW0W/iDevice-Modded/releases/download/v0.1.0/WebDriverAgent-16.12.8-unsigned.ipa) from the release, then install it on your iPhone with [Sideloadly](https://sideloadly.io) and your own Apple ID. It is intentionally unsigned: a generic signed IPA could be signed for someone else's Apple account or devices. The IPA is built from Appium's [official v16.12.8 runner package](https://github.com/appium/WebDriverAgent/releases/download/v16.12.8/WebDriverAgentRunner-Runner.zip). To generate it yourself instead, run `powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\iDesktop\app\extras\install-wda.ps1"`; the resulting file is `%APPDATA%\iDesktop\WebDriverAgent.ipa`, and the script opens its folder.

### 56. How do I install WebDriverAgent?

Follow the [optional WebDriverAgent instructions](README.md#optional-extra-webdriveragent).
Building and signing require Apple's developer tools and a valid provisioning setup; iDesktop does
not bypass Apple's signing requirements. A free Apple ID may require more frequent re-signing.

### 57. WebDriverAgent stopped working after several days.

A free provisioning profile commonly expires after a short period. Rebuild and sideload using the
instructions and signing tool you trust. Check the exact runner error in `helper.log`; do not share
certificates, passwords, or provisioning-profile secrets in an issue.

### 58. Lite mode works but is blurry or slow.

Lite mode is a lower-resolution fallback by design. Confirm Automation is running and close other
apps using the phone camera or microphone. When the call ends, the HD stream should return
automatically. Lite mode is not a setting to increase HD quality.

### 59. Why does iDesktop use Lite mode even though I have iOS 26?

That is expected: iDesktop's HD mirror requires iOS 27 or newer. iOS 17–26 use the optional
WebDriverAgent-based Lite mode, which has lower frame rate and resolution. See
[What does “Lite mode” mean?](#3-what-does-lite-mode-mean) and the
[WebDriverAgent setup](README.md#optional-extra-webdriveragent).

### 60. The passcode keypad is missing during Automation setup.

iOS hides some system keypads from screen mirroring. Choose **Passcode** in the toolbar (or
**⋯ > Passcode** in Floating Phone) to open iDesktop's custom keypad; it does not wake the phone.
If the passcode-entry screen is not up yet, choose **Show it** on the keypad. You can also type the
passcode from the PC keyboard and press Enter. Do not post a screenshot that reveals your passcode
or notifications.

### 61. A password field or its keyboard is hidden while mirroring.

iOS may conceal secure password-entry UI in the mirrored picture for privacy. iDesktop's custom
passcode keypad is only for the iPhone passcode. First tap the password field to focus it, then type
with the PC keyboard or choose **Passkeys** in the toolbar (or **⋯ > Passkeys** in Floating Phone)
to use the custom keyboard. To show or hide the iPhone's own software keyboard, choose **On screen
Keyboard**; iOS can hide that keyboard while a hardware keyboard is connected. The custom keyboard
sends keys to the phone and does not retrieve saved Apple Passkeys. If you cannot tell whether the
field has focus or the input was accepted, use the iPhone itself to enter the password rather than
guessing. Password characters may remain masked by design. Do not include passwords in logs,
screenshots, or bug reports.

## Accounts and app restrictions

### 62. Why did my account get banned when I opened an app?

Some apps may warn, restrict, or ban accounts if they consider mirroring, remote control,
automated input, unusual sign-in activity, or other behavior a violation of their rules. A ban
that appears after opening an app does not by itself prove iDesktop caused it. iDesktop cannot see
an app's enforcement signals or guarantee that an account will not be restricted. Check the app's
rules and notice, stop using mirroring or Automation with it if prohibited, and contact its official
support or appeal channel.

### 63. My Instagram account was banned. Does the same apply?

Yes. The same caveat applies to Instagram and other third-party apps. iDesktop is independent and
cannot determine why Instagram restricted an account; it could relate to the service's rules or
account activity, or be unrelated to iDesktop. Use Instagram's official account-status and appeal
tools. Do not give your password or security codes to anyone offering account recovery.

### 64. Why does Snapchat think iDesktop was recording?

iDesktop mirrors the iPhone's live screen to the PC, and Snapchat may treat iOS screen
mirroring or capture as a recording state. iDesktop does not have a continuous video-recording
feature; its **Screenshot** control or Ctrl+P saves a still PNG only when you use it. We cannot
tell exactly what Snapchat detected or guarantee how it will handle mirroring. Stop mirroring if
Snapchat's notice or rules prohibit it, and contact Snapchat through its official support channels.
Do not try to bypass its recording detection.

### 65. Why doesn't Snapchat detect Apple's iPhone Mirroring on macOS?

Different mirroring tools and operating-system versions can expose different screen-capture
signals to apps. Apple's iPhone Mirroring and iDesktop use separate mirroring paths, so Snapchat
may react differently; we cannot verify what Snapchat detected in a particular setup or guarantee
that Apple's feature will never trigger a notice. A missing warning does not mean recording is
permitted. Follow Snapchat's rules, respect other people's privacy, and ask Snapchat through its
official support channels if you believe a notice or restriction was mistaken.

### 66. I was banned for no reason. What should I do?

Only the app or service can confirm why it took action. Review its notice and account activity
through official channels, then submit an appeal through its official support process. Avoid
third-party "unban" services and never share your password or verification codes. If the app
prohibits mirroring or automation, do not use those features with it while the issue is unresolved.

### 67. Is there a way to bypass an app ban?

No. iDesktop cannot remove an app's account restriction, and this guide does not provide ways to
evade a ban or its enforcement. Use the app's official appeal or support process and follow its
decision. Avoid alternate-account or third-party "unban" schemes, and never share your password or
verification codes.

## Logs and reports

### 68. Where are the logs?

Open `%APPDATA%\iDesktop\logs`. Common files include `launcher.log`, `native.log`, and
`helper.log`; installer setup may also create Python or dependency logs. Logs may be overwritten
when a new run starts, so copy the relevant file soon after reproducing the issue.

### 69. Which log should I attach?

For no-device and startup failures, attach `launcher.log`. For video, audio, or stream failures,
attach `native.log`. For WebDriverAgent, window shape, or control-server issues, attach `helper.log`.
For install failures, include the installer dependency/Python log and the setup's own log if present.

### 70. How do I redact a log?

Open it in a text editor and replace your Windows username, iPhone name, device identifiers, local
IP addresses, and private paths with placeholders such as `[REDACTED]`. Keep timestamps, error
messages, and surrounding context. Review screenshots for notifications and account details too.

### 71. What makes a useful bug report?

Use the [Report a problem form](../.github/ISSUE_TEMPLATE/bug_report.yml). Include exact versions,
connection type, ordered reproduction steps, expected behavior, actual behavior, and relevant
redacted logs. Search existing issues first and mention any troubleshooting steps already tried.

### 72. How can I report that iDesktop works?

Use the **It works on my setup** issue form. Include your iPhone/iOS, Windows/GPU, app version,
connection type, and only the features you tested. These reports help build a compatibility record.

## Build and development

### 73. How do I run iDesktop from source?

1. Clone the repository and enter `Others`.
2. Create a 64-bit Python 3.13 environment: `py -3.13 -m venv .venv`.
3. Install dependencies with `.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt`.
4. Run `.venv\Scripts\python -m idesktop`.
5. Connect an unlocked, trusted iPhone for device-dependent testing.

### 74. How do I run the tests?

From `Others`, run:

```powershell
python -m compileall -q idesktop installer tools
python -m pyflakes idesktop installer tools
python tools\smoke_test.py
python tools\check_viewer_js.py
python tools\e2e_test.py
```

The smoke and end-to-end tests do not require a physical phone. The JavaScript check needs Node.js.
These checks passed on this checkout: compilation, lint, smoke tests, viewer JavaScript syntax, and
the end-to-end tests. They do not verify behavior with every iPhone, Windows build, GPU, or network.

### 75. How do I build the Windows installer?

On 64-bit Windows, install Python 3.13, Pillow, and Inno Setup 6. From `Others`, run
`python tools\build_installer.py`. The script downloads the official Python installer, validates
its SHA-256 checksum, builds an offline wheelhouse, and creates the setup executable in `dist`.

### 76. Why is the build downloading files?

The installer build needs the official Python runtime installer and dependency wheels. It verifies
the Python installer checksum and packages the wheels for offline installation by end users. A
successful build should leave the final setup executable in `Others\dist`.

### 77. How do I debug the viewer layer?

`idesktop/viewer_layer.py` is injected into the viewer and can be hot-reloaded by refreshing the
page with F5. Run `python tools\check_viewer_js.py` after editing it. Browser-side errors are sent
to the helper log; include the relevant redacted lines when reporting a regression.

### 78. How do I enable Edge DevTools?

Set `IDESKTOP_DEVTOOLS=9333` before starting iDesktop, then use
`python tools\cdp.py "<JavaScript expression>"`. Keep the debugging port private and disable it
when finished; do not expose it on an untrusted network.

### 79. Where should I report an issue with this modded fork?

Open an issue in the repository where you downloaded the build. Include the fork name and version,
and state whether the issue also happens on upstream iDesktop. This helps maintainers distinguish
fork-specific changes from upstream behavior.

### 80. Where can I suggest a feature?

Search existing issues first, then open a feature request with the problem you are trying to solve,
your proposed behavior, and any constraints. Explain whether it should apply to the normal viewer,
floating view, or both.

### 81. What should I do if these steps do not fix the problem?

Stop before deleting pairing records, changing broad Windows permissions, or disabling security
software. Gather the exact versions, reproduction steps, and redacted relevant logs, then submit a
bug report. If possible, mention whether the same iPhone works with Apple's device software.

## Other platforms

### 82. Does iDesktop support Linux? How can Linux users install it?

There is an **experimental native Linux path** using the same Python app source and your desktop's
default browser. The Debian package targets Ubuntu 24.04 on x86_64; it is not a universal Linux
installer. Other distributions can try the documented source install, but have not been tested.
Linux needs a working `usbmuxd` service and device permissions; Windows-only floating-window
controls are not available.

See the [Linux installation and limitations guide](../Linux/README.md). For a stable supported
setup, use the Windows installer from the
[GitHub Releases page](https://github.com/kevinW0W/iDevice-Modded/releases).

### 83. I still want iDesktop to work on Linux. What can I do?

Try the [experimental Linux guide](../Linux/README.md), and report your distribution, desktop
environment, iOS version, and whether you connected by USB or Wi-Fi if it does not work. The
current Debian package targets Ubuntu 24.04 x86_64; support for other Linux setups is not
guaranteed. For a known supported setup, use Windows 10/11 or a Windows VM with iPhone USB
pass-through.

### 84. Can I view the iPhone from another device?

With the mirror open, select **Share IP** in the classic HD toolbar, or **More > Share IP** in
Floating Phone mode. iDesktop starts an HTTPS listener and copies a temporary token-protected link
that grants interactive viewing and control. Windows uses TCP port **67** (also written **0067**); Linux keeps
TCP port **6700**. A popup shows the IP:port and the full link; the
classic window also shows the active IP:port in its top bar. Open the full link on a trusted local
network; the browser's self-signed-certificate warning is expected. Accept it only when you trust
the host PC and network. Stop sharing in the host viewer to revoke the link and stop the listener.
The **Allow Public (unsafe)** checkbox is off by default. If enabled before sharing starts, it
removes the token requirement, allowing anyone who can reach the PC's IP address and port—including
through a router port-forward—to view and control the phone. Only use it on a trusted network;
the sharing popup also lets you change this mode while sharing. Choose **Apply** to
issue a fresh link; current viewers are disconnected when the mode changes.
The **WDA Video support** checkbox allows shared viewers to use a lower-rate MJPEG fallback when
AirPlay has no picture or iOS pauses HD. It is off by default and only works while Automation is
already running on the phone; enabling it does not start Automation.
In Floating Phone mode this appears in a separate popup window; in Classic mode it remains a dialog
inside the viewer.
If Windows asks, allow access on a trusted **Private** network only. The selected port must be available;
iDesktop reports an error instead of switching ports if Windows reserves it.
The shared page keeps the Classic HD layout. Select **Floating Phone** to open the mirror and its
phone tools in Document PiP, or in a separate floating window if Document PiP is unavailable.
iDesktop lets you resize the floating window; the phone and tools adapt to its new size. If the
browser blocks popups, it may fall back to video-only PiP;
use the browser tab for phone tools in that mode.
On mobile browsers, Floating Phone prefers video-only PiP when supported. It displays the screen,
but touch controls remain in the browser tab. Safari/WebKit can use a separate-window fallback on
desktop browsers without Document PiP. iOS 12/iPadOS 12 cannot decode the current HEVC WebCodecs
stream. Shared links use a lower-frame-rate MJPEG compatibility view instead, with basic tap/drag
control; it requires WebDriverAgent and the host's **WDA Video support** option, and does not include
audio or the full viewer tools.
Video support is checked on the receiving device/browser; see
[Video does not decode or says HEVC is unsupported](#33-video-does-not-decode-or-says-hevc-is-unsupported).
