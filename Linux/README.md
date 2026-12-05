# Linux (experimental)

Linux support shares the Python application in `Others/idesktop`; Linux-specific packaging is
kept in this folder so it does not replace or duplicate the Windows installer files. The Windows
code path remains the default on Windows.

## Supported setup

The first package targets Ubuntu 24.04 x86_64 with its system Python 3.12. The `.deb` format is
not universal across Linux distributions, and other distributions have not been tested yet.
The app opens its viewer in the desktop's default browser. Connect the iPhone over USB, unlock it,
and accept the Trust prompt. The system `usbmuxd` service and device permissions must be working.
Use **Controls > Quit** before closing the browser tab so the streaming process can stop cleanly.

HD mirroring requires iOS 27 or newer. iOS 17–26 uses the optional WebDriverAgent/Lite path.
Wi-Fi setup for older iOS releases may require an authorization prompt through `pkexec`.
The floating phone window and native Windows window controls are not supported on Linux.

## Install a Debian package

Download the Ubuntu package from the shared-version [GitHub Release](https://github.com/kevinW0W/iDevice-Modded/releases),
or the `idesktop-ubuntu-24.04-amd64` artifact from a successful Linux CI run, then install it with:

```sh
sudo apt install ./idesktop_<version>_amd64.deb
```

The package installs a Start-menu application entry and bundles Python wheels so runtime
dependency installation does not need network access. The default browser is selected by the
desktop environment; Chrome/Chromium, Firefox, or another browser can be used if configured as
the system default.

## Run from source on another distribution

The Python application is intended to be usable on Linux distributions with Python 3.11–3.14, a
working `usbmuxd` service, `iproute2`, Tk (for dialogs and the optional WebDriverAgent viewer),
and a desktop default browser. Install those system packages using your distribution's package
manager, then from the repository root run:

```sh
python3 -m venv Linux/.venv
Linux/.venv/bin/python -m pip install ./Others
Linux/.venv/bin/idesktop
```

This source path is not a guarantee of support for every distribution. In particular, access to
USB devices, availability of PyAV wheels, and desktop browser launching vary by system.

## Build the package

Run this on Ubuntu 24.04 x86_64 with `pip`, `dpkg-deb`, and network access:

```sh
bash Linux/build-deb.sh
```

The resulting package is written to `Linux/dist/`. The build downloads Python 3.12 platform
wheels; installing the resulting package uses those bundled wheels offline. Linux hardware
behavior still needs validation on real Linux systems and iPhones.

## Current limitations

- Linux is experimental; the `.deb` package targets Ubuntu 24.04 x86_64 only.
- The project is not yet validated across distributions, desktop environments, or Wayland/X11.
- Floating window shaping, pinning, minimize controls, and global Windows-key capture remain
  Windows-only.
- Wi-Fi discovery depends on the system `ip` command; the package installs `iproute2`.
