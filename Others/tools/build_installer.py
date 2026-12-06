"""Build a self-contained, x64 Windows installer using Inno Setup."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PYTHON_VERSION = "3.13.17"
PYTHON_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/"
    f"python-{PYTHON_VERSION}-amd64.exe"
)
PYTHON_SHA256 = "5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190"
UXPLAY_COMMIT = "dcbeb072d537521037d9a3f99e9ce00cf0a93b71"
UXPLAY_SOURCE_SHA256 = "8558ac2375192320404be56edf2a169eb7a57446c36e59c08f87eec2b2fd311f"
UXPLAY_SOURCE_URL = f"https://github.com/FDH2/UxPlay/archive/{UXPLAY_COMMIT}.zip"
UXPLAY_BUILD_PACKAGES = (
    "mingw-w64-ucrt-x86_64-cmake",
    "mingw-w64-ucrt-x86_64-gcc",
    "mingw-w64-ucrt-x86_64-ninja",
    "mingw-w64-ucrt-x86_64-libplist",
    "mingw-w64-ucrt-x86_64-gstreamer",
    "mingw-w64-ucrt-x86_64-gst-libav",
    "mingw-w64-ucrt-x86_64-gst-plugins-base",
    "mingw-w64-ucrt-x86_64-gst-plugins-bad",
    "mingw-w64-ucrt-x86_64-gst-plugins-good",
)


def _download_uxplay_source(destination: Path) -> None:
    if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest() == UXPLAY_SOURCE_SHA256:
        return
    temporary = destination.with_suffix(".download")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(UXPLAY_SOURCE_URL, timeout=120) as response, temporary.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != UXPLAY_SOURCE_SHA256:
            raise RuntimeError("The downloaded UxPlay source archive failed its SHA-256 check.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def _stage_uxplay_runtime(prefix: Path, destination: Path, build_env: dict[str, str]) -> None:
    source_bin = prefix / "bin"
    source_plugins = prefix / "lib" / "gstreamer-1.0"
    executable = destination / "bin" / "uxplay.exe"
    target_bin = executable.parent
    target_plugins = destination / "lib" / "gstreamer-1.0"
    objdump = source_bin / "objdump.exe"

    if not source_plugins.is_dir():
        raise FileNotFoundError(f"GStreamer plugins are missing: {source_plugins}")
    required_plugins = ("libgstlibav.dll", "libgstvideoparsersbad.dll")
    missing_plugins = [name for name in required_plugins if not (source_plugins / name).is_file()]
    if missing_plugins:
        raise FileNotFoundError(
            "Required UxPlay GStreamer plugins are missing: "
            + ", ".join(missing_plugins)
            + ". Install mingw-w64-ucrt-x86_64-gst-libav and "
            "mingw-w64-ucrt-x86_64-gst-plugins-bad in MSYS2 UCRT64."
        )
    if not objdump.is_file():
        raise FileNotFoundError(f"MSYS2 objdump was not found: {objdump}")

    # This optional plugin requires json-glib, which UxPlay does not use.
    plugins = tuple(
        plugin
        for plugin in source_plugins.glob("*.dll")
        if plugin.name.casefold() != "libgstcodec2json.dll"
    )
    target_bin.mkdir(parents=True, exist_ok=True)
    target_plugins.mkdir(parents=True, exist_ok=True)
    for plugin in plugins:
        shutil.copy2(plugin, target_plugins / plugin.name)

    dependencies: dict[str, Path] = {
        path.name.casefold(): path for path in source_bin.glob("*.dll")
    }
    dependencies.update(
        {path.name.casefold(): path for path in plugins}
    )
    pending = [destination / "bin" / "uxplay.exe"]
    source_executable = destination / "bin" / "uxplay.exe"
    if not source_executable.is_file():
        raise FileNotFoundError(f"The UxPlay build did not produce {source_executable}")

    scanner_candidates = (
        prefix / "libexec" / "gstreamer-1.0" / "gst-plugin-scanner.exe",
        source_bin / "gst-plugin-scanner.exe",
    )
    scanner = next((candidate for candidate in scanner_candidates if candidate.is_file()), None)
    if scanner is None:
        raise FileNotFoundError("MSYS2's GStreamer plugin scanner was not found.")
    scanner_relative = scanner.relative_to(prefix)
    staged_scanner = destination / scanner_relative
    staged_scanner.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(scanner, staged_scanner)
    pending.extend((source_executable, scanner))
    pending.extend(plugins)

    visited: set[Path] = set()
    while pending:
        binary = pending.pop()
        if binary in visited:
            continue
        visited.add(binary)
        result = subprocess.run(
            [str(objdump), "-p", str(binary)],
            capture_output=True,
            text=True,
            check=False,
            env=build_env,
        )
        if result.returncode:
            raise RuntimeError(f"Could not inspect runtime dependencies of {binary}: {result.stderr}")
        for line in result.stdout.splitlines():
            if "DLL Name:" not in line:
                continue
            name = line.split("DLL Name:", 1)[1].strip()
            dependency = dependencies.get(name.casefold())
            if dependency is None:
                windows = Path(os.environ.get("WINDIR", r"C:\Windows"))
                if name.casefold().startswith(("api-ms-win-", "ext-ms-win-")) or (
                    windows / "System32" / name
                ).is_file():
                    continue
                raise RuntimeError(f"Could not bundle {name}, required by {binary}.")
            if dependency.parent == source_plugins:
                pending.append(dependency)
                continue
            staged_dependency = target_bin / dependency.name
            if not staged_dependency.exists():
                shutil.copy2(dependency, staged_dependency)
                pending.append(dependency)

    for relative in (
        Path("share") / "gstreamer-1.0",
        Path("share") / "glib-2.0" / "schemas",
        Path("lib") / "ossl-modules",
        Path("etc") / "ssl",
    ):
        source = prefix / relative
        if source.is_dir():
            shutil.copytree(source, destination / relative, dirs_exist_ok=True)

    licenses = prefix / "share" / "licenses"
    if not licenses.is_dir():
        raise FileNotFoundError(f"MSYS2 runtime license files were not found: {licenses}")
    shutil.copytree(licenses, destination / "licenses" / "MSYS2", dirs_exist_ok=True)


def build_uxplay(build_dir: Path) -> None:
    msys2_root = Path(os.environ.get("MSYS2_ROOT", r"C:\msys64"))
    prefix = msys2_root / "ucrt64"
    bin_dir = prefix / "bin"
    cmake = bin_dir / "cmake.exe"
    ninja = bin_dir / "ninja.exe"
    pkg_config = bin_dir / "pkg-config.exe"
    gcc = bin_dir / "gcc.exe"
    missing = [path for path in (cmake, ninja, pkg_config, gcc) if not path.is_file()]
    if missing:
        package_list = " ".join(UXPLAY_BUILD_PACKAGES)
        raise FileNotFoundError(
            "The MSYS2 UCRT64 UxPlay build tools are missing: "
            + ", ".join(str(path) for path in missing)
            + f". Install the required packages in MSYS2 UCRT64 with: pacman -S {package_list}"
        )
    pacman = msys2_root / "usr" / "bin" / "pacman.exe"
    package_result = subprocess.run(
        [str(pacman), "-Q", *UXPLAY_BUILD_PACKAGES],
        capture_output=True,
        text=True,
        check=False,
    )
    if package_result.returncode:
        raise RuntimeError(
            "The required UxPlay MSYS2 packages are not installed. "
            f"Install them in MSYS2 UCRT64 with: pacman -S {' '.join(UXPLAY_BUILD_PACKAGES)}"
        )

    source_archive = build_dir / "uxplay-source.zip"
    _download_uxplay_source(source_archive)
    stage = ROOT / "uxplay"
    if stage.exists():
        shutil.rmtree(stage)
    licenses_dir = stage / "licenses"
    licenses_dir.mkdir(parents=True)
    shutil.copy2(source_archive, licenses_dir / f"UxPlay-source-{UXPLAY_COMMIT}.zip")

    build_env = os.environ.copy()
    build_env["PATH"] = str(bin_dir) + os.pathsep + build_env.get("PATH", "")
    build_env["CMAKE_PREFIX_PATH"] = str(prefix)
    build_env["OPENSSL_ROOT_DIR"] = str(prefix)
    with tempfile.TemporaryDirectory(prefix="idesktop-uxplay-", dir=build_dir) as temporary:
        work_dir = Path(temporary)
        source_dir = work_dir / "source"
        source_dir.mkdir()
        with zipfile.ZipFile(source_archive) as archive:
            members = archive.infolist()
            roots: set[str] = set()
            for member in members:
                member_path = Path(member.filename.replace("\\", "/"))
                if member_path.is_absolute() or ".." in member_path.parts:
                    raise RuntimeError("The UxPlay source archive contains an unsafe path.")
                if member_path.parts:
                    roots.add(member_path.parts[0])
            if len(roots) != 1:
                raise RuntimeError("The UxPlay source archive has an unexpected directory layout.")
            archive.extractall(source_dir)
        source = source_dir / roots.pop()
        build = work_dir / "build"
        subprocess.run(
            [
                str(cmake),
                "-S",
                str(source),
                "-B",
                str(build),
                "-G",
                "Ninja",
                "-DCMAKE_BUILD_TYPE=Release",
                f"-DCMAKE_MAKE_PROGRAM={ninja}",
            ],
            cwd=source,
            env=build_env,
            check=True,
        )
        subprocess.run(
            [str(cmake), "--build", str(build), "--config", "Release", "--parallel"],
            cwd=source,
            env=build_env,
            check=True,
        )
        built_executable = build / "uxplay.exe"
        if not built_executable.is_file():
            raise FileNotFoundError(f"The UxPlay build did not produce {built_executable}")
        help_result = subprocess.run(
            [str(built_executable), "-h"],
            capture_output=True,
            text=True,
            timeout=10,
            env=build_env,
            check=False,
        )
        if help_result.returncode or "-vrtp" not in (help_result.stdout + help_result.stderr):
            raise RuntimeError("The built UxPlay executable does not advertise the required -vrtp option.")

        executable = stage / "bin" / "uxplay.exe"
        executable.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built_executable, executable)
        _stage_uxplay_runtime(prefix, stage, build_env)

        shutil.copy2(source / "LICENSE", licenses_dir / "UxPlay-LICENSE")
        notice = (
            "UxPlay 1.74 is included with iDevice Modded.\n"
            f"Upstream: https://github.com/FDH2/UxPlay/tree/{UXPLAY_COMMIT}\n"
            f"Corresponding source: licenses/UxPlay-source-{UXPLAY_COMMIT}.zip\n"
            "License: GPL-3.0; the complete upstream source archive and license are included here.\n\n"
            "The GStreamer, GLib, OpenSSL, and libplist runtime files were built and packaged by "
            "MSYS2 UCRT64. Their license texts are included under licenses/MSYS2; package sources "
            "and build recipes are available from https://packages.msys2.org/.\n"
            "Direct MSYS2 build packages and versions:\n"
            + "\n".join(f"  {line}" for line in package_result.stdout.splitlines())
            + "\n"
        )
        (licenses_dir / "THIRD-PARTY-NOTICES.txt").write_text(notice, encoding="utf-8")


def download_python_installer(destination: Path) -> None:
    if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest() == PYTHON_SHA256:
        return
    temporary = destination.with_suffix(".download")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(PYTHON_URL, timeout=60) as response, temporary.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != PYTHON_SHA256:
            raise RuntimeError("The downloaded Python installer failed its SHA-256 check.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def build_wheelhouse(build_dir: Path) -> Path:
    wheel_dir = build_dir / "wheelhouse"
    wheel_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            "--disable-pip-version-check",
            "--wheel-dir",
            str(wheel_dir),
            "-r",
            str(ROOT / "requirements.txt"),
        ],
        cwd=ROOT,
        check=True,
    )
    validation = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--dry-run",
            "--ignore-installed",
            "--no-index",
            "--find-links",
            str(wheel_dir),
            "-r",
            str(ROOT / "requirements.txt"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if validation.returncode:
        sys.stderr.write(validation.stdout)
        sys.stderr.write(validation.stderr)
        raise subprocess.CalledProcessError(validation.returncode, validation.args)
    archive_path = build_dir / "wheelhouse.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for wheel in sorted(wheel_dir.iterdir()):
            if wheel.is_file() and wheel.suffix == ".whl":
                archive.write(wheel, wheel.name)
    shutil.rmtree(wheel_dir)
    return archive_path


def make_wizard_art(build_dir: Path) -> Path:
    build_dir.mkdir(parents=True, exist_ok=True)
    width, height = 164, 314
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        blend = y / max(1, height - 1)
        top = (19, 19, 39)
        bottom = (43, 30, 73)
        color = tuple(round(top[i] * (1 - blend) + bottom[i] * blend) for i in range(3))
        for x in range(width):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image, "RGBA")
    draw.ellipse((91, 12, 208, 128), fill=(89, 84, 199, 34))
    draw.ellipse((-87, 190, 81, 360), fill=(125, 86, 216, 26))
    draw.rounded_rectangle((14, 17, 150, 21), radius=2, fill=(133, 111, 250, 225))

    icon = Image.open(ROOT / "assets" / "idesktop.png").convert("RGBA")
    icon.thumbnail((68, 68), Image.Resampling.LANCZOS)
    image.alpha_composite(icon, ((width - icon.width) // 2, 73)) if image.mode == "RGBA" else image.paste(
        icon, ((width - icon.width) // 2, 73), icon
    )

    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    bold_path = font_dir / "segoeuib.ttf"
    regular_path = font_dir / "segoeui.ttf"
    bold = ImageFont.truetype(str(bold_path), 18) if bold_path.exists() else ImageFont.load_default()
    regular = ImageFont.truetype(str(regular_path), 10) if regular_path.exists() else ImageFont.load_default()
    draw = ImageDraw.Draw(image, "RGBA")
    title = "iDevice Modded"
    box = draw.textbbox((0, 0), title, font=bold)
    draw.text(((width - box[2]) / 2, 158), title, font=bold, fill=(248, 246, 255, 255))
    lines = ("YOUR IPHONE", "ON YOUR DESKTOP", "HD  •  TOUCH  •  SOUND")
    for index, line in enumerate(lines):
        box = draw.textbbox((0, 0), line, font=regular)
        draw.text(((width - box[2]) / 2, 191 + index * 19), line, font=regular,
                  fill=(207, 199, 238, 255))
    draw.rounded_rectangle((19, 267, 145, 298), radius=8, fill=(87, 75, 156, 100),
                           outline=(173, 154, 255, 100), width=1)
    label = "WINDOWS INSTALLER"
    box = draw.textbbox((0, 0), label, font=regular)
    draw.text(((width - box[2]) / 2, 278), label, font=regular, fill=(235, 230, 255, 255))

    destination = build_dir / "wizard.bmp"
    image.save(destination, format="BMP")
    return destination


def make_installing_art(build_dir: Path) -> Path:
    source_path = ROOT / "assets" / "idesktop-install-preview.png"
    source = Image.open(source_path).convert("RGB")
    width, height = 820, 500
    image = Image.new("RGB", (width, height), (19, 19, 39))
    thumbnail = source.copy()
    thumbnail.thumbnail((width - 40, height - 40), Image.Resampling.LANCZOS)
    left = (width - thumbnail.width) // 2
    top = (height - thumbnail.height) // 2
    mask = Image.new("L", thumbnail.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, thumbnail.width - 1, thumbnail.height - 1),
        radius=24,
        fill=255,
    )
    image.paste(thumbnail, (left, top), mask)
    ImageDraw.Draw(image).rounded_rectangle(
        (6, 6, width - 7, height - 7),
        radius=28,
        outline=(153, 123, 245),
        width=4,
    )
    destination = build_dir / "installing-image.png"
    image.save(destination, format="PNG", optimize=True)
    return destination


def find_compiler(explicit: str | None) -> str:
    candidates = [
        explicit,
        os.environ.get("ISCC"),
        shutil.which("ISCC.exe"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate))
    raise FileNotFoundError(
        "Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php "
        "or pass --iscc with the path to ISCC.exe."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iscc", help="path to Inno Setup's ISCC.exe")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="compile a non-elevated wizard preview; it must not be used to install iDevice Modded",
    )
    args = parser.parse_args()
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Build the iDevice Modded installer on 64-bit Windows.")
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("Build dependencies must be downloaded with 64-bit Python 3.13.")

    compiler = find_compiler(args.iscc)
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        version = tomllib.load(project_file)["project"]["version"]
    build_dir = ROOT / "build" / "installer"
    preview_dir = ROOT / "build" / "installer-preview"
    build_dir.mkdir(parents=True, exist_ok=True)

    try:
        build_uxplay(build_dir)
        download_python_installer(build_dir / "python-installer.exe")
        build_wheelhouse(build_dir)
        make_wizard_art(build_dir)
        make_installing_art(build_dir)
        command = [
            compiler,
            f"/DAppVersion={version}",
            f"/DBuildDir={build_dir}",
        ]
        if args.preview:
            preview_dir.mkdir(parents=True, exist_ok=True)
            command.extend(
                [
                    "/DInstallPrivileges=lowest",
                    f"/DSetupOutputDir={preview_dir}",
                    "/DSetupOutputName=iDevice-Modded-Installer-Preview",
                ]
            )
        command.append(str(ROOT / "installer" / "idesktop.iss"))
        subprocess.run(
            command,
            cwd=ROOT,
            check=True,
        )
    except subprocess.CalledProcessError:
        raise
    else:
        shutil.rmtree(build_dir)
        if args.preview:
            output_path = preview_dir / "iDevice-Modded-Installer-Preview.exe"
        else:
            for name in (
                "iDesktop-finished-preview.png",
                "iDesktop-installer-preview.png",
                "iDesktop-installing-preview.png",
                "iDevice-Modded-Installer-Preview.exe",
            ):
                (ROOT / "dist" / name).unlink(missing_ok=True)
            if preview_dir.exists():
                shutil.rmtree(preview_dir)
            output_path = ROOT / "dist" / f"iDevice-Modded-Setup-{version}-x64.exe"
        print(f"Installer created: {output_path}")


if __name__ == "__main__":
    main()
