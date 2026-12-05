#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
project_root="$repo_root/Others"
output_dir="$repo_root/Linux/dist"
version="$(python3 - "$project_root/pyproject.toml" <<'PY'
import sys
import tomllib

with open(sys.argv[1], "rb") as project_file:
    print(tomllib.load(project_file)["project"]["version"])
PY
)"
work_dir="$(mktemp -d)"
package_root="$work_dir/idesktop"

trap 'rm -rf "$work_dir"' EXIT

command -v dpkg-deb >/dev/null || { echo "dpkg-deb is required to build the package." >&2; exit 1; }
command -v python3 >/dev/null || { echo "Python 3 is required to build the package." >&2; exit 1; }
[ "$(dpkg --print-architecture)" = "amd64" ] || {
    echo "The Debian package currently targets amd64." >&2
    exit 1
}
python3 -c 'import sys; raise SystemExit(sys.version_info[:2] != (3, 12))' || {
    echo "Build this Debian package with CPython 3.12 (Ubuntu 24.04 default)." >&2
    exit 1
}

mkdir -p "$package_root/DEBIAN" \
    "$package_root/opt/idesktop" \
    "$package_root/usr/bin" \
    "$package_root/usr/share/applications" \
    "$package_root/usr/share/icons/hicolor/256x256/apps" \
    "$package_root/usr/share/doc/idesktop"

cp -a "$project_root/idesktop" "$package_root/opt/idesktop/idesktop"
cp "$project_root/requirements.txt" "$package_root/opt/idesktop/requirements.txt"
cp "$project_root/LICENSE" "$package_root/usr/share/doc/idesktop/copyright"
cp "$repo_root/Linux/idesktop.desktop" "$package_root/usr/share/applications/idesktop.desktop"
cp "$project_root/assets/idesktop.png" "$package_root/usr/share/icons/hicolor/256x256/apps/idesktop.png"

python3 -m pip download --only-binary=:all: \
    --dest "$package_root/opt/idesktop/wheelhouse" \
    -r "$project_root/requirements.txt"

cat > "$package_root/usr/bin/idesktop" <<'LAUNCHER'
#!/bin/sh
exec /opt/idesktop/venv/bin/python -m idesktop "$@"
LAUNCHER
chmod 0755 "$package_root/usr/bin/idesktop"

cat > "$package_root/DEBIAN/control" <<CONTROL
Package: idesktop
Version: $version
Section: utils
Priority: optional
Architecture: amd64
Maintainer: iDevice Modded contributors <noreply@github.com>
Depends: python3 (>= 3.12), python3 (<< 3.13), python3-venv, python3-tk, usbmuxd, xdg-utils, iproute2
Description: Mirror and control an iPhone from a Linux desktop
 Experimental Linux build of iDevice Modded. Uses the system default web browser.
CONTROL

cat > "$package_root/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -eu

if [ "$1" = configure ]; then
    python3 -m venv /opt/idesktop/venv
    /opt/idesktop/venv/bin/python -m pip install \
        --no-index --find-links=/opt/idesktop/wheelhouse \
        -r /opt/idesktop/requirements.txt
fi

exit 0
POSTINST
chmod 0755 "$package_root/DEBIAN/postinst"

mkdir -p "$output_dir"
output="$output_dir/idesktop_${version}_amd64.deb"
dpkg-deb --root-owner-group --build "$package_root" "$output"
echo "Built $output"
