<p align="center">
  <img src="Others/assets/release-banner.png" alt="iDevice Modded — your iPhone on your Windows desktop">
</p>

<p align="center">
  <a href="https://github.com/kevinW0W/iDevice-Modded/releases/latest">Download for Windows</a>
  ·
  <a href="Linux/README.md">Linux (experimental)</a>
  ·
  <a href="Others/README.md">Full guide</a>
  ·
  <a href="Others/Q_A.md">Troubleshooting</a>
</p>

# iDevice Modded

An attributed community fork of [realxhabib/iDesktop](https://github.com/realxhabib/iDesktop).
Mirror and control your iPhone from a Windows or Linux desktop using USB or Wi-Fi.

> **Compatibility:** The Windows installer is **64-bit only**. HD mirroring requires iOS 27 or
> newer and a compatible HEVC decoder. See the [full guide](Others/README.md#requirements) for
> setup details and the [troubleshooting guide](Others/Q_A.md) for common issues.
> Linux support is experimental; see the [Linux guide](Linux/README.md) for supported setup and
> known limitations.

## Download

Get the latest Windows installer or experimental Ubuntu Linux package from
[GitHub Releases](https://github.com/kevinW0W/iDevice-Modded/releases/latest).
Each shared-version release contains the available platform installers and release notes.

The installer offers Start Menu and desktop shortcuts, installs to Program Files, and includes
uninstall support. It detects compatible 64-bit Python 3.13 or can install its bundled runtime;
application dependencies are included for offline installation.

## Features

- Live iPhone screen mirroring and mouse, touch, and keyboard controls.
- USB connection, with Wi-Fi available after pairing.
- Floating phone window, full-screen view, screenshots, audio, and clipboard sync.
- Optional Pro Dynamic Island overlay with an on/off toggle.
- Optional WebDriverAgent support for automation features and Lite-mode fallback where supported.

## What's added and improved

- Branded Windows installer with embedded artwork, purple progress, shortcuts, and uninstall.
- Start Menu and desktop shortcuts launch the app through the windowless Python runtime directly.
- Startup splash with app preview, live startup log, and rounded progress indicator.
- Draggable, minimizable startup splash that remembers its position and recovers when monitors change (no terminal popup).
- Minimized splash can be restored from its taskbar button while startup continues.
- Edge app window remembers its position and recovers when monitors change.
- Floating mirror stays minimized until you restore it.
- Landscape wheel scrolling follows the on-screen direction.
- Clearer issue templates and a detailed troubleshooting guide.
- Improved phone-frame alignment and orientation-aware Pro Notch and power button in floating mode.
- “Sound on PC only” now lowers phone volume without a final volume-up press. iOS may also mute
  mirrored PC audio when the phone volume is zero.

## WebDriverAgent

For optional Automation, download the [unsigned WebDriverAgent 16.12.8 IPA](https://github.com/kevinW0W/iDevice-Modded/releases/download/v0.1.0/WebDriverAgent-16.12.8-unsigned.ipa)
from the release and sideload it with your own Apple ID using [Sideloadly](https://sideloadly.io).
The IPA is unsigned by design; see the attached
[BSD-3-Clause license](https://github.com/kevinW0W/iDevice-Modded/releases/download/v0.1.0/WebDriverAgent-BSD-3-Clause-LICENSE.txt).
The [full guide](Others/README.md#optional-extra-webdriveragent) also explains how to generate it
locally.

## Documentation and support

- [Full guide: installation, setup, and controls](Others/README.md)
- [Troubleshooting FAQ](Others/Q_A.md)
- [Report a bug](https://github.com/kevinW0W/iDevice-Modded/issues/new?template=bug_report.yml)
- [Share a working setup](https://github.com/kevinW0W/iDevice-Modded/issues/new?template=works_on_my_setup.yml)

## Contributors

- [@kevinW0W](https://github.com/kevinW0W) — fork maintainer.
- [@realxhabib](https://github.com/realxhabib) and the original iDesktop contributors — upstream project and ongoing credit for its work.
- [GitHub Copilot](https://github.com/features/copilot) — AI coding assistance, credited in co-authored commits.

## Attribution and license

This is a community fork of [realxhabib/iDesktop](https://github.com/realxhabib/iDesktop).
Original authors and contributors retain credit for their work. The project is distributed under
the [GNU GPL-3.0-or-later](Others/LICENSE).
