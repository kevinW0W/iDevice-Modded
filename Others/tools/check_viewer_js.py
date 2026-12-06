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
    "PiP cutout state follows the toggle": (
        re.search(
            r"pipDoc\.body\.replaceChildren\(stage, extPhone, homeBar, extCtl\);\s*updateNotchState\(\);",
            viewer_layer.BODY_INJECT,
        )
        is not None
        and "if (pipBody) pipBody.classList.toggle('ext-notch-visible', proNotch);" in viewer_layer.BODY_INJECT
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
        and "window.__extKeymapPreviewSource = () => basicOn && basicFrameAvailable ? basic : canvas" in viewer_layer.BODY_INJECT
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
fullscreen_checks = {
    "Big Screen supports browser fullscreen APIs and reports failures": (
        "root.requestFullscreen || root.webkitRequestFullscreen" in viewer_layer.BODY_INJECT
        and "document.webkitExitFullscreen" in viewer_layer.BODY_INJECT
        and "fullscreenFailure('request', error)" in viewer_layer.BODY_INJECT
    ),
    "Escape exits CSS-only Big Screen": (
        "if (e.key !== 'Escape') return;" in viewer_layer.BODY_INJECT
        and "activeFullscreenElement()) return;" in viewer_layer.BODY_INJECT
    ),
    "Big Screen controls can be revealed without hover": (
        "window.addEventListener('pointermove', trackBigToolbarPointer)" in viewer_layer.BODY_INJECT
        and "window.addEventListener('touchstart', revealBigToolbar" in viewer_layer.BODY_INJECT
    ),
    "Big Screen follows the browser's dynamic viewport": (
        "height:100vh; height:100dvh; min-height:100dvh" in viewer_layer.HEAD_INJECT
        and "window.visualViewport?.addEventListener('resize', refitCanvas)" in viewer_layer.BODY_INJECT
    ),
    "Big Screen fits independently of the saved view zoom": (
        "availH / (natH + frameExtra)) * (big ? 1 : z)" in viewer_layer.BODY_INJECT
    ),
    "shared viewers use browser fullscreen instead of floating-window mode": (
        "const compactPref = () => !sharedViewer && stored('ext-compact') !== '0'" in viewer_layer.BODY_INJECT
        and "function setBig(on)" in viewer_layer.BODY_INJECT
        and "if (compactPref()) {" in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in fullscreen_checks.items() if not present)
share_checks = {
    "classic HD toolbar exposes the share toggle": (
        "shareButton.className = 'btn'" in viewer_layer.BODY_INJECT
        and "shareButton.addEventListener('click', toggleLanShare)" in viewer_layer.BODY_INJECT
        and "if (!sharedViewer) row.appendChild(shareButton)" in viewer_layer.BODY_INJECT
        and "sharePublicLabel.append(" not in viewer_layer.BODY_INJECT
        and "row.appendChild(shareDialogPublicLabel)" not in viewer_layer.BODY_INJECT
        and "shareButton.textContent = sharing ? 'Stop sharing' : 'Share IP'" in viewer_layer.BODY_INJECT
    ),
    "sharing popup shows the address and full access link": (
        "Sharing is running" in viewer_layer.BODY_INJECT
        and "shareDialog.showModal()" in viewer_layer.BODY_INJECT
        and "shareDialogAddress.textContent = address" in viewer_layer.BODY_INJECT
        and "shareLinkInput.value = url" in viewer_layer.BODY_INJECT
        and "Allow Public (unsafe)" in viewer_layer.BODY_INJECT
        and "id=\"ext-share-dialog-public\" type=\"checkbox\"" in viewer_layer.BODY_INJECT
        and "WDA Video support" in viewer_layer.BODY_INJECT
        and "id=\"ext-share-dialog-wda\" type=\"checkbox\"" in viewer_layer.BODY_INJECT
        and "Allow H.264 (Airplay)" in viewer_layer.BODY_INJECT
        and "id=\"ext-share-dialog-airplay\" type=\"checkbox\"" in viewer_layer.BODY_INJECT
        and "shareApplyButton.textContent = changed ? 'Apply' : 'Applied'" in viewer_layer.BODY_INJECT
        and "#ext-share-apply { min-height:28px; padding:4px 8px; font-size:12px; }" in viewer_layer.HEAD_INJECT
        and "async function applyShareAccessMode()" in viewer_layer.BODY_INJECT
        and "allow_wda_video: shareDialogWdaInput.checked" in viewer_layer.BODY_INJECT
        and "allow_h264: shareDialogAirplayInput.checked" in viewer_layer.BODY_INJECT
        and "Could not enable AirPlay: install UxPlay with its GStreamer runtime" in viewer_layer.BODY_INJECT
        and "set IDESKTOP_UXPLAY to its full path" in viewer_layer.BODY_INJECT
    ),
    "sharing popup window is limited to Floating mode": (
        "function openSharePopup()" in viewer_layer.BODY_INJECT
        and "window.open('about:blank', 'idesktop-share-info'" in viewer_layer.BODY_INJECT
        and "popupDocument.body.appendChild(shareDialog)" in viewer_layer.BODY_INJECT
        and "function restoreSharePopup(closePopup)" in viewer_layer.BODY_INJECT
        and "if (!sharing && compactPref())" in viewer_layer.BODY_INJECT
        and "else if (!sharedViewer && !shareDialog.open)" in viewer_layer.BODY_INJECT
        and viewer_layer.BODY_INJECT.index("const popupResult = openSharePopup();")
        < viewer_layer.BODY_INJECT.index("const response = await fetch(shareEndpoint()")
    ),
    "sharing address appears in the classic top bar only": (
        "if (!sharedViewer) document.getElementById('topbar')?.appendChild(shareAddress)" in viewer_layer.BODY_INJECT
        and "shareAddress.textContent = host ? 'Sharing: ' + host : ''" in viewer_layer.BODY_INJECT
    ),
    "LAN sharing is opt-in and can be stopped": (
        "['share', () => sharing ? 'Stop sharing' : 'Share IP', toggleLanShare]" in viewer_layer.BODY_INJECT
        and "allow_wda_video: shareDialogWdaInput.checked" in viewer_layer.BODY_INJECT
        and "allow_h264: shareDialogAirplayInput.checked" in viewer_layer.BODY_INJECT
        and "if (sharing) {" in viewer_layer.BODY_INJECT
        and "shareDialogPublicInput.checked = sharingPublic" in viewer_layer.BODY_INJECT
        and "Public access link (no token)" in viewer_layer.BODY_INJECT
        and "Anyone who can reach this IP and port can control this device while sharing is on." in viewer_layer.BODY_INJECT
        and "shareApplyButton.disabled = !sharing || !changed" in viewer_layer.BODY_INJECT
    ),
    "AirPlay H.264 frames are shown in the shared browser": (
        "sharedViewer ? '/__idesktop/airplay' : 'http://127.0.0.1:__AIRPLAY_PORT__'" in viewer_layer.BODY_INJECT
        and "fetch(AIRPLAY + '/status', {cache: 'no-store'})" in viewer_layer.BODY_INJECT
        and "basic.src = AIRPLAY + '/mjpeg?t=' + basicSrcAt" in viewer_layer.BODY_INJECT
        and "basic.src = MJPEG + '?t=' + basicSrcAt" in viewer_layer.BODY_INJECT
        and "Waiting for AirPlay. Select this PC from Screen Mirroring on your iPhone." in viewer_layer.BODY_INJECT
        and "needsWdaForAirplayFallback && auto.running && sharedWdaVideoAllowed" in viewer_layer.BODY_INJECT
        and "auto.share_wda_video" in viewer_layer.BODY_INJECT
        and "typeof st.wda_mjpeg_age === 'number' && st.wda_mjpeg_age > 8" in viewer_layer.BODY_INJECT
        and "basic.addEventListener('error'" in viewer_layer.BODY_INJECT
        and "AirPlay has no picture - using the lower-rate Automation feed" in viewer_layer.BODY_INJECT
        and "Or turn on Automation in the controls for a lower-rate fallback." in viewer_layer.BODY_INJECT
        and "document.getElementById('ext-hevc-warning')?.remove()" in viewer_layer.BODY_INJECT
    ),
    "AirPlay audio source follows receiver connection": (
        "window.__idesktop_set_audio_source?.(" in viewer_layer.BODY_INJECT
        and "connected ? AIRPLAY + '/audio.bin' : '/audio.bin'" in viewer_layer.BODY_INJECT
        and "connected ? 44100 : 48000" in viewer_layer.BODY_INJECT
    ),
    "shared viewer uses same-origin proxy paths": (
        "meta[name=\"idesktop-shared-viewer\"]" in viewer_layer.BODY_INJECT
        and "sharedViewer ? '/__idesktop/ext' : 'http://127.0.0.1:__EXT_PORT__'" in viewer_layer.BODY_INJECT
        and "sharedViewer ? '/__idesktop/ctl' : 'http://127.0.0.1:__CTL_PORT__'" in viewer_layer.BODY_INJECT
        and "sharedViewer ? '/__idesktop/mjpeg/' : 'http://127.0.0.1:__MJPEG_PORT__/'" in viewer_layer.BODY_INJECT
    ),
    "shared Classic HD keeps its layout until Floating Phone opens": (
        "document.body.classList.add('ext-shared')" in viewer_layer.BODY_INJECT
        and "body.ext-shared #stage-wrap" not in viewer_layer.HEAD_INJECT
        and "body.ext-shared #bottom-row" not in viewer_layer.HEAD_INJECT
        and "pipDoc.body.className = 'ext-compact ext-shared-floating'" in viewer_layer.BODY_INJECT
        and "'#ext-pip-stage{position:fixed;z-index:0;inset:0" in viewer_layer.BODY_INJECT
        and "const compactPref = () => !sharedViewer" in viewer_layer.BODY_INJECT
    ),
    "Floating Phone PiP reuses the local shell and restores moved nodes": (
        "window.documentPictureInPicture?.requestWindow" in viewer_layer.BODY_INJECT
        and "pipApi.requestWindow({" in viewer_layer.BODY_INJECT
        and "canvas.captureStream(30)" in viewer_layer.BODY_INJECT
        and "video.requestPictureInPicture()" in viewer_layer.BODY_INJECT
        and "moveIntoPip(canvas, extBezel)" in viewer_layer.BODY_INJECT
        and "moveIntoPip(frameNotch, extBezel)" in viewer_layer.BODY_INJECT
        and "moveIntoPip(basic, extBezel)" in viewer_layer.BODY_INJECT
        and "moveIntoPip(disc, extBezel)" in viewer_layer.BODY_INJECT
        and "moveIntoPip(paused, extBezel)" in viewer_layer.BODY_INJECT
        and "pipBody.classList.toggle('ext-basic-on', on)" in viewer_layer.BODY_INJECT
        and "for (const button of hardwareButtons) moveIntoPip(button, extPhone)" in viewer_layer.BODY_INJECT
        and "pipDoc.body.replaceChildren(stage, extPhone, homeBar, extCtl)" in viewer_layer.BODY_INJECT
        and "place(extPhone, X, OY, frame.pw, frame.ph, frame.R)" in viewer_layer.BODY_INJECT
        and "place(extBezel, frame.RIM, frame.RIM" in viewer_layer.BODY_INJECT
        and "originalHardwareStyles = new Map" in viewer_layer.BODY_INJECT
        and "originalHomeBarStyle = homeBar.getAttribute('style')" in viewer_layer.BODY_INJECT
        and "homeBar.setAttribute('style', originalHomeBarStyle)" in viewer_layer.BODY_INJECT
        and "restorePipNodes();" in viewer_layer.BODY_INJECT
        and "phonePlaceholder.replaceWith(extPhone)" in viewer_layer.BODY_INJECT
        and "homeBarPlaceholder.replaceWith(homeBar)" in viewer_layer.BODY_INJECT
        and "iDesktopFloatingViewer" in viewer_layer.BODY_INJECT
        and "resizable=yes" in viewer_layer.BODY_INJECT
        and "const pipPadding = 12;" in viewer_layer.BODY_INJECT
        and "const pipWidth = Math.round(phoneWidth + pipPadding * 2);" in viewer_layer.BODY_INJECT
        and "const pipHeight = Math.round(phoneLength + HOMEBAR_H + HOMEBAR_GAP + pipPadding * 2);" in viewer_layer.BODY_INJECT
        and "const phoneAspect = natW > 0 && natH > 0 ? natW / natH : DEFAULT_SCREEN_WIDTH / DEFAULT_SCREEN_HEIGHT;" in viewer_layer.BODY_INJECT
        and "sharedPipButton = b; b.textContent = 'Floating Phone'" in viewer_layer.BODY_INJECT
        and "['layout', 'Classic window'" in viewer_layer.BODY_INJECT
        and "if (sharedViewer && sharedPipWindow) { sharedPipWindow.close(); return; }" in viewer_layer.BODY_INJECT
        and "!['share', 'min', 'close'].includes(icon)" in viewer_layer.BODY_INJECT
    ),
    "PiP resize scales the phone and tools to the user's new window size": (
        "pipWindow.resizeTo?.(initialWidth, initialHeight)" not in viewer_layer.BODY_INJECT
        and "sharedPipLayout?.();" in viewer_layer.BODY_INJECT
        and "frameFor(length)" in viewer_layer.BODY_INJECT
        and "const controlsGutter = menuOpen && vw >= 420 ? controlWidth + GAP + PAD : 0" in viewer_layer.BODY_INJECT
        and "const phoneAvailW = Math.max(40, vw - PAD * 2 - controlsGutter)" in viewer_layer.BODY_INJECT
        and "const phoneAvailH = Math.max(40, vh - PAD * 2 - homeSpace)" in viewer_layer.BODY_INJECT
        and "while ((frame.pw > phoneAvailW || frame.ph > phoneAvailH) && length > 40)" in viewer_layer.BODY_INJECT
    ),
    "SPS visible crop fills the 1296x2816 screen in every layout": (
        "const DEFAULT_SCREEN_WIDTH = 1296, DEFAULT_SCREEN_HEIGHT = 2816;" in viewer_layer.BODY_INJECT
        and "natW = spsW || DEFAULT_SCREEN_WIDTH;" in viewer_layer.BODY_INJECT
        and "natH = spsH || DEFAULT_SCREEN_HEIGHT;" in viewer_layer.BODY_INJECT
        and "let spsW = 0, spsH = 0, spsX = 0, spsY = 0;" in viewer_layer.BODY_INJECT
        and "x = sw * l; y = sh * t;" in viewer_layer.BODY_INJECT
        and "return (w > 0 && h > 0) ? {width: w, height: h, x, y} : null;" in viewer_layer.BODY_INJECT
        and "x = spsX; y = spsY; w = spsW; h = spsH;" in viewer_layer.BODY_INJECT
        and "visibleRect: {x, y, width: w, height: h}" in viewer_layer.BODY_INJECT
        and "const B = Math.max(7, Math.round(length * 0.009));" in viewer_layer.BODY_INJECT
        and "place(canvas, frame.B, frame.B, frame.sw, frame.sh," in viewer_layer.BODY_INJECT
        and "const RIM = Math.max(3, Math.round(L * 0.0035)), B = Math.max(7, Math.round(L * 0.009)), E = RIM + B;"
        in viewer_layer.BODY_INJECT
    ),
    "Floating Phone tools use a compact bottom-right button and scrollable menu": (
        "const FAB = 40, PH = 32, PW = 196, PAD = pipPadding, GAP = 14;" in viewer_layer.BODY_INJECT
        and "pipMenu.id = 'ext-pip-tools-menu'" in viewer_layer.BODY_INJECT
        and "pipMenu.style.overflowY = 'auto'" in viewer_layer.BODY_INJECT
        and "pipMenu.style.height = Math.max(0, vh - PAD * 2 - FAB - GAP) + 'px'" in viewer_layer.BODY_INJECT
        and "place(fab, vw - PAD - FAB, vh - PAD - FAB, FAB, FAB, 10)" in viewer_layer.BODY_INJECT
        and "originalPipControlStyles = new Map" in viewer_layer.BODY_INJECT
        and "pipMenu?.remove()" in viewer_layer.BODY_INJECT
    ),
    "mobile browsers prefer video-only PiP, including WebKit's prefixed API": (
        "const isMobileBrowser = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)" in viewer_layer.BODY_INJECT
        and "navigator.maxTouchPoints > 1" in viewer_layer.BODY_INJECT
        and "video.webkitSetPresentationMode('picture-in-picture')" in viewer_layer.BODY_INJECT
        and "if (isMobileBrowser()) {" in viewer_layer.BODY_INJECT
        and "Video Picture-in-Picture is unavailable in this mobile browser." in viewer_layer.BODY_INJECT
        and "const canPip = isMobileBrowser()" in viewer_layer.BODY_INJECT
    ),
    "shared viewer hides host window controls": (
        "['share', 'min', 'close'].includes(icon)" in viewer_layer.BODY_INJECT
        and "if (sharedViewer) return;" in viewer_layer.BODY_INJECT
    ),
    "HEVC warning describes the receiving browser or device": (
        "This device or browser cannot decode HEVC video." in viewer_layer.BODY_INJECT
        and "const isWindows = /Windows/i.test(navigator.userAgent);" in viewer_layer.BODY_INJECT
        and "if (storeButton)" in viewer_layer.BODY_INJECT
    ),
    "startup recovery does not reload browsers without HEVC support": (
        "let receiverSupportsHevc = false, hevcSupportChecked = false;" in viewer_layer.BODY_INJECT
        and "receiverSupportsHevc = ok;" in viewer_layer.BODY_INJECT
        and "if (everDrew || disconnected || !receiverSupportsHevc || Date.now() - loadedAt < 15000) return;"
        in viewer_layer.BODY_INJECT
    ),
}
missing.extend(name for name, present in share_checks.items() if not present)
if missing:
    print("viewer cutout wiring missing: " + ", ".join(missing))
    sys.exit(1)

notch_state_function = extract_js_function("updateNotchState")
if not notch_state_function:
    print("viewer notch state synchronizer is missing")
    sys.exit(1)
notch_state_test = """
const assert = require('node:assert/strict');
const makeBody = () => {
  const classes = new Set();
  return {classList: {
    toggle(name, enabled) { enabled ? classes.add(name) : classes.delete(name); },
    contains(name) { return classes.has(name); },
  }};
};
const document = {body: makeBody()};
const pipBody = makeBody();
const sharedPipWindow = {closed: false, document: {body: pipBody}};
let proNotch = true;
let notchButton = null;
const notchLabel = () => 'Pro Notch: ' + (proNotch ? 'on' : 'off');
const notchTip = () => 'Show or hide the Pro Dynamic Island over the mirrored screen';
"""
result = subprocess.run(
    [
        "node",
        "-e",
        notch_state_test
        + "\n"
        + notch_state_function
        + "\nupdateNotchState();"
        + "\nassert.equal(document.body.classList.contains('ext-notch-visible'), true);"
        + "\nassert.equal(pipBody.classList.contains('ext-notch-visible'), true);"
        + "\nproNotch = false; updateNotchState();"
        + "\nassert.equal(document.body.classList.contains('ext-notch-visible'), false);"
        + "\nassert.equal(pipBody.classList.contains('ext-notch-visible'), false);"
        + "\nsharedPipWindow.closed = true; proNotch = true; updateNotchState();",
    ],
    capture_output=True,
    text=True,
)
if result.returncode:
    print(result.stderr)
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
