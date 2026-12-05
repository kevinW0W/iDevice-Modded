"""Syntax-check the JavaScript that viewer_layer.py injects into the viewer page (needs Node.js).
Usage: python tools/check_viewer_js.py"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from idesktop import viewer_layer  # noqa: E402


def extract_js_function(name: str) -> str | None:
    match = re.search(rf"\bfunction {re.escape(name)}\([^)]*\) \{{", viewer_layer.BODY_INJECT)
    if not match:
        return None
    depth = 0
    for index in range(match.end() - 1, len(viewer_layer.BODY_INJECT)):
        if viewer_layer.BODY_INJECT[index] == "{":
            depth += 1
        elif viewer_layer.BODY_INJECT[index] == "}":
            depth -= 1
            if depth == 0:
                return viewer_layer.BODY_INJECT[match.start() : index + 1]
    return None


cutout_checks = {
    "binary Pro Notch label": "'Pro Notch: ' + (proNotch ? 'on' : 'off')" in viewer_layer.BODY_INJECT,
    "no three-state cutout cycle": "cycleNotchMode" not in viewer_layer.BODY_INJECT,
    "cutout shown over normal mirror": "body.ext-notch-visible #device-frame #ext-notch" in viewer_layer.HEAD_INJECT,
    "cutout follows floating canvas": (
        "moveInto(canvas, extBezel); moveInto(frameNotch, extBezel);" in viewer_layer.BODY_INJECT
    ),
    "floating cutout toggle": (
        "['notch', () => notchLabel(), toggleProNotch]" in viewer_layer.BODY_INJECT
        and "notchButton.addEventListener('click', toggleProNotch)" in viewer_layer.BODY_INJECT
    ),
    "rotated cutout placement": "const rotation = ((visualRotation % 360) + 360) % 360" in viewer_layer.BODY_INJECT,
    "rotated side buttons": "if (visualRotation === 90)" in viewer_layer.BODY_INJECT,
    "power button remains visible in landscape": "if (sideways || !(pos >= 0))" not in viewer_layer.BODY_INJECT,
}
missing = [name for name, present in cutout_checks.items() if not present]
floating_control_checks = {
    "floating controls are vertically stacked": (
        "const FAB_GAP = 6, FAB_STACK = FAB * 3 + FAB_GAP * 2;"
        in viewer_layer.BODY_INJECT
        and "const fabOffsets = floatingButtonOffsets(FAB, FAB_GAP);" in viewer_layer.BODY_INJECT
    ),
    "expanded controls start below the stacked buttons": (
        "Y0 = FAB_STACK + 14" in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in floating_control_checks.items() if not present)
centering_checks = {
    "stage shifted to center between unequal panels": (
        "function stageCenterOffset(leftWidth, rightWidth)" in viewer_layer.BODY_INJECT
        and "stageWrap.style.setProperty('--ext-center-shift', stageCenterOffset(...trayWidths) + 'px')" in viewer_layer.BODY_INJECT
    ),
    "canvas sizing leaves equal clearance around the centered stage": (
        "function centeredStageAvailableWidth(viewportWidth, leftWidth, rightWidth, padding)" in viewer_layer.BODY_INJECT
        and "centeredStageAvailableWidth(vw, ...trayWidths, fitPadding)" in viewer_layer.BODY_INJECT
    ),
    "desktop mirror and toolbar are vertically centered": (
        "#workspace { align-items:stretch }" in viewer_layer.HEAD_INJECT
        and "#stage-wrap { justify-content:safe center }" in viewer_layer.HEAD_INJECT
    ),
    "desktop auto-fit uses the stage's actual available height": (
        "stageCanvasAvailableHeight(stageWrap.clientHeight, bottom, stagePaddingTop, stagePaddingBottom, stageGap)"
        in viewer_layer.BODY_INJECT
    ),
    "panel resizing recalculates stage centering": (
        "new ResizeObserver(() => window.fitCanvasToViewport())" in viewer_layer.BODY_INJECT
        and "trayObserver.observe(tray)" in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in centering_checks.items() if not present)
toolbar_layout_checks = {
    "bottom dock follows the live screen center": (
        "#bottom-row { position:relative; left:var(--ext-dock-shift, 0px)" in viewer_layer.HEAD_INJECT
        and "max-width:min(100%, var(--ext-dock-max-width, 100%))" in viewer_layer.HEAD_INJECT
        and "toolbarMaxWidth(screenRect.width, vw)" in viewer_layer.BODY_INJECT
        and "row.style.setProperty('--ext-dock-max-width', dockMaxWidth + 'px')" in viewer_layer.BODY_INJECT
        and "row.style.setProperty('--ext-dock-shift', centeredDockOffset(" in viewer_layer.BODY_INJECT
        and "screenRect.left, screenRect.width, dockRect.left, dockRect.width, currentDockOffset)"
        in viewer_layer.BODY_INJECT
        and "trayObserver.observe(row)" in viewer_layer.BODY_INJECT
    ),
    "More expands and collapses panels at every window width": (
        "function toggleMorePanels()" in viewer_layer.BODY_INJECT
        and "tray.classList.toggle('collapsed', !expanded)" in viewer_layer.BODY_INJECT
        and "moreBtn.setAttribute('aria-expanded', String(expanded))" in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in toolbar_layout_checks.items() if not present)
keymap_checks = {
    "versioned key mappings are saved locally": (
        "localStorage.getItem('ext-game-keymap-v1')" in viewer_layer.BODY_INJECT
        and "localStorage.setItem('ext-game-keymap-v1'" in viewer_layer.BODY_INJECT
    ),
    "separate popup editor has a distinct live preview": (
        "id=\"ext-km-preview-canvas\"" in viewer_layer.BODY_INJECT
        and "aria-modal', 'true'" in viewer_layer.BODY_INJECT
        and "#ext-km-modal.open { display:flex; flex-direction:column }" in viewer_layer.HEAD_INJECT
    ),
    "tap, hold, long-press, double-tap and swipe actions are selectable": (
        all(f'<option value="{action}">' in viewer_layer.BODY_INJECT
            for action in ("tap", "hold", "long", "double", "swipe"))
        and "function startMappedAction(mapping)" in viewer_layer.BODY_INJECT
    ),
    "HD and Lite preview sources are supported": (
        "window.__extKeymapPreviewSource?.() || canvas" in viewer_layer.BODY_INJECT
        and "window.__extKeymapPreviewSource = () => basicOn && basic.naturalWidth ? basic : canvas" in viewer_layer.BODY_INJECT
    ),
    "key mapping opens in a separate popup window": (
        "['keys', () => keymapMode ? 'Close Key Mapping' : 'Game Key Mapping'" in viewer_layer.BODY_INJECT
        and "if (next && !keymapMode && compactPref())" in viewer_layer.BODY_INJECT
        and "window.open('about:blank', 'idevice-game-keymap'" in viewer_layer.BODY_INJECT
        and "popupDocument.head.appendChild(style.cloneNode(true))" in viewer_layer.BODY_INJECT
        and "popupDocument.body.appendChild(keyPanel)" in viewer_layer.BODY_INJECT
        and "popup.addEventListener('keydown', handleKeymapKeydown, true)" in viewer_layer.BODY_INJECT
        and "if (keymapMode && compactPref() && menuOpen) setMenu(false)" in viewer_layer.BODY_INJECT
    ),
    "Classic mode opens the editor directly in the viewer": (
        "if (next && !keymapMode && compactPref())" in viewer_layer.BODY_INJECT
        and "keyPanel.classList.add('open')" in viewer_layer.BODY_INJECT
    ),
    "popup key mapping closes cleanly and restores focus": (
        "function handleKeymapPopupUnload(popup)" in viewer_layer.BODY_INJECT
        and "document.body.appendChild(keyPanel)" in viewer_layer.BODY_INJECT
        and "keyPanel.ownerDocument.activeElement" in viewer_layer.BODY_INJECT
    ),
    "editor blocks viewer shortcuts and traps tab focus": (
        "if (e.key === '?' || e.ctrlKey || e.altKey || e.metaKey)" in viewer_layer.BODY_INJECT
        and "keyPanel.contains(activeElement)" in viewer_layer.BODY_INJECT
    ),
    "single-finger limit is communicated": (
        "Native touch supports one finger at a time." in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in keymap_checks.items() if not present)
if missing:
    print("viewer cutout wiring missing: " + ", ".join(missing))
    sys.exit(1)

wheel_helper = re.search(
    r"  function wheelDeltaToDevice\(dx, dy, rotation\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not wheel_helper:
    print("viewer wheel-rotation helper is missing")
    sys.exit(1)
wheel_tests = """
const assert = require('node:assert/strict');
assert.deepEqual(wheelDeltaToDevice(0, 1, 0), [0, 1]);
assert.deepEqual(wheelDeltaToDevice(0, 1, 90), [1, 0]);
assert.deepEqual(wheelDeltaToDevice(0, 1, -90), [-1, 0]);
assert.deepEqual(wheelDeltaToDevice(0, 1, 180), [0, -1]);
assert.deepEqual(wheelDeltaToDevice(1, 0, 90), [0, -1]);
"""
result = subprocess.run(
    ["node", "-e", wheel_helper.group(0) + "\n" + wheel_tests],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

offset_helper = re.search(
    r"  function floatingButtonOffsets\(size, gap\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not offset_helper:
    print("floating control position helper is missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        offset_helper.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.deepEqual(floatingButtonOffsets(42, 6), [0, 48, 96]);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

centering_helpers = re.search(
    r"  function stageCenterOffset\(leftWidth, rightWidth\) \{.*?\n  \}"
    r"\s*function centeredStageAvailableWidth\(viewportWidth, leftWidth, rightWidth, padding\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not centering_helpers:
    print("viewer stage-centering helpers are missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        centering_helpers.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.equal(stageCenterOffset(300, 100), -100);"
        + "\nassert.equal(stageCenterOffset(100, 300), 100);"
        + "\nassert.equal(stageCenterOffset(120, 120), 0);"
        + "\nassert.equal(centeredStageAvailableWidth(1400, 300, 100, 40), 760);"
        + "\nassert.equal(centeredStageAvailableWidth(1400, 100, 300, 40), 760);"
        + "\nassert.equal(centeredStageAvailableWidth(800, 0, 0, 40), 760);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

dock_helper = re.search(
    r"  function centeredDockOffset\(screenLeft, screenWidth, dockLeft, dockWidth, currentOffset\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not dock_helper:
    print("viewer dock-centering helper is missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        dock_helper.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.equal(centeredDockOffset(270, 740, 208, 873, 0), -4.5);"
        + "\nassert.equal(centeredDockOffset(270, 740, 203.5, 873, -4.5), -4.5);"
        + "\nassert.equal(centeredDockOffset(270, 740, 195.5, 880, -4.5), 0);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

toolbar_width_helper = re.search(
    r"  function toolbarMaxWidth\(screenWidth, viewportWidth\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not toolbar_width_helper:
    print("viewer toolbar-width helper is missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        toolbar_width_helper.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.equal(toolbarMaxWidth(1185, 1405), 1185);"
        + "\nassert.equal(toolbarMaxWidth(400, 1405), 760);"
        + "\nassert.equal(toolbarMaxWidth(400, 700), 676);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

stage_height_helper = re.search(
    r"  function stageCanvasAvailableHeight\(stageHeight, rowHeight, paddingTop, paddingBottom, gap\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not stage_height_helper:
    print("viewer stage-height helper is missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        stage_height_helper.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.equal(stageCanvasAvailableHeight(700, 52, 4, 4, 8), 632);"
        + "\nassert.equal(stageCanvasAvailableHeight(90, 52, 4, 4, 8), 100);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

stick_helper = re.search(
    r"  function stickVector\(keys\) \{.*?\n  \}",
    viewer_layer.BODY_INJECT,
    re.S,
)
if not stick_helper:
    print("viewer WASD stick-vector helper is missing")
    sys.exit(1)
result = subprocess.run(
    [
        "node",
        "-e",
        stick_helper.group(0)
        + "\nconst assert = require('node:assert/strict');"
        + "\nassert.deepEqual(stickVector(new Set(['KeyW'])), [0, -1]);"
        + "\nconst diagonal = stickVector(new Set(['KeyD', 'KeyS']));"
        + "\nassert.ok(Math.abs(diagonal[0] - Math.SQRT1_2) < 1e-12);"
        + "\nassert.ok(Math.abs(diagonal[1] - Math.SQRT1_2) < 1e-12);"
        + "\nassert.deepEqual(stickVector(new Set(['KeyA', 'KeyD'])), [0, 0]);",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

keymap_helpers = [extract_js_function(name) for name in ("bindableKeyCode", "keyCodeToHid", "validKeymap")]
if any(helper is None for helper in keymap_helpers):
    print("viewer keymap validation helpers are missing")
    sys.exit(1)
keymap_tests = """
const assert = require('node:assert/strict');
assert.equal(bindableKeyCode('KeyA'), true);
assert.equal(bindableKeyCode('Digit0'), true);
assert.equal(bindableKeyCode('ControlLeft'), false);
assert.equal(keyCodeToHid('KeyA'), 4);
assert.equal(keyCodeToHid('Digit1'), 30);
assert.equal(keyCodeToHid('Digit0'), 39);
assert.equal(keyCodeToHid('F12'), 69);
const valid = {version: 1, taps: [{id: 'tap-1', code: 'KeyE', x: 0.3, y: 0.7}],
               stick: {x: 0.5, y: 0.6}};
const normalized = validKeymap(valid);
assert.deepEqual(normalized, {version: 1, enabled: true,
  taps: [{id: 'tap-1', code: 'KeyE', x: 0.3, y: 0.7, action: 'tap',
          enabled: true, duration: 65, endX: 0.3, endY: 0.7}],
  stick: {x: 0.5, y: 0.6}});
const swipe = validKeymap({...valid, enabled: false,
  taps: [{id: 'swipe-1', code: 'Space', x: 0.3, y: 0.7, action: 'swipe',
          duration: 700, endX: 0.8, endY: 0.9}]});
assert.equal(swipe.enabled, false);
assert.equal(swipe.taps[0].action, 'swipe');
assert.equal(swipe.taps[0].duration, 700);
assert.equal(validKeymap({...valid, enabled: 'yes'}), null);
assert.equal(validKeymap({...valid, taps: [{...valid.taps[0], duration: 10001}]}), null);
assert.equal(validKeymap({...valid, taps: [{id: 'tap-1', code: 'KeyE', x: 1.1, y: 0.7}]}), null);
assert.equal(validKeymap({...valid, stick: {x: 0.5, y: -0.1}}), null);
assert.equal(validKeymap({...valid, taps: [...valid.taps, {...valid.taps[0], id: 'tap-2'}]}), null);
assert.equal(validKeymap({...valid, taps: [...valid.taps, {...valid.taps[0], code: 'KeyB'}]}), null);
assert.equal(validKeymap({...valid, taps: [{id: 'tap-1', code: 'KeyW', x: 0.3, y: 0.7}]}), null);
"""
result = subprocess.run(
    ["node", "-e", "\n".join(helper for helper in keymap_helpers if helper) + "\n" + keymap_tests],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
    sys.exit(1)

js = "\n;\n".join(re.findall(r"<script[^>]*>(.*?)</script>", viewer_layer.HEAD_INJECT + viewer_layer.BODY_INJECT, re.S))
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
Path(f.name).unlink()
if r.returncode:
    print(r.stderr)
    sys.exit(1)
print(f"viewer JS OK ({len(js)} chars)")
