"""Our layer on top of pymobiledevice3's serve-web viewer page.

Re-read on every page load (see native.build_html), so editing this file and pressing F5 in the
viewer updates the UI without restarting the stream -- which matters during calls, when iOS
refuses to start a new HD session.
"""

HEAD_INJECT = """
<script>
// First run: start with both side panels collapsed so the phone gets the window.
try { for (const s of ['left','right']) if (!localStorage.getItem('tray-'+s)) localStorage.setItem('tray-'+s,'collapsed'); } catch (e) {}
</script>
<style>
 #brand, #brand-logo { display:none }
 #topbar { min-height:0; padding-top:4px; padding-bottom:4px }
 #stage-wrap { position:relative; left:var(--ext-center-shift, 0px); padding:4px 8px; gap:8px }
 #bottom-row { position:relative; left:var(--ext-dock-shift, 0px); box-sizing:border-box;
   max-width:min(100%, var(--ext-dock-max-width, 100%)); flex-wrap:wrap; justify-content:center; gap:4px }
 #bottom-row .btn { padding:4px 10px; font-size:12px }
 #left-tray .btn.ext-toggle-on, #bottom-row .btn.ext-toggle-on {
   color:#6cb4ff; background:#1d2b40; border-color:#4b88c9 }
 #left-tray .btn.ext-toggle-on:hover, #bottom-row .btn.ext-toggle-on:hover { background:#24354e }
 @media (min-width: 901px) {
   #workspace { align-items:stretch }
   #stage-wrap { justify-content:safe center }
   html, body { height:100%; min-height:0; overflow:hidden }
   body { height:100vh; height:100dvh }
   #workspace, #stage-wrap { min-height:0 }
   .tray .tray-content { max-height:calc(100dvh - 110px) }
 }
 @media (max-width: 900px) { body:not(.ext-more) #left-tray, body:not(.ext-more) #right-tray { display:none } }
 canvas { image-rendering:auto !important }
 /* Big Screen: fullscreen, no chrome, toolbar slides up when the mouse nears the bottom edge. */
 body.ext-big #topbar, body.ext-big #left-tray, body.ext-big #right-tray { display:none !important }
 body.ext-big { overflow:hidden; background:#000 }
 body.ext-big #stage-wrap { padding:0; gap:0; justify-content:center; height:100vh; height:100dvh; min-height:100dvh }
 body.ext-big #stage::before { display:none }
 body.ext-big #bottom-row { position:fixed; left:50%; bottom:10px; transform:translate(-50%, 140%);
   transition:transform .18s ease; z-index:50; background:#111d; backdrop-filter:blur(8px);
   border-radius:12px; padding:6px; max-width:96vw; pointer-events:none }
 body.ext-big.ext-show-row #bottom-row { transform:translate(-50%, 0); pointer-events:auto }
 body.ext-big canvas { border-radius:0 !important }
 #ext-toast { position:fixed; left:50%; bottom:14px; transform:translateX(-50%); background:#000c; color:#fff;
              font:12px system-ui; padding:6px 12px; border-radius:8px; pointer-events:none; opacity:0;
              transition:opacity .25s }
 #ext-toast.show { opacity:1 }
 #ext-share-address { display:none; margin-left:10px; padding:4px 10px; border:1px solid #4a78a8;
   border-radius:999px; color:#b9dcff; background:#17304a; font:12px system-ui,sans-serif; white-space:nowrap }
 #ext-share-address.visible { display:inline-flex; align-items:center }
 #ext-share-dialog-public-label, #ext-share-dialog-wda-label, #ext-share-dialog-airplay-label {
   display:flex; align-items:center; gap:8px; margin:0 0 12px;
   color:#d5dbe5; font:13px system-ui,sans-serif }
 #ext-share-dialog-public-label input { accent-color:#e49b38 }
 #ext-share-dialog-public-label.public-on { color:#ffd18a }
 #ext-share-dialog-wda-label input { accent-color:#a88bff }
 #ext-share-dialog-wda-label.wda-on { color:#d0c4ff }
 #ext-share-dialog-airplay-label input { accent-color:#62c3ff }
 #ext-share-dialog-airplay-label.airplay-on { color:#a9e3ff }
 #ext-share-dialog-airplay-name { margin:-5px 0 12px; color:#98a7ba; font-size:12px }
 #ext-share-dialog { width:min(520px,calc(100vw - 32px)); max-width:calc(100vw - 32px); padding:0;
   border:1px solid #ffffff25; border-radius:16px; color:#f4f6fb; background:#171b24;
   box-shadow:0 20px 70px #000b; font:14px/1.45 system-ui,sans-serif }
 #ext-share-dialog::backdrop { background:#0009; backdrop-filter:blur(4px) }
 #ext-share-card { padding:22px }
 #ext-share-title { margin:0 0 8px; font-size:20px }
 #ext-share-address-line { margin:0 0 14px; color:#c2c9d4 }
 #ext-share-link { box-sizing:border-box; width:100%; min-height:40px; padding:8px 10px; border:1px solid #ffffff25;
   border-radius:8px; color:#edf5ff; background:#0d1118; font:12px/1.4 ui-monospace,monospace }
 #ext-share-actions { display:flex; justify-content:flex-end; gap:8px; margin-top:14px }
 #ext-share-apply { min-height:28px; padding:4px 8px; font-size:12px; }
 #ext-share-copy-status { min-height:18px; margin:9px 0 0; color:#a9d4ff; font-size:12px }
 #ext-share-dialog button:focus-visible { outline:2px solid #65b7ff; outline-offset:2px }
 #ext-shared-pip-placeholder { display:grid; place-items:center; box-sizing:border-box; width:100%; height:100%;
   padding:24px; color:#c6d1df; text-align:center; font:14px/1.5 system-ui,sans-serif;
   background:radial-gradient(ellipse at center,#1a2331,#080b11 72%); }
 /* Only show "Stream offline" when it lasts: brief gaps (window brought back from the background,
    a dropped keyframe, a still screen) recover by themselves within a second or two. */
 #offline-overlay:not(.hidden) { animation:ext-late 3s steps(1, end) both }
 body.ext-basic-on #offline-overlay { display:none !important }
 @keyframes ext-late { from { opacity:0; visibility:hidden } to { opacity:1; visibility:visible } }
 /* Floating iPhone: the helper clips the browser window to the phone body, its side buttons and
    the floating controls (winshape.py), so everything else is see-through desktop. */
 html:has(body.ext-compact), body.ext-compact { background:#000 !important; overflow:hidden; margin:0 }
 body.ext-compact #topbar, body.ext-compact #workspace { display:none !important }
 body.ext-compact #bottom-row { display:none !important }
 #ext-phone, #ext-ctl { display:none }
 body.ext-compact #ext-phone { display:block; position:fixed; top:0; box-sizing:border-box; touch-action:none;
   background:linear-gradient(140deg,#a4a19a 0%,#55534f 22%,#8d8a84 48%,#3e3c39 74%,#9c9993 100%); cursor:grab; z-index:10 }
 body.ext-compact #ext-phone:active { cursor:grabbing }
 #ext-bezel { position:absolute; box-sizing:border-box; background:#030303;
   box-shadow:inset 0 0 0 1px #1d1d1f, inset 0 0 6px #000 }
 body.ext-compact #ext-bezel canvas { display:block; position:absolute }
 #stage { align-items:center !important }
 #ext-notch { position:absolute; z-index:4; display:none; pointer-events:none; background:#000 }
 body.ext-notch-visible #device-frame #ext-notch,
 body.ext-compact.ext-notch-visible #ext-bezel #ext-notch { display:block }
 #ext-notch.pro { border-radius:999px; box-shadow:0 1px 2px #0008 }
 body.ext-compact #ext-phone .hw { position:absolute !important; display:block !important; margin:0 !important;
   padding:0 !important; border:0 !important; min-width:0 !important; transform:none !important;
   background:linear-gradient(90deg,#57554f,#a19e97 55%,#4f4d49) !important; border-radius:2px !important;
   box-shadow:none !important; cursor:pointer !important; opacity:1 !important }
 body.ext-compact #ext-phone .hw:hover { filter:brightness(1.25) }
 body.ext-compact #ext-phone .hw:active { filter:brightness(.8) }
 #ext-camctl { position:absolute; border-radius:2px; background:linear-gradient(90deg,#4f4d49,#8f8c86 50%,#4f4d49) }
 body.ext-compact #ext-ctl { display:block; position:fixed; top:0; z-index:20; font:500 12.5px/1 -apple-system,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif }
 /* No outline at the very edge: the window region that cuts these out is aliased, and a stepped
    edge cutting through a 1px border looks rough. Solid fills (+ an inner top highlight) stay crisp. */
 .ext-fab, .ext-pill { position:absolute; box-sizing:border-box; display:flex; align-items:center; gap:10px; cursor:pointer;
   color:#f2f2f7; background:#26262b; border:0;
   box-shadow:inset 0 1px 0 #ffffff12; user-select:none; transition:background .12s, color .12s }
 .ext-fab:hover, .ext-pill:hover { background:#34343a }
 .ext-fab:active, .ext-pill:active { background:#1b1b1f }
 .ext-fab { justify-content:center; border-radius:10px }
 .ext-fab.on { background:#1d2b40; color:#6cb4ff }
 .ext-fab.disabled { opacity:.38; cursor:default; pointer-events:none }
 .ext-pill { padding:0 12px 0 11px; gap:9px; border-radius:8px; white-space:nowrap }
 .ext-pill.on { background:#1d2b40; color:#6cb4ff }
 .ext-pill.on:hover { background:#24354e }
 .ext-pill.needs-auto { opacity:.45 }
 #ext-km-modal { position:fixed; inset:0; z-index:200; display:none; box-sizing:border-box; padding:20px;
   color:#f4f6fb; background:#090b10f5; font:14px/1.4 "Segoe UI",system-ui,sans-serif }
 #ext-km-modal.open { display:flex; flex-direction:column }
 body.ext-keymap-open { overflow:hidden }
 #ext-km-modal button, #ext-km-modal select, #ext-km-modal input { font:inherit }
 #ext-km-modal button { color:inherit; cursor:pointer }
 #ext-km-modal button:focus-visible, #ext-km-modal select:focus-visible, #ext-km-modal input:focus-visible {
   outline:2px solid #65b7ff; outline-offset:2px }
 .ext-km-header { display:flex; align-items:flex-start; justify-content:space-between; gap:16px; margin:0 auto 16px;
   width:min(1500px,100%) }
 .ext-km-title small { color:#80bfff; font-size:12px; font-weight:650; letter-spacing:.12em; text-transform:uppercase }
 .ext-km-title h1 { margin:3px 0; font-size:26px; line-height:1.2 }
 .ext-km-title p { margin:4px 0 0; color:#aeb8c8; font-size:13px }
 .ext-km-close { width:40px; height:40px; border:1px solid #ffffff20; border-radius:12px; background:#ffffff0b;
   font-size:22px !important }
 .ext-km-layout { display:grid; grid-template-columns:minmax(0,1.4fr) minmax(340px,.8fr); gap:16px;
   width:min(1500px,100%); min-height:0; flex:1; margin:0 auto }
 .ext-km-preview-card, .ext-km-sidebar { min-width:0; min-height:0; border:1px solid #ffffff1a; border-radius:16px;
   background:#141820; box-shadow:0 14px 40px #0005 }
 .ext-km-preview-card { display:flex; flex-direction:column; padding:14px }
 .ext-km-card-heading { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:12px }
 .ext-km-card-heading strong { font-size:15px }
 .ext-km-card-heading span, .ext-km-footer { color:#9ca8ba; font-size:12px }
 #ext-km-preview-wrap { position:relative; flex:1; min-height:220px; overflow:hidden; border-radius:12px;
   background:radial-gradient(ellipse at center,#202938,#07090c 75%); touch-action:none }
 #ext-km-preview-canvas { position:absolute; display:block; max-width:none; max-height:none; image-rendering:auto }
 #ext-km-preview-markers { position:absolute; pointer-events:none }
 .ext-km-marker { position:absolute; display:flex; align-items:center; justify-content:center; box-sizing:border-box;
   min-width:38px; height:38px; padding:0 8px; border:2px solid #e8f4ff; border-radius:999px;
   color:#fff; background:#1674dbd9; box-shadow:0 3px 12px #0009; font-size:12px; font-weight:700;
   transform:translate(-50%,-50%); pointer-events:auto; touch-action:none; user-select:none; cursor:grab }
 .ext-km-marker:active { cursor:grabbing }
 .ext-km-marker.selected { border-color:#ffd166; box-shadow:0 0 0 3px #ffd16655,0 3px 12px #0009 }
 .ext-km-marker.end { min-width:32px; height:32px; border-color:#ffd166; background:#bd593be8; font-size:10px }
 .ext-km-path { position:absolute; height:3px; border-radius:2px; background:#ffd166d9; transform-origin:0 50%;
   pointer-events:none }
 .ext-km-preview-hint { margin:10px 2px 0; min-height:18px; color:#b9c5d5; font-size:12px }
 .ext-km-sidebar { display:flex; flex-direction:column; overflow:hidden }
 .ext-km-toolbar { display:flex; align-items:center; gap:8px; padding:12px; border-bottom:1px solid #ffffff16 }
 .ext-km-toggle { display:flex; align-items:center; gap:8px; flex:1; font-weight:650 }
 .ext-km-toggle input, .ext-km-row input { accent-color:#3797f5 }
 .ext-km-button { min-height:34px; padding:6px 11px; border:1px solid #ffffff22; border-radius:9px; background:#252b36 }
 .ext-km-button.primary { border-color:#398ee8; background:#176bc0; font-weight:650 }
 .ext-km-button.danger { color:#ffb7b7 }
 .ext-km-list { min-height:90px; max-height:34%; overflow:auto; padding:8px 10px; border-bottom:1px solid #ffffff16 }
 .ext-km-empty { padding:18px 10px; color:#9ca8ba; text-align:center }
 .ext-km-row { display:grid; grid-template-columns:auto minmax(0,1fr) auto auto; align-items:center; gap:8px;
   margin-bottom:6px; padding:8px; border:1px solid transparent; border-radius:10px; background:#1b2029 }
 .ext-km-row.selected { border-color:#398ee8; background:#1a2a3d }
 .ext-km-key { min-width:36px; padding:5px 7px; border:1px solid #ffffff22; border-radius:7px;
   background:#0b1018; color:#d4eaff; font-weight:700; text-align:center }
 .ext-km-row-label { min-width:0; text-align:left; border:0; background:transparent; overflow:hidden; text-overflow:ellipsis }
 .ext-km-row small { display:block; color:#9ca8ba }
 .ext-km-row-action { padding:4px 6px; border:1px solid #ffffff20; border-radius:7px; background:#252b36 }
 .ext-km-editor { display:grid; grid-template-columns:1fr 1fr; gap:10px; overflow:auto; padding:12px }
 .ext-km-editor[hidden] { display:none }
 .ext-km-editor h2 { grid-column:1/-1; margin:0; font-size:15px }
 .ext-km-field { display:flex; flex-direction:column; gap:5px; color:#aeb8c8; font-size:12px }
 .ext-km-field input, .ext-km-field select { min-width:0; height:36px; padding:6px 8px; border:1px solid #ffffff20;
   border-radius:8px; color:#f4f6fb; background:#0f131a }
 .ext-km-field.full { grid-column:1/-1 }
 .ext-km-editor-actions { grid-column:1/-1; display:flex; flex-wrap:wrap; gap:7px }
 #ext-km-status { grid-column:1/-1; min-height:18px; color:#a9d4ff; font-size:12px }
 .ext-km-footer { width:min(1500px,100%); margin:12px auto 0; display:flex; justify-content:space-between; gap:12px }
 #ext-passkeys { position:relative; z-index:18; display:none; box-sizing:border-box; flex-direction:column; gap:4px;
   padding:7px 8px 8px; color:#17181b; background:rgba(215,218,225,.97); border:1px solid #ffffffb8;
   border-radius:24px; box-shadow:0 8px 24px #0005; backdrop-filter:blur(18px);
   font:13px system-ui,sans-serif; touch-action:manipulation; user-select:none }
 #ext-passkeys.open { display:flex }
 #ext-passkeys-head { display:flex; align-items:center; justify-content:flex-end; position:relative; min-height:14px }
 #ext-passkeys-head::before { content:""; position:absolute; left:50%; top:50%; width:30px; height:4px;
   border-radius:3px; background:#a9adb5; transform:translate(-50%,-50%) }
 #ext-passkeys-head button, .ext-passkeys-key { color:#17181b; border:1px solid #ffffffa8;
   border-radius:6px; background:#fff; color:#17181b; box-shadow:0 1px 0 #b8bbc2;
   font:500 clamp(11px,3.3vw,18px) system-ui,sans-serif; touch-action:manipulation }
 #ext-passkeys-head button { position:relative; z-index:1; padding:1px 8px; border-radius:999px;
   background:#ffffffb8; box-shadow:0 1px 0 #b8bbc2; font-size:10px }
 #ext-passkeys-rows { display:flex; flex:1; min-height:0; flex-direction:column; gap:5px }
 .ext-passkeys-row { display:flex; flex:1; min-height:0; justify-content:center; gap:5px }
 #ext-passkeys-rows > .ext-passkeys-row:nth-child(2) { padding:0 10px }
 .ext-passkeys-key { box-sizing:border-box; flex:1 1 0; min-width:0; padding:0 2px }
 .ext-passkeys-key.action { flex-grow:1.5; background:rgba(169,173,182,.92); border-color:#ffffff70; box-shadow:0 1px 0 #999da6 }
 .ext-passkeys-key.space { flex-grow:4 }
 .ext-passkeys-key[aria-pressed="true"] { color:#1769aa; background:#e9f4ff; border-color:#3489d8;
   box-shadow:inset 0 0 0 1px #3489d8,0 1px 0 #999da6 }
 .ext-passkeys-key.caps-lock { background:#d8eaff;
   box-shadow:inset 0 -3px 0 #3489d8,0 1px 0 #999da6 }
 .ext-passkeys-key:active, #ext-passkeys-head button:active { background:#d0d4dc }
 .ext-passkeys-key:focus-visible, #ext-passkeys-head button:focus-visible {
   outline:2px solid #1674db; outline-offset:1px }
 @media (max-width:900px) {
   #ext-km-modal { padding:12px }
   .ext-km-layout { grid-template-columns:1fr; grid-template-rows:minmax(230px,1fr) minmax(260px,1fr) }
   .ext-km-list { max-height:28% }
   .ext-km-title h1 { font-size:22px }
 }
 #ext-homebar { display:none }
 body.ext-compact #ext-homebar { position:fixed; z-index:12; box-sizing:border-box; align-items:center; justify-content:center;
   background:#26262b; box-shadow:inset 0 1px 0 #ffffff12; cursor:pointer; touch-action:none }
 body.ext-compact #ext-homebar:hover { background:#34343a }
 #ext-homebar span { width:46%; height:5px; border-radius:3px; background:#e8e8ee; pointer-events:none }
 .ext-pill.danger:hover { background:#4a1d20; color:#ffb4b4 }
 .ext-fab svg, .ext-pill svg { width:15px; height:15px; flex:none; stroke:currentColor; fill:none; stroke-width:1.9;
   stroke-linecap:round; stroke-linejoin:round; opacity:.92 }
 .ext-pill:not(.show) { display:none }
 body.ext-compact #ext-to-compact, body.ext-compact #ext-more-btn { display:none }
</style>
"""

BODY_INJECT = """
<div id="ext-toast"></div>
<script>
(() => {
  const sharedViewer = document.querySelector('meta[name="idesktop-shared-viewer"]') !== null;
  if (sharedViewer) document.body.classList.add('ext-shared');
  const EXT = sharedViewer ? '/__idesktop/ext' : 'http://127.0.0.1:__EXT_PORT__';
  const AIRPLAY = sharedViewer ? '/__idesktop/airplay' : 'http://127.0.0.1:__AIRPLAY_PORT__';
  const BOOT = '__BOOT_ID__';   // stream process instance: a new one makes this page reload itself
  const report = (msg) => fetch(EXT + '/log', {method: 'POST', body: JSON.stringify({msg})}).catch(() => {});
  window.addEventListener('error', (e) => report((e.message || '') + ' @' + (e.lineno || '?') + ' ' + (e.error && e.error.stack || '')));
  window.addEventListener('unhandledrejection', (e) => report('rejection: ' + (e.reason && (e.reason.stack || e.reason))));
  let airplayReceiverEnabled = false, airplayHasFrame = false, airplayStatusErrorReported = false;
  let receiverSupportsHevc = false, hevcSupportChecked = false;
  function updateAirPlayAudioSource() {
    const connected = airplayReceiverEnabled && airplayHasFrame;
    window.__idesktop_set_audio_source?.(
      connected ? AIRPLAY + '/audio.bin' : '/audio.bin',
      connected ? 44100 : 48000
    );
  }
  async function refreshAirPlayState() {
    try {
      const response = await fetch(AIRPLAY + '/status', {cache: 'no-store'});
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const state = await response.json();
      airplayReceiverEnabled = !!state.enabled;
      airplayHasFrame = !!state.has_frame;
      updateAirPlayAudioSource();
      airplayStatusErrorReported = false;
      if (airplayReceiverEnabled) document.getElementById('ext-hevc-warning')?.remove();
    } catch (error) {
      airplayReceiverEnabled = false;
      airplayHasFrame = false;
      updateAirPlayAudioSource();
      if (!airplayStatusErrorReported) {
        report('AirPlay relay status unavailable: ' + (error.message || error));
        airplayStatusErrorReported = true;
      }
    }
  }
  refreshAirPlayState();
  setInterval(refreshAirPlayState, 1500);
  const canvas = document.getElementById('c');
  const row = document.getElementById('bottom-row');
  const stageWrap = document.getElementById('stage-wrap');
  const toastEl = document.getElementById('ext-toast');
  let toastT = 0;
  const toast = (m) => { toastEl.textContent = m; toastEl.classList.add('show');
                         clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove('show'), 1600); };
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  function floatingButtonOffsets(size, gap) {
    const step = size + gap;
    return [0, step, step * 2];
  }
  // In-order touch delivery. Upstream fires one fetch per pointer event without waiting, so
  // they race across the browser's few connections (video, audio and clipboard streams hold
  // some open) and a "release" can land before the moves -> iOS sees a tap instead of a drag.
  // Send strictly in order on one chain; while a request is in flight, collapse queued moves
  // to the newest one (contact-start and release are never dropped).
  const rawPost = (path, payload) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                  body: JSON.stringify(payload)});
  let tq = [], tBusy = false;
  async function pumpTouch() {
    if (tBusy) return; tBusy = true;
    try {
      while (tq.length) {
        const item = tq.shift();
        try { await rawPost('/touch', item); } catch (e) {}
      }
    } finally { tBusy = false; }
  }
  let touchDown = false;
  function sendTouch(p) {
    const isMove = p.type === 'contact' && touchDown;
    if (p.type === 'contact') touchDown = true;
    if (p.type === 'release' || p.type === 'tap') touchDown = false;
    const last = tq[tq.length - 1];
    if (isMove && last && last._move) tq[tq.length - 1] = Object.assign(p, {_move: true});
    else tq.push(isMove ? Object.assign(p, {_move: true}) : p);
    pumpTouch();
    return new Promise(r => { const t = () => (tq.length || tBusy) ? setTimeout(t, 4) : r(); t(); });
  }
  const origPost = window.postJson;
  window.postJson = function (path, payload) {
    if (path === '/touch') return sendTouch(Object.assign({}, payload));
    return origPost(path, payload);
  };
  const touch = (type, x, y) => sendTouch({type, x: Math.round(x), y: Math.round(y)});
  // Right button = a long press (held as long as the button is, at least LONG_MS, and draggable:
  // context menus, Haptic Touch, moving icons). Middle button = Home (upstream used right-click).
  const LONG_MS = 600;
  let rDown = null;
  canvas.addEventListener('contextmenu', (e) => { e.preventDefault(); e.stopImmediatePropagation(); }, true);
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button === 1) {
      e.preventDefault();
      fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({name: 'home', state: 'press'})}).catch(() => {});
      return;
    }
    if (e.button !== 2) return;
    e.preventDefault();
    canvas.focus({preventScroll: true});
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
    const p = touchCoords(e);
    rDown = {id: e.pointerId, at: Date.now(), x: p.x, y: p.y};
    touch('contact', p.x, p.y);
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!rDown || e.pointerId !== rDown.id) return;
    const p = touchCoords(e);
    rDown.x = p.x; rDown.y = p.y;
    touch('contact', p.x, p.y);
  });
  const rUp = async (e) => {
    if (!rDown || e.pointerId !== rDown.id) return;
    const r = rDown; rDown = null;
    const left = LONG_MS - (Date.now() - r.at);
    if (left > 0) await sleep(left);              // a quick right-click still counts as a long press
    touch('release', r.x, r.y);
  };
  canvas.addEventListener('pointerup', rUp);
  canvas.addEventListener('pointercancel', rUp);
  // Drag in HID space (0..65535) with n samples over ms, optional hold before lifting.
  async function drag(x0, y0, x1, y1, ms = 220, hold = 0, n = 12) {
    await touch('contact', x0, y0);
    for (let i = 1; i <= n; i++) { await sleep(ms / n); await touch('contact', x0 + (x1-x0)*i/n, y0 + (y1-y0)*i/n); }
    if (hold) await sleep(hold);
    await touch('release', x1, y1);
  }
  const gestures = {
    // iOS ignores edge swipes from the HID digitizer, but a double press of Home opens the App
    // Switcher (as on Touch ID iPhones) - no Automation needed.
    'App Switcher':   async () => {
      const home = () => fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                           body: JSON.stringify({name: 'home', state: 'press'})}).catch(() => {});
      await home(); await sleep(60); await home();
    },
    'Control Center': () => drag(60000, 250, 60000, 34000, 260),
    'Notifications':  () => drag(16000, 250, 16000, 40000, 260),
    'Spotlight':      () => drag(32768, 22000, 32768, 40000, 220),
    'Back':           () => drag(300, 32768, 46000, 32768, 220),
  };
  // Add our buttons next to the built-in Swipe / Home / Siri row.
  for (const [name, fn] of Object.entries(gestures)) {
    const b = document.createElement('button'); b.className = 'btn'; b.textContent = name;
    b.addEventListener('click', () => fn()); row.appendChild(b);
  }
  let keyboardToggleOn = false, onScreenKeyboardButton = null;
  const deviceScreenshotButton = document.getElementById('screenshot');
  const entryButtons = [
    ['Passcode', openPasscode, 'Open the custom passcode keypad'],
    ['On screen Keyboard', () => toggleKeyboard(), "Show or hide the iPhone's built-in on-screen keyboard"],
    ['Passkeys', togglePasskeysKeyboard, 'Open a custom keyboard for typing into the focused iPhone field'],
  ];
  for (const [label, fn, title] of entryButtons) {
    const b = document.createElement('button'); b.className = 'btn'; b.textContent = label; b.title = title;
    b.addEventListener('click', fn);
    if (label === 'On screen Keyboard') {
      b.classList.add('ext-toggle-button');
      b.setAttribute('aria-pressed', 'false');
      onScreenKeyboardButton = b;
      if (deviceScreenshotButton?.parentElement) {
        deviceScreenshotButton.after(b);
      } else {
        report('Could not find the Device panel to place the keyboard control.');
        row.prepend(b);
      }
    } else {
      row.appendChild(b);
    }
  }
  for (const [label, s] of [['Zoom +', 1.8], ['Zoom −', 0.5]]) {
    const b = document.createElement('button'); b.className = 'btn'; b.textContent = label;
    b.title = 'Two-finger pinch at screen centre (or Ctrl + mouse wheel over the screen)';
    b.addEventListener('click', () => pinch(0.5, 0.5, s)); row.appendChild(b);
  }

  const moreBtn = document.createElement('button');
  moreBtn.className = 'btn'; moreBtn.textContent = 'More'; moreBtn.id = 'ext-more-btn';
  moreBtn.addEventListener('click', toggleMorePanels);
  row.appendChild(moreBtn);
  const shareButton = document.createElement('button');
  shareButton.className = 'btn'; shareButton.addEventListener('click', toggleLanShare);
  shareButton.id = 'ext-share-ip';
  if (!sharedViewer) row.appendChild(shareButton);
  const shareAddress = document.createElement('span');
  shareAddress.id = 'ext-share-address';
  shareAddress.setAttribute('aria-live', 'polite');
  if (!sharedViewer) document.getElementById('topbar')?.appendChild(shareAddress);
  const shareDialog = document.createElement('dialog');
  shareDialog.id = 'ext-share-dialog';
  shareDialog.setAttribute('aria-labelledby', 'ext-share-title');
  shareDialog.innerHTML = '<section id="ext-share-card">' +
    '<h2 id="ext-share-title">Sharing is running</h2>' +
    '<p id="ext-share-description">Use this IP address and port on another device:</p>' +
    '<p id="ext-share-address-line"></p>' +
    '<label id="ext-share-dialog-public-label"><input id="ext-share-dialog-public" type="checkbox">' +
    'Allow Public (unsafe)</label>' +
    '<label id="ext-share-dialog-wda-label" title="Allows a lower-rate video fallback when Automation is already running; it will not start Automation.">' +
    '<input id="ext-share-dialog-wda" type="checkbox">WDA Video support</label>' +
    '<label id="ext-share-dialog-airplay-label"><input id="ext-share-dialog-airplay" type="checkbox">' +
    'Allow H.264 (Airplay)</label><p id="ext-share-dialog-airplay-name"></p>' +
    '<label id="ext-share-link-label" for="ext-share-link">Access link (includes the temporary access token)</label>' +
    '<input id="ext-share-link" type="text" readonly>' +
    '<div id="ext-share-actions"><button class="btn" id="ext-share-apply" type="button">Apply</button>' +
    '<button class="btn" id="ext-share-copy" type="button">Copy link</button>' +
    '<button class="btn" id="ext-share-close" type="button">Close</button></div>' +
    '<p id="ext-share-copy-status" role="status" aria-live="polite"></p></section>';
  document.body.appendChild(shareDialog);
  let sharePopup = null, sharePopupCloseHandler = null;
  const shareDialogAddress = shareDialog.querySelector('#ext-share-address-line');
  const shareDialogDescription = shareDialog.querySelector('#ext-share-description');
  const shareDialogPublicInput = shareDialog.querySelector('#ext-share-dialog-public');
  const shareDialogPublicLabel = shareDialog.querySelector('#ext-share-dialog-public-label');
  const shareDialogWdaInput = shareDialog.querySelector('#ext-share-dialog-wda');
  const shareDialogWdaLabel = shareDialog.querySelector('#ext-share-dialog-wda-label');
  const shareDialogAirplayInput = shareDialog.querySelector('#ext-share-dialog-airplay');
  const shareDialogAirplayLabel = shareDialog.querySelector('#ext-share-dialog-airplay-label');
  const shareDialogAirplayName = shareDialog.querySelector('#ext-share-dialog-airplay-name');
  const shareApplyButton = shareDialog.querySelector('#ext-share-apply');
  const shareLinkLabel = shareDialog.querySelector('#ext-share-link-label');
  const shareLinkInput = shareDialog.querySelector('#ext-share-link');
  const shareCopyStatus = shareDialog.querySelector('#ext-share-copy-status');
  shareDialog.querySelector('#ext-share-copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(shareLinkInput.value);
      shareCopyStatus.textContent = 'Access link copied.';
    } catch (e) {
      shareLinkInput.focus(); shareLinkInput.select();
      shareCopyStatus.textContent = 'The access link is selected. Copy it manually.';
    }
  });
  shareDialog.querySelector('#ext-share-close').addEventListener('click', () => {
    shareDialog.close();
    if (sharePopup) restoreSharePopup(true);
  });
  shareDialogPublicInput.addEventListener('change', () => {
    shareDialogPublicLabel.classList.toggle('public-on', shareDialogPublicInput.checked);
    refreshShareApplyButton();
  });
  shareDialogWdaInput.addEventListener('change', () => {
    shareDialogWdaLabel.classList.toggle('wda-on', shareDialogWdaInput.checked);
    refreshShareApplyButton();
  });
  shareDialogAirplayInput.addEventListener('change', () => {
    shareDialogAirplayLabel.classList.toggle('airplay-on', shareDialogAirplayInput.checked);
    refreshShareApplyButton();
  });
  shareApplyButton.addEventListener('click', applyShareAccessMode);
  shareDialog.addEventListener('close', () => {
    if (sharePopup) restoreSharePopup(true);
  });
  function restoreSharePopup(closePopup) {
    const popup = sharePopup;
    if (!popup) return;
    sharePopup = null;
    if (sharePopupCloseHandler) popup.removeEventListener('beforeunload', sharePopupCloseHandler);
    sharePopupCloseHandler = null;
    document.body.appendChild(shareDialog);
    if (closePopup && !popup.closed) popup.close();
  }
  function handleSharePopupUnload(popup) {
    if (sharePopup !== popup) return;
    if (shareDialog.open) shareDialog.close();
    restoreSharePopup(false);
  }
  function openSharePopup() {
    if (sharePopup && !sharePopup.closed) {
      sharePopup.focus();
      return true;
    }
    if (sharePopup) restoreSharePopup(false);
    const popup = window.open('about:blank', 'idesktop-share-info',
      'popup=yes,width=560,height=360,resizable=yes');
    if (!popup) return null;
    sharePopup = popup;
    try {
      const popupDocument = popup.document;
      popupDocument.open();
      popupDocument.write('<!doctype html><html><head><meta charset="utf-8"><title>iDesktop sharing</title></head><body></body></html>');
      popupDocument.close();
      popupDocument.documentElement.style.height = '100%';
      popupDocument.body.style.cssText = 'margin:0;min-height:100vh;background:#090b10;color:#f4f6fb;font:14px system-ui,sans-serif';
      for (const resource of document.head.querySelectorAll('style,link[rel="stylesheet"]')) {
        const copy = resource.cloneNode(true);
        if (copy.tagName === 'LINK') copy.href = resource.href;
        popupDocument.head.appendChild(copy);
      }
      popupDocument.body.appendChild(shareDialog);
    } catch (error) {
      report('Could not initialize the sharing information window: ' + error);
      sharePopup = null;
      document.body.appendChild(shareDialog);
      popup.close();
      return false;
    }
    sharePopupCloseHandler = () => handleSharePopupUnload(popup);
    popup.addEventListener('beforeunload', sharePopupCloseHandler, {once:true});
    return true;
  }
  function panelIsOpen(side) {
    return !document.getElementById(side + '-tray')?.classList.contains('collapsed');
  }
  function refreshMoreButton() {
    const narrow = window.matchMedia('(max-width: 900px)').matches;
    const expanded = narrow
      ? document.body.classList.contains('ext-more')
      : panelIsOpen('left') && panelIsOpen('right');
    moreBtn.textContent = expanded ? 'Less' : 'More';
    moreBtn.title = expanded ? 'Hide the full panels' :
      'Show all panels (rotate, screenshot, sound, clipboard, accessibility)';
    moreBtn.setAttribute('aria-expanded', String(expanded));
  }
  function toggleMorePanels() {
    const narrow = window.matchMedia('(max-width: 900px)').matches;
    const expanded = narrow
      ? !document.body.classList.contains('ext-more')
      : !(panelIsOpen('left') && panelIsOpen('right'));
    document.body.classList.toggle('ext-more', expanded);
    if (!narrow) {
      for (const side of ['left', 'right']) {
        const tray = document.getElementById(side + '-tray');
        if (tray) tray.classList.toggle('collapsed', !expanded);
        store('tray-' + side, expanded ? 'open' : 'collapsed');
      }
    } else if (expanded) {
      for (const side of ['left', 'right']) {
        const tray = document.getElementById(side + '-tray');
        if (tray) tray.classList.remove('collapsed');
        store('tray-' + side, 'open');
      }
    }
    refreshMoreButton();
    window.fitCanvasToViewport();
  }
  document.querySelectorAll('.tray-toggle').forEach((button) =>
    button.addEventListener('click', refreshMoreButton));
  window.addEventListener('resize', refreshMoreButton);
  setTimeout(refreshMoreButton, 0);

  // Big Screen mode (button / Ctrl+B; Esc or the button again to leave).
  let hadFrame = null;
  const bigBtn = document.createElement('button'); bigBtn.className = 'btn'; bigBtn.textContent = 'Big Screen';
  bigBtn.title = 'Fill the whole monitor (Ctrl+B). Esc to exit.';
  row.appendChild(bigBtn);
  let bigFloat = false;   // Big Screen inside the floating phone's (already screen-sized) window
  let bigToolbarHideTimer = 0;
  function activeFullscreenElement() {
    return document.fullscreenElement || document.webkitFullscreenElement ||
      document.webkitCurrentFullScreenElement || document.mozFullScreenElement ||
      document.msFullscreenElement || null;
  }
  function fullscreenFailure(action, error) {
    const detail = error && error.message ? error.message : String(error || 'fullscreen unavailable');
    report('Browser fullscreen ' + action + ' failed: ' + detail);
    toast('Browser fullscreen was blocked; Big Screen still fills the page. Use F11 if needed.');
  }
  function requestBrowserFullscreen() {
    const root = document.documentElement;
    const request = root.requestFullscreen || root.webkitRequestFullscreen ||
      root.webkitRequestFullScreen || root.mozRequestFullScreen || root.msRequestFullscreen;
    if (typeof request !== 'function') {
      toast('This browser cannot hide its controls; Big Screen will fill the page. Use F11 if available.');
      return;
    }
    try {
      const result = request.call(root);
      if (result && typeof result.catch === 'function')
        result.catch(error => fullscreenFailure('request', error));
    } catch (error) {
      fullscreenFailure('request', error);
    }
  }
  function exitBrowserFullscreen() {
    if (!activeFullscreenElement()) return;
    const exit = document.exitFullscreen || document.webkitExitFullscreen ||
      document.webkitCancelFullScreen || document.mozCancelFullScreen || document.msExitFullscreen;
    if (typeof exit !== 'function') return;
    try {
      const result = exit.call(document);
      if (result && typeof result.catch === 'function')
        result.catch(error => fullscreenFailure('exit', error));
    } catch (error) {
      fullscreenFailure('exit', error);
    }
  }
  function revealBigToolbar() {
    if (!document.body.classList.contains('ext-big')) return;
    document.body.classList.add('ext-show-row');
    clearTimeout(bigToolbarHideTimer);
    bigToolbarHideTimer = setTimeout(() => {
      document.body.classList.remove('ext-show-row');
      bigToolbarHideTimer = 0;
    }, 2500);
  }
  function trackBigToolbarPointer(event) {
    if (!document.body.classList.contains('ext-big')) return;
    if (event.pointerType === 'touch') {
      revealBigToolbar();
    } else if (event.clientY > window.innerHeight - 90) {
      revealBigToolbar();
    } else {
      clearTimeout(bigToolbarHideTimer);
      bigToolbarHideTimer = 0;
      document.body.classList.remove('ext-show-row');
    }
  }
  function setBig(on) {
    const body = document.body;
    if (compactPref()) {
      // Floating phone: browser fullscreen would knock Edge out of the native-frame mode the
      // window clip relies on, so grow the phone inside the maximized window instead.
      if (on === bigFloat) return;
      bigFloat = on;
      bigBtn.textContent = on ? 'Exit Big Screen' : 'Big Screen';
      if (on) toast('Big Screen - Esc to exit');
      setTimeout(() => { window.fitCanvasToViewport(); if (lastFrame) try { window.drawFrame(lastFrame); } catch (e) {} }, 0);
      return;
    }
    if (on === body.classList.contains('ext-big')) return;
    if (on) {
      hadFrame = body.classList.contains('frame-on');
      body.classList.remove('frame-on');
      body.classList.add('ext-big');
      requestBrowserFullscreen();
      toast('Big Screen - move or tap near the bottom edge for buttons, Esc to exit');
    } else {
      body.classList.remove('ext-big', 'ext-show-row');
      clearTimeout(bigToolbarHideTimer);
      bigToolbarHideTimer = 0;
      if (hadFrame) body.classList.add('frame-on');
      exitBrowserFullscreen();
    }
    bigBtn.textContent = on ? 'Exit Big Screen' : 'Big Screen';
    try { localStorage.setItem('ext-big', on ? '1' : '0'); } catch (e) {}
    setTimeout(() => { window.fitCanvasToViewport(); if (lastFrame) try { window.drawFrame(lastFrame); } catch (e) {} }, 60);
  }
  bigBtn.addEventListener('click', () => setBig(!document.body.classList.contains('ext-big')));
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'b') {
      e.preventDefault(); e.stopImmediatePropagation();
      setBig(!document.body.classList.contains('ext-big'));
    }
  }, true);
  // Desktop Mode: the closest an iPhone gets to an iPad on a monitor. Rotates the phone to
  // landscape (apps that support it fill the screen's width), drops Dynamic Type to extra-small
  // (much denser layouts), and goes Big Screen. Exiting restores the user's own text size.
  const deskBtn = document.createElement('button'); deskBtn.className = 'btn'; deskBtn.textContent = 'Desktop Mode';
  deskBtn.title = 'Landscape + extra-small text + full screen (Ctrl+D). Click again to restore.';
  row.appendChild(deskBtn);
  const store = (k, v) => { try { v === undefined ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} };
  const stored = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  function bindableKeyCode(code) {
    return typeof code === 'string' &&
      /^(Key[A-Z]|Digit[0-9]|Space|Arrow(Up|Down|Left|Right)|F([1-9]|1[0-2]))$/.test(code);
  }
  function keyCodeToHid(code) {
    if (/^Key[A-Z]$/.test(code)) return 4 + code.charCodeAt(3) - 65;
    if (/^Digit[1-9]$/.test(code)) return 29 + Number(code.slice(5));
    if (code === 'Digit0') return 39;
    if (code === 'Space') return 44;
    if (code === 'ArrowRight') return 79;
    if (code === 'ArrowLeft') return 80;
    if (code === 'ArrowDown') return 81;
    if (code === 'ArrowUp') return 82;
    if (/^F([1-9]|1[0-2])$/.test(code)) return 57 + Number(code.slice(1));
    return null;
  }
  function stickVector(keys) {
    const x = Number(keys.has('KeyD')) - Number(keys.has('KeyA'));
    const y = Number(keys.has('KeyS')) - Number(keys.has('KeyW'));
    const length = Math.hypot(x, y);
    return length > 1 ? [x / length, y / length] : [x, y];
  }
  function validKeymap(data) {
    if (!data || data.version !== 1 || !Array.isArray(data.taps) || data.taps.length > 32 ||
        (data.enabled !== undefined && typeof data.enabled !== 'boolean')) return null;
    const taps = [], ids = new Set(), codes = new Set();
    for (const item of data.taps) {
      const action = item?.action || 'tap', duration = item?.duration ?? (action === 'tap' ? 65 : 500);
      if (!item || typeof item.id !== 'string' || !item.id || item.id.length > 64 ||
          (item.code !== '' && !bindableKeyCode(item.code)) ||
          !Number.isFinite(item.x) || item.x < 0 || item.x > 1 ||
          !Number.isFinite(item.y) || item.y < 0 || item.y > 1 ||
          !['tap', 'hold', 'long', 'double', 'swipe'].includes(action) ||
          (item.enabled !== undefined && typeof item.enabled !== 'boolean') ||
          !Number.isInteger(duration) || duration < 50 || duration > 10000 ||
          (action === 'swipe' &&
            (!Number.isFinite(item.endX) || item.endX < 0 || item.endX > 1 ||
             !Number.isFinite(item.endY) || item.endY < 0 || item.endY > 1)) ||
          ids.has(item.id) || (item.code && codes.has(item.code))) return null;
      if (item.code && data.stick !== null && ['KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(item.code)) return null;
      ids.add(item.id);
      if (item.code) codes.add(item.code);
      taps.push({id: item.id, code: item.code, x: item.x, y: item.y,
                 action, enabled: item.enabled !== false, duration,
                 endX: action === 'swipe' ? item.endX : item.x,
                 endY: action === 'swipe' ? item.endY : item.y});
    }
    let stick = null;
    if (data.stick !== null) {
      const item = data.stick;
      if (!item || !Number.isFinite(item.x) || item.x < 0 || item.x > 1 ||
          !Number.isFinite(item.y) || item.y < 0 || item.y > 1) return null;
      stick = {x: item.x, y: item.y};
    }
    return {version: 1, enabled: data.enabled !== false, taps, stick};
  }
  const emptyKeymap = () => ({version: 1, enabled: true, taps: [], stick: null});
  let keymap = emptyKeymap();
  try {
    const saved = localStorage.getItem('ext-game-keymap-v1');
    if (saved !== null) {
      const parsed = validKeymap(JSON.parse(saved));
      if (!parsed) {
        report('Saved game key mappings have an unsupported or invalid format.');
        toast('Saved key mappings are invalid; they were left unchanged');
      } else keymap = parsed;
    }
  } catch (e) {
    report('Could not read saved game key mappings: ' + e);
    toast('Could not read saved key mappings');
  }
  const keyLayer = document.createElement('div');
  keyLayer.id = 'ext-km-preview-markers';
  const keyPanel = document.createElement('section');
  keyPanel.id = 'ext-km-modal';
  keyPanel.setAttribute('role', 'dialog');
  keyPanel.setAttribute('aria-modal', 'true');
  keyPanel.setAttribute('aria-hidden', 'true');
  keyPanel.setAttribute('aria-label', 'Game key mapping editor');
  keyPanel.innerHTML = '<header class="ext-km-header"><div class="ext-km-title">' +
    '<small>iDesktop / Controls</small><h1>Game key mapping</h1>' +
    '<p>Bind keyboard controls to points or gestures on the live screen.</p></div>' +
    '<button id="ext-km-close-top" class="ext-km-close" type="button" aria-label="Close key mapping">×</button></header>' +
    '<div class="ext-km-layout"><section class="ext-km-preview-card">' +
    '<div class="ext-km-card-heading"><strong>Live screen preview</strong><span>Click a target to select; drag to reposition</span></div>' +
    '<div id="ext-km-preview-wrap"><canvas id="ext-km-preview-canvas"></canvas><div id="ext-km-preview-markers"></div></div>' +
    '<div id="ext-km-preview-hint" class="ext-km-preview-hint">Add a mapping, then choose its screen target.</div>' +
    '</section><aside class="ext-km-sidebar"><div class="ext-km-toolbar">' +
    '<label class="ext-km-toggle"><input id="ext-km-enabled" type="checkbox"> Enable mappings</label>' +
    '<button class="ext-km-button primary" type="button" data-km="tap">Add mapping</button></div>' +
    '<div id="ext-km-list" class="ext-km-list" aria-label="Saved mappings"></div>' +
    '<div class="ext-km-toolbar"><button class="ext-km-button" type="button" data-km="stick">Place WASD stick</button>' +
    '<button class="ext-km-button" type="button" data-km="move">Set target</button>' +
    '<button class="ext-km-button" type="button" data-km="swipe-end">Set swipe end</button></div>' +
    '<div id="ext-km-editor" class="ext-km-editor" hidden><h2 id="ext-km-editor-title">Mapping settings</h2>' +
    '<label class="ext-km-field">Key<input id="ext-km-bind" readonly placeholder="Press Record key"></label>' +
    '<button id="ext-km-record" class="ext-km-button" type="button">Record key</button>' +
    '<label class="ext-km-field full">Action<select id="ext-km-action">' +
    '<option value="tap">Tap</option><option value="hold">Hold until key release</option>' +
    '<option value="long">Long press</option><option value="double">Double tap</option>' +
    '<option value="swipe">Swipe</option></select></label>' +
    '<label class="ext-km-field">Duration (ms)<input id="ext-km-duration" type="number" min="50" max="10000" step="50"></label>' +
    '<label class="ext-km-field">Target<input id="ext-km-coords" readonly></label>' +
    '<div class="ext-km-editor-actions"><button id="ext-km-save" class="ext-km-button primary" type="button">Save mapping</button>' +
    '<button id="ext-km-delete" class="ext-km-button danger" type="button">Delete</button>' +
    '<button id="ext-km-cancel" class="ext-km-button" type="button">Cancel</button></div>' +
    '<span id="ext-km-status" role="status" aria-live="polite"></span></div></aside></div>' +
    '<footer class="ext-km-footer"><span>Layouts save on this PC. Native touch supports one finger at a time.</span>' +
    '<button class="ext-km-button primary" type="button" data-km="close">Done</button></footer>';
  document.body.appendChild(keyPanel);
  const previewWrap = keyPanel.querySelector('#ext-km-preview-wrap');
  const previewCanvas = keyPanel.querySelector('#ext-km-preview-canvas');
  const keyList = keyPanel.querySelector('#ext-km-list');
  const editor = keyPanel.querySelector('#ext-km-editor');
  const keyStatus = keyPanel.querySelector('#ext-km-status');
  const bindInput = keyPanel.querySelector('#ext-km-bind');
  const actionInput = keyPanel.querySelector('#ext-km-action');
  const durationInput = keyPanel.querySelector('#ext-km-duration');
  const coordInput = keyPanel.querySelector('#ext-km-coords');
  const previewHint = keyPanel.querySelector('#ext-km-preview-hint');
  previewWrap.appendChild(keyLayer);
  const keymapButton = document.createElement('button');
  keymapButton.className = 'btn';
  keymapButton.type = 'button';
  keymapButton.textContent = 'Key Mapping';
  keymapButton.setAttribute('aria-pressed', 'false');
  row.appendChild(keymapButton);
  let keymapMode = false, placement = null, selectedTarget = null, bindTarget = null, draftTarget = null;
  let joyKeys = new Set(), virtualTouch = null, actionBusy = false, recordingKey = false;
  let tapQueue = Promise.resolve(), keymapDragging = null, longPressTimers = new Map(), heldMappedKeys = new Set();
  const keyLabel = (code) => code ? code.replace(/^Key/, '').replace(/^Digit/, '') : '?';
  function saveKeymap() {
    try {
      const validated = validKeymap(keymap);
      if (!validated) {
        report('Refused to save invalid game key mappings.');
        toast('Invalid key mapping; it was not saved');
        return false;
      }
      localStorage.setItem('ext-game-keymap-v1', JSON.stringify(validated));
      return true;
    } catch (e) {
      report('Could not save game key mappings: ' + e);
      toast('Could not save key mappings');
      return false;
    }
  }
  function screenPoint(x, y) {
    const rect = canvas.getBoundingClientRect();
    return touchCoords({clientX: rect.left + x * rect.width, clientY: rect.top + y * rect.height});
  }
  function positionKeymap() {
    if (!keymapMode) return;
    const source = window.__extKeymapPreviewSource?.() || canvas;
    const sourceW = source === canvas ? (canvas.width || canvas.clientWidth) : (source.naturalWidth || canvas.width);
    const sourceH = source === canvas ? (canvas.height || canvas.clientHeight) : (source.naturalHeight || canvas.height);
    const wrap = previewWrap.getBoundingClientRect();
    if (!sourceW || !sourceH || !wrap.width || !wrap.height) return;
    const scale = Math.min((wrap.width - 24) / sourceW, (wrap.height - 24) / sourceH);
    const width = Math.max(1, Math.floor(sourceW * scale)), height = Math.max(1, Math.floor(sourceH * scale));
    if (previewCanvas.width !== sourceW || previewCanvas.height !== sourceH) {
      previewCanvas.width = sourceW; previewCanvas.height = sourceH;
    }
    Object.assign(previewCanvas.style, {width: width + 'px', height: height + 'px',
      left: Math.round((wrap.width - width) / 2) + 'px', top: Math.round((wrap.height - height) / 2) + 'px'});
    Object.assign(keyLayer.style, {left: previewCanvas.style.left, top: previewCanvas.style.top,
      width: width + 'px', height: height + 'px'});
    drawKeymapPreview(source);
    for (const target of keyLayer.children) positionTarget(target);
    for (const path of keyLayer.querySelectorAll('.ext-km-path')) {
      const item = keymap.taps.find((entry) => entry.id === path.dataset.id);
      if (!item) continue;
      const dx = (item.endX - item.x) * width, dy = (item.endY - item.y) * height;
      Object.assign(path.style, {left: (item.x * 100) + '%', top: (item.y * 100) + '%',
        width: Math.hypot(dx, dy) + 'px', transform: 'rotate(' + Math.atan2(dy, dx) + 'rad)'});
    }
  }
  function drawKeymapPreview(source) {
    if (!keymapMode || !previewCanvas.width || !previewCanvas.height) return;
    const context = previewCanvas.getContext('2d');
    context.drawImage(source, 0, 0, previewCanvas.width, previewCanvas.height);
  }
  function positionTarget(target) {
    const {x, y} = target.dataset.part === 'end'
      ? keymap.taps.find((entry) => entry.id === target.dataset.id) || {}
      : target.dataset.type === 'stick'
        ? keymap.stick || {}
        : keymap.taps.find((entry) => entry.id === target.dataset.id) || {};
    if (x === undefined || y === undefined) return;
    const item = target.dataset.part === 'end'
      ? keymap.taps.find((entry) => entry.id === target.dataset.id)
      : target.dataset.type === 'stick' ? keymap.stick : keymap.taps.find((entry) => entry.id === target.dataset.id);
    const px = target.dataset.part === 'end' ? item.endX : x;
    const py = target.dataset.part === 'end' ? item.endY : y;
    target.style.left = (px * 100) + '%'; target.style.top = (py * 100) + '%';
  }
  function setKeymapStatus(text) { keyStatus.textContent = text; }
  function selectedMapping() {
    return selectedTarget?.type === 'tap' ? keymap.taps.find((tap) => tap.id === selectedTarget.id) : null;
  }
  function selectKeyTarget(type, id, redraw = true) {
    selectedTarget = {type, id};
    if (redraw) renderKeymapTargets();
    else {
      for (const target of keyLayer.children)
        target.classList.toggle('selected', target.dataset.type === type && target.dataset.id === id);
      renderMappingList(); renderMappingEditor();
    }
  }
  function addKeyTarget(type, point) {
    const x = Math.max(0, Math.min(1, point.x)), y = Math.max(0, Math.min(1, point.y));
    if (type === 'tap') {
      if (keymap.taps.length >= 32) { setKeymapStatus('Limit reached (32 tap targets).'); return; }
      const id = 'tap-' + Math.random().toString(36).slice(2, 10);
      keymap.taps.push({id, code: '', x, y, action: 'tap', enabled: true, duration: 65, endX: x, endY: y});
      selectKeyTarget('tap', id);
      draftTarget = id;
      bindTarget = id;
      setKeymapStatus('Record a key and save this mapping.');
    } else {
      stopStick();
      keymap.stick = {x, y};
      selectKeyTarget('stick', 'stick');
      bindTarget = null;
      setKeymapStatus('WASD stick placed.');
      saveKeymap();
    }
    placement = null;
    renderKeymapTargets();
  }
  function editorPointerEvents(target, type, id, item, part = 'start') {
    target.addEventListener('pointerdown', (e) => {
      if (!keymapMode) return;
      e.preventDefault(); e.stopPropagation();
      selectKeyTarget(type, id, false);
      keymapDragging = {target, item, type, part, moved: false, startX: e.clientX, startY: e.clientY};
      target.setPointerCapture(e.pointerId);
    });
    target.addEventListener('pointermove', (e) => {
      if (!keymapDragging || keymapDragging.target !== target) return;
      const rect = previewCanvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      if (Math.hypot(e.clientX - keymapDragging.startX, e.clientY - keymapDragging.startY) > 3)
        keymapDragging.moved = true;
      if (!keymapDragging.moved) return;
      const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const y = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      if (part === 'end') { item.endX = x; item.endY = y; }
      else { item.x = x; item.y = y; }
      positionKeymap();
      coordInput.value = mappingCoordinates(item);
    });
    target.addEventListener('pointerup', (e) => {
      if (!keymapDragging || keymapDragging.target !== target) return;
      const moved = keymapDragging.moved; keymapDragging = null;
      e.preventDefault(); e.stopPropagation();
      if (moved) { saveKeymap(); renderKeymapTargets(); }
    });
  }
  function mappingCoordinates(item) {
    return Math.round(item.x * 100) + '%, ' + Math.round(item.y * 100) + '%';
  }
  function renderMappingList() {
    keyList.replaceChildren();
    if (!keymap.taps.length && !keymap.stick) {
      const empty = document.createElement('div');
      empty.className = 'ext-km-empty'; empty.textContent = 'No mappings yet. Add one to get started.';
      keyList.appendChild(empty);
      return;
    }
    for (const item of keymap.taps) {
      const row = document.createElement('div');
      row.className = 'ext-km-row' + (selectedTarget?.type === 'tap' && selectedTarget.id === item.id ? ' selected' : '');
      const key = document.createElement('span');
      key.className = 'ext-km-key'; key.textContent = keyLabel(item.code);
      const select = document.createElement('button');
      select.type = 'button'; select.className = 'ext-km-row-label';
      select.innerHTML = '<strong></strong><small></small>';
      select.querySelector('strong').textContent = item.action === 'long' ? 'Long press' :
        item.action === 'double' ? 'Double tap' : item.action === 'hold' ? 'Hold' :
        item.action === 'swipe' ? 'Swipe' : 'Tap';
      select.querySelector('small').textContent = mappingCoordinates(item);
      select.addEventListener('click', () => selectKeyTarget('tap', item.id));
      const enabled = document.createElement('input');
      enabled.type = 'checkbox'; enabled.checked = item.enabled; enabled.setAttribute('aria-label', 'Enable ' + keyLabel(item.code));
      enabled.addEventListener('click', (e) => e.stopPropagation());
      enabled.addEventListener('change', () => {
        item.enabled = enabled.checked;
        if (!item.enabled && virtualTouch?.kind === 'mapping' && virtualTouch.id === item.id)
          releaseMappedAction(item);
        saveKeymap(); renderKeymapTargets();
      });
      const remove = document.createElement('button');
      remove.type = 'button'; remove.className = 'ext-km-row-action'; remove.textContent = 'Remove';
      remove.addEventListener('click', () => removeMapping(item.id));
      row.append(key, select, enabled, remove); keyList.appendChild(row);
    }
    if (keymap.stick) {
      const row = document.createElement('div');
      row.className = 'ext-km-row' + (selectedTarget?.type === 'stick' ? ' selected' : '');
      const key = document.createElement('span');
      key.className = 'ext-km-key'; key.textContent = 'WASD';
      const select = document.createElement('button');
      select.type = 'button'; select.className = 'ext-km-row-label';
      select.innerHTML = '<strong>Joystick</strong><small></small>';
      select.querySelector('small').textContent = mappingCoordinates(keymap.stick);
      select.addEventListener('click', () => selectKeyTarget('stick', 'stick'));
      const spacer = document.createElement('span');
      const remove = document.createElement('button');
      remove.type = 'button'; remove.className = 'ext-km-row-action'; remove.textContent = 'Remove';
      remove.addEventListener('click', () => removeMapping('stick'));
      row.append(key, select, spacer, remove); keyList.appendChild(row);
    }
  }
  function removeMapping(id) {
    if (id === 'stick') { stopStick(); keymap.stick = null; }
    else {
      const item = keymap.taps.find((entry) => entry.id === id);
      if (item) {
        const timer = longPressTimers.get(item.id);
        if (timer) { clearTimeout(timer); longPressTimers.delete(item.id); }
        heldMappedKeys.delete(item.code);
        if (virtualTouch?.kind === 'mapping' && virtualTouch.id === id)
          enqueueMappingAction(async () => { actionBusy = true; await releaseVirtualTouch(); actionBusy = false; });
      }
      keymap.taps = keymap.taps.filter((item) => item.id !== id);
    }
    if (selectedTarget?.id === id || (id === 'stick' && selectedTarget?.type === 'stick')) selectedTarget = null;
    if (draftTarget === id) draftTarget = null;
    bindTarget = null; saveKeymap(); renderKeymapTargets();
  }
  function renderMappingEditor() {
    const item = selectedMapping();
    editor.hidden = !item;
    if (!item) return;
    keyPanel.querySelector('#ext-km-editor-title').textContent = draftTarget === item.id ? 'New mapping' : 'Mapping settings';
    bindInput.value = keyLabel(item.code);
    actionInput.value = item.action;
    durationInput.value = String(item.duration);
    durationInput.closest('label').hidden = item.action === 'hold';
    coordInput.value = mappingCoordinates(item);
    keyPanel.querySelector('#ext-km-record').textContent = recordingKey ? 'Press a key...' : 'Record key';
    keyPanel.querySelector('[data-km="swipe-end"]').hidden = item.action !== 'swipe';
    keyPanel.querySelector('[data-km="move"]').textContent = 'Set target';
    keyPanel.querySelector('#ext-km-delete').textContent = draftTarget === item.id ? 'Cancel' : 'Delete';
  }
  function renderKeymapTargets() {
    keyLayer.replaceChildren();
    for (const tap of keymap.taps) {
      const target = document.createElement('button');
      target.type = 'button'; target.className = 'ext-km-marker' +
        (selectedTarget?.type === 'tap' && selectedTarget.id === tap.id ? ' selected' : '');
      target.textContent = keyLabel(tap.code);
      target.setAttribute('aria-label', keyLabel(tap.code) + ' ' + tap.action + ' target');
      target.dataset.type = 'tap'; target.dataset.id = tap.id; target.dataset.part = 'start';
      editorPointerEvents(target, 'tap', tap.id, tap);
      keyLayer.appendChild(target);
      if (tap.action === 'swipe') {
        const path = document.createElement('div');
        path.className = 'ext-km-path'; path.dataset.id = tap.id; keyLayer.appendChild(path);
        const end = document.createElement('button');
        end.type = 'button'; end.className = 'ext-km-marker end';
        end.textContent = 'END'; end.dataset.type = 'tap'; end.dataset.id = tap.id; end.dataset.part = 'end';
        end.setAttribute('aria-label', 'Swipe end point');
        editorPointerEvents(end, 'tap', tap.id, tap, 'end'); keyLayer.appendChild(end);
      }
    }
    if (keymap.stick) {
      const target = document.createElement('button');
      target.type = 'button'; target.className = 'ext-km-marker' +
        (selectedTarget?.type === 'stick' ? ' selected' : '');
      target.textContent = 'WASD';
      target.setAttribute('aria-label', 'WASD joystick target');
      target.dataset.type = 'stick'; target.dataset.id = 'stick';
      editorPointerEvents(target, 'stick', 'stick', keymap.stick);
      keyLayer.appendChild(target);
    }
    for (const path of keyLayer.querySelectorAll('.ext-km-path')) {
      const item = keymap.taps.find((entry) => entry.id === path.dataset.id);
      if (!item) continue;
      const width = previewCanvas.clientWidth, height = previewCanvas.clientHeight;
      const dx = (item.endX - item.x) * width, dy = (item.endY - item.y) * height;
      Object.assign(path.style, {left: (item.x * 100) + '%', top: (item.y * 100) + '%',
        width: Math.hypot(dx, dy) + 'px', transform: 'rotate(' + Math.atan2(dy, dx) + 'rad)'});
    }
    renderMappingList();
    renderMappingEditor();
    positionKeymap();
  }
  let keymapPopup = null, keymapPopupCloseHandler = null;
  function restoreKeymapPopup(closePopup) {
    const popup = keymapPopup;
    if (!popup) return;
    keymapPopup = null;
    if (keymapPopupCloseHandler) popup.removeEventListener('beforeunload', keymapPopupCloseHandler);
    keymapPopupCloseHandler = null;
    popup.removeEventListener('keydown', handleKeymapKeydown, true);
    popup.removeEventListener('resize', positionKeymap);
    window.addEventListener('keydown', handleKeymapKeydown, true);
    window.addEventListener('resize', positionKeymap);
    document.body.appendChild(keyPanel);
    if (closePopup && !popup.closed) popup.close();
  }
  function handleKeymapPopupUnload(popup) {
    if (keymapPopup !== popup) return;
    restoreKeymapPopup(false);
    if (keymapMode) setKeymapMode(false);
  }
  function openKeymapPopup() {
    if (keymapPopup && !keymapPopup.closed) {
      keymapPopup.focus();
      return true;
    }
    if (keymapPopup) restoreKeymapPopup(false);
    const popup = window.open('about:blank', 'idevice-game-keymap',
      'popup=yes,width=1280,height=850,resizable=yes');
    if (!popup) return null;
    keymapPopup = popup;
    try {
      const popupDocument = popup.document;
      popupDocument.open();
      popupDocument.write('<!doctype html><html><head><meta charset="utf-8"><title>Game key mapping</title></head><body></body></html>');
      popupDocument.close();
      popupDocument.documentElement.style.height = '100%';
      popupDocument.body.style.cssText = 'margin:0;min-height:100vh;background:#090b10;overflow:hidden';
      for (const style of document.head.querySelectorAll('style'))
        popupDocument.head.appendChild(style.cloneNode(true));
      popupDocument.body.appendChild(keyPanel);
    } catch (error) {
      report('Could not initialize game key mapping window: ' + error);
      keymapPopup = null;
      document.body.appendChild(keyPanel);
      popup.close();
      return false;
    }
    keymapPopupCloseHandler = () => handleKeymapPopupUnload(popup);
    popup.addEventListener('beforeunload', keymapPopupCloseHandler, {once:true});
    window.removeEventListener('keydown', handleKeymapKeydown, true);
    popup.addEventListener('keydown', handleKeymapKeydown, true);
    window.removeEventListener('resize', positionKeymap);
    popup.addEventListener('resize', positionKeymap);
    return true;
  }
  function setKeymapMode(on) {
    const next = !!on;
    if (next && !keymapMode && compactPref()) {
      const popupResult = openKeymapPopup();
      if (popupResult !== true) {
        toast(popupResult === null
          ? 'Allow pop-up windows to open Game Key Mapping'
          : 'Could not initialize the Game Key Mapping window');
        return;
      }
    }
    if (next === keymapMode) {
      if (next) keymapPopup?.focus();
      return;
    }
    keymapMode = next;
    if (keymapMode) {
      joyKeys.clear(); releaseAllMappingTouches();
      keyPanel.classList.add('open');
      keyPanel.setAttribute('aria-hidden', 'false');
      document.body.classList.add('ext-keymap-open');
      selectedTarget = null; draftTarget = null; bindTarget = null;
      renderKeymapTargets();
      requestAnimationFrame(positionKeymap);
      keyPanel.querySelector('#ext-km-close-top').focus();
    } else {
      keyPanel.classList.remove('open');
      keyPanel.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('ext-keymap-open');
      placement = null; recordingKey = false; bindTarget = null;
      restoreKeymapPopup(true);
      canvas.focus({preventScroll: true});
    }
    keymapButton.setAttribute('aria-pressed', String(keymapMode));
    keymapButton.textContent = keymapMode ? 'Close Key Mapping' : 'Key Mapping';
    placement = null;
    if (keymapMode) positionKeymap();
    if (keymapMode && compactPref() && menuOpen) setMenu(false);
    refreshLabels();
  }
  keymapButton.addEventListener('click', () => setKeymapMode(!keymapMode));
  keyPanel.addEventListener('click', (e) => {
    const action = e.target.closest('button')?.dataset.km;
    if (action === 'close') setKeymapMode(false);
    else if (action === 'tap') { placement = 'tap'; previewHint.textContent = 'Click the phone preview to place a mapping target.'; }
    else if (action === 'stick') { placement = 'stick'; previewHint.textContent = 'Click the preview to place or move the WASD stick.'; }
    else if (action === 'move' && selectedTarget) {
      placement = selectedTarget.type === 'stick' ? 'stick' : 'move';
      previewHint.textContent = 'Click the preview to set the selected target position.';
    } else if (action === 'swipe-end' && selectedMapping()?.action === 'swipe') {
      placement = 'swipe-end'; previewHint.textContent = 'Click the preview to choose the swipe end point.';
    }
  });
  keyPanel.querySelector('#ext-km-close-top').addEventListener('click', () => setKeymapMode(false));
  keyPanel.querySelector('#ext-km-enabled').checked = keymap.enabled;
  keyPanel.querySelector('#ext-km-enabled').addEventListener('change', (e) => {
    keymap.enabled = e.target.checked;
    if (!keymap.enabled) { joyKeys.clear(); releaseAllMappingTouches(); }
    saveKeymap(); renderKeymapTargets();
  });
  keyPanel.querySelector('#ext-km-record').addEventListener('click', () => {
    if (!selectedMapping()) return;
    bindTarget = selectedMapping().id; recordingKey = true;
    setKeymapStatus('Press an unmodified key to bind it. Esc cancels.');
    renderMappingEditor();
  });
  keyPanel.querySelector('#ext-km-save').addEventListener('click', () => {
    const item = selectedMapping();
    if (!item) return;
    if (!item.code) { setKeymapStatus('Record a key before saving this mapping.'); return; }
    if (saveKeymap()) {
      draftTarget = null; bindTarget = null;
      setKeymapStatus('Mapping saved.');
    }
    renderKeymapTargets();
  });
  keyPanel.querySelector('#ext-km-delete').addEventListener('click', () => {
    if (selectedTarget?.type === 'tap') removeMapping(selectedTarget.id);
  });
  keyPanel.querySelector('#ext-km-cancel').addEventListener('click', () => {
    if (draftTarget) removeMapping(draftTarget);
    else { selectedTarget = null; bindTarget = null; recordingKey = false; renderKeymapTargets(); }
  });
  actionInput.addEventListener('change', () => {
    const item = selectedMapping();
    if (!item) return;
    const previousAction = item.action;
    item.action = actionInput.value;
    const timedTap = item.action === 'tap' || item.action === 'double';
    item.duration = timedTap ? 65 :
      (previousAction === 'tap' || previousAction === 'double' ? 500 : item.duration);
    item.endX = item.endX ?? item.x; item.endY = item.endY ?? item.y;
    renderKeymapTargets();
  });
  durationInput.addEventListener('change', () => {
    const item = selectedMapping(), value = Number(durationInput.value);
    if (!item) return;
    if (!Number.isInteger(value) || value < 50 || value > 10000) {
      setKeymapStatus('Duration must be between 50 and 10000 milliseconds.');
      durationInput.value = String(item.duration);
      return;
    }
    item.duration = value; renderKeymapTargets();
  });
  function handleKeymapKeydown(e) {
    if (!keymapMode) return;
    if (e.key === 'Escape') {
      e.preventDefault(); e.stopImmediatePropagation();
      if (recordingKey) { recordingKey = false; bindTarget = null; renderMappingEditor(); }
      else setKeymapMode(false);
      return;
    }
    if (recordingKey) {
      e.preventDefault(); e.stopImmediatePropagation();
      if (e.ctrlKey || e.shiftKey || e.altKey || e.metaKey || !bindableKeyCode(e.code)) {
        setKeymapStatus('Use an unmodified letter, number, arrow, Space, or F1-F12 key.');
        return;
      }
      const item = keymap.taps.find((tap) => tap.id === bindTarget);
      if (!item) return;
      if (keymap.taps.some((tap) => tap.id !== item.id && tap.code === e.code) ||
          (keymap.stick && ['KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(e.code))) {
        setKeymapStatus('That key is already assigned to another control.');
        return;
      }
      item.code = e.code; recordingKey = false;
      bindInput.value = keyLabel(e.code);
      setKeymapStatus('Key recorded. Save this mapping to keep it.');
      renderKeymapTargets();
      return;
    }
    if (e.key === 'Tab') {
      const focusable = [...keyPanel.querySelectorAll('button:not([disabled]):not([hidden]), input:not([disabled]):not([hidden]), select:not([disabled]):not([hidden])')]
        .filter((element) => element.offsetParent !== null);
      const first = focusable[0], last = focusable[focusable.length - 1];
      const activeElement = keyPanel.ownerDocument.activeElement;
      if (e.shiftKey && (activeElement === first || !keyPanel.contains(activeElement))) {
        e.preventDefault(); last?.focus();
      } else if (!e.shiftKey && (activeElement === last || !keyPanel.contains(activeElement))) {
        e.preventDefault(); first?.focus();
      }
      return;
    }
    if (e.key === '?' || e.ctrlKey || e.altKey || e.metaKey) {
      e.preventDefault(); e.stopImmediatePropagation();
    }
  }
  window.addEventListener('keydown', handleKeymapKeydown, true);
  previewCanvas.addEventListener('pointerdown', (e) => {
    if (!keymapMode || !placement || e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    const rect = previewCanvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const point = {x: (e.clientX - rect.left) / rect.width, y: (e.clientY - rect.top) / rect.height};
    if (placement === 'tap' || placement === 'stick') addKeyTarget(placement, point);
    else if (placement === 'move') {
      const item = selectedMapping();
      if (item) { item.x = point.x; item.y = point.y; saveKeymap(); renderKeymapTargets(); }
    } else if (placement === 'swipe-end') {
      const item = selectedMapping();
      if (item) { item.endX = point.x; item.endY = point.y; saveKeymap(); renderKeymapTargets(); }
    }
    placement = null;
    previewHint.textContent = 'Click a target to select it, or drag it to reposition.';
  });
  keyPanel.addEventListener('change', (e) => {
    if (e.target === actionInput || e.target === durationInput) saveKeymap();
  });
  renderKeymapTargets();
  window.addEventListener('resize', positionKeymap);
  setInterval(() => { if (keymapMode) positionKeymap(); }, 250);
  window.addEventListener('keydown', (e) => {
    if (!keymapMode && keymap.enabled && document.activeElement === canvas &&
        !e.ctrlKey && !e.shiftKey && !e.altKey && !e.metaKey) {
      const mapping = keymap.taps.find((item) => item.enabled && item.code === e.code && item.code);
      if (mapping) {
        e.preventDefault(); e.stopImmediatePropagation();
        if (!e.repeat) startMappedAction(mapping);
        return;
      }
      if (keymap.stick && ['KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(e.code)) {
        e.preventDefault(); e.stopImmediatePropagation();
        if (!e.repeat) { joyKeys.add(e.code); updateStick(); }
      }
    }
  }, true);
  window.addEventListener('keyup', (e) => {
    const mapping = keymap.taps.find((item) => item.code === e.code && item.code);
    const activeMapping = keymap.enabled && mapping?.enabled;
    const stickKey = keymap.enabled && keymap.stick && ['KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(e.code);
    if (activeMapping || heldMappedKeys.has(e.code) || stickKey) {
      e.preventDefault(); e.stopImmediatePropagation();
      joyKeys.delete(e.code);
      if (mapping && (activeMapping || heldMappedKeys.has(e.code))) releaseMappedAction(mapping);
      updateStick();
    }
  }, true);
  window.addEventListener('blur', () => { joyKeys.clear(); releaseAllMappingTouches(); });
  window.addEventListener('keydown', (e) => { if (e.ctrlKey || e.shiftKey || e.altKey || e.metaKey) keyModifiers = true; }, true);
  window.addEventListener('keyup', (e) => { keyModifiers = !!(e.ctrlKey || e.shiftKey || e.altKey || e.metaKey); }, true);
  let keyModifiers = false;
  const originalPostJson = window.postJson;
  window.postJson = function (path, payload) {
    if (path === '/key' && payload && Array.isArray(payload.usages)) {
      const blocked = new Set();
      if (keymapMode) for (const usage of payload.usages) blocked.add(usage);
      else if (keymap.enabled && !keyModifiers) {
        for (const tap of keymap.taps) if (tap.enabled && tap.code) blocked.add(keyCodeToHid(tap.code));
        if (keymap.stick) for (const code of ['KeyW', 'KeyA', 'KeyS', 'KeyD']) blocked.add(keyCodeToHid(code));
      }
      const usages = payload.usages.filter((usage) => !blocked.has(usage));
      if (usages.length !== payload.usages.length) payload = Object.assign({}, payload, {usages});
    }
    return originalPostJson(path, payload);
  };
  function stickScreenPoint() {
    const rect = canvas.getBoundingClientRect(), vector = stickVector(joyKeys);
    const radius = Math.min(rect.width, rect.height) * 0.12;
    return screenPoint(keymap.stick.x + vector[0] * radius / rect.width,
                       keymap.stick.y + vector[1] * radius / rect.height);
  }
  function updateStick() {
    if (actionBusy || !keymap.stick || !keymap.enabled || (virtualTouch && virtualTouch.kind !== 'stick')) return;
    if (!joyKeys.size) {
      if (virtualTouch?.kind === 'stick') {
        touch('release', virtualTouch.point.x, virtualTouch.point.y);
        virtualTouch = null;
      }
      return;
    }
    const point = stickScreenPoint();
    if (!virtualTouch) {
      const center = screenPoint(keymap.stick.x, keymap.stick.y);
      touch('contact', center.x, center.y);
      virtualTouch = {kind: 'stick', point: center};
    }
    touch('contact', point.x, point.y);
    virtualTouch.point = point;
  }
  function stopStick() {
    joyKeys.clear();
    if (virtualTouch?.kind === 'stick') {
      touch('release', virtualTouch.point.x, virtualTouch.point.y);
      virtualTouch = null;
    }
  }
  function enqueueMappingAction(action) {
    tapQueue = tapQueue.then(action).catch((e) => {
      actionBusy = false;
      report('Game key mapping touch failed: ' + e);
      toast('Game control could not reach the phone');
    });
  }
  async function releaseVirtualTouch() {
    if (!virtualTouch) return;
    const point = virtualTouch.point;
    virtualTouch = null;
    await touch('release', point.x, point.y);
  }
  function startMappedAction(mapping) {
    heldMappedKeys.add(mapping.code);
    if (mapping.action === 'hold' || mapping.action === 'long') {
      enqueueMappingAction(async () => {
        actionBusy = true;
        await releaseVirtualTouch();
        const point = screenPoint(mapping.x, mapping.y);
        await touch('contact', point.x, point.y);
        virtualTouch = {kind: 'mapping', id: mapping.id, point};
        actionBusy = false;
        if (mapping.action === 'long' && heldMappedKeys.has(mapping.code)) {
          longPressTimers.set(mapping.id, setTimeout(() => releaseMappedAction(mapping), mapping.duration));
        }
      });
      return;
    }
    enqueueMappingAction(async () => {
      actionBusy = true;
      await releaseVirtualTouch();
      const point = screenPoint(mapping.x, mapping.y);
      const tapOnce = async () => {
        await touch('contact', point.x, point.y);
        await sleep(mapping.duration);
        await touch('release', point.x, point.y);
      };
      if (mapping.action === 'swipe') {
        await touch('contact', point.x, point.y);
        virtualTouch = {kind: 'mapping', id: mapping.id, point};
        const end = screenPoint(mapping.endX, mapping.endY);
        const steps = Math.max(6, Math.min(24, Math.round(mapping.duration / 30)));
        for (let i = 1; i <= steps; i++) {
          await sleep(mapping.duration / steps);
          const next = {x: Math.round(point.x + (end.x - point.x) * i / steps),
                        y: Math.round(point.y + (end.y - point.y) * i / steps)};
          await touch('contact', next.x, next.y);
          virtualTouch.point = next;
        }
        await releaseVirtualTouch();
      } else {
        await tapOnce();
        if (mapping.action === 'double') { await sleep(80); await tapOnce(); }
      }
      actionBusy = false;
      if (joyKeys.size) updateStick();
    });
  }
  function releaseMappedAction(mapping) {
    heldMappedKeys.delete(mapping.code);
    const timer = longPressTimers.get(mapping.id);
    if (timer) { clearTimeout(timer); longPressTimers.delete(mapping.id); }
    if (mapping.action !== 'hold' && mapping.action !== 'long') return;
    enqueueMappingAction(async () => {
      actionBusy = true;
      if (virtualTouch?.kind === 'mapping' && virtualTouch.id === mapping.id) await releaseVirtualTouch();
      actionBusy = false;
      if (joyKeys.size) updateStick();
    });
  }
  function releaseAllMappingTouches() {
    for (const timer of longPressTimers.values()) clearTimeout(timer);
    longPressTimers.clear(); heldMappedKeys.clear();
    enqueueMappingAction(async () => { actionBusy = true; await releaseVirtualTouch(); actionBusy = false; });
  }
  async function setAx(key, value) {
    try {
      const r = await fetch('/accessibility/set', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                   body: JSON.stringify({key, value})});
      return r.ok;
    } catch (e) { return false; }
  }
  let deskOn = stored('ext-desk') === '1';
  deskBtn.textContent = deskOn ? 'Exit Desktop Mode' : 'Desktop Mode';
  async function setDesktop(on) {
    if (on === deskOn) return;
    deskOn = on;
    deskBtn.textContent = on ? 'Exit Desktop Mode' : 'Desktop Mode';
    // Classic window: also go Big Screen (first, while we still hold the click's user gesture -
    // fullscreen needs it). The floating phone is already as big as the screen: text only.
    const floating = compactPref();
    if (!floating) setBig(on);
    if (on) {
      store('ext-desk', '1');
      if (!stored('ext-desk-text')) {
        try {
          const ax = await (await fetch('/accessibility')).json();
          const ts = (ax.settings || []).find(x => x.key === 'text_size');
          // Already extra-small (e.g. left over)? Then "your size" is the iOS default, not that.
          store('ext-desk-text', ts && ts.value !== 'extraSmall' ? ts.value : 'large');
        } catch (e) { store('ext-desk-text', 'large'); }
      }
      await setAx('text_size', 'extraSmall');
      toast(floating ? 'Desktop Mode: extra-small text for denser, iPad-like layouts.'
                     : 'Desktop Mode: extra-small text, full screen. Turn the phone sideways in an app that rotates to fill the width.');
    } else {
      await setAx('text_size', stored('ext-desk-text') || 'large');
      store('ext-desk'); store('ext-desk-text');
      toast('Desktop Mode off - text size restored');
    }
  }
  deskBtn.addEventListener('click', () => setDesktop(!deskOn));
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'd') {
      e.preventDefault(); e.stopImmediatePropagation(); setDesktop(!deskOn);
    }
  }, true);

  // Escape exits native fullscreen first; in CSS-only browser mode it exits Big Screen directly.
  window.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (bigFloat) {
      e.preventDefault(); e.stopImmediatePropagation();
      if (deskOn) setDesktop(false); else setBig(false);
      return;
    }
    if (compactPref() ||
        (!document.body.classList.contains('ext-big') && !deskOn) ||
        activeFullscreenElement()) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (deskOn) setDesktop(false); else setBig(false);
  }, true);
  function syncFullscreenState() {
    if (activeFullscreenElement() || compactPref() ||
        (!document.body.classList.contains('ext-big') && !deskOn)) return;
    if (deskOn) setDesktop(false); else setBig(false);
  }
  for (const eventName of ['fullscreenchange', 'webkitfullscreenchange',
                           'mozfullscreenchange', 'MSFullscreenChange']) {
    document.addEventListener(eventName, syncFullscreenState);
  }
  window.addEventListener('pointermove', trackBigToolbarPointer);
  window.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'touch') revealBigToolbar();
  });
  window.addEventListener('mousemove', trackBigToolbarPointer);
  window.addEventListener('touchstart', revealBigToolbar, {passive: true});

  // Pinch goes through WebDriverAgent (native touch is single-finger). Each one takes ~1-3 s in
  // XCTest, so zoom input arriving meanwhile is merged into one queued pinch, not dropped.
  let pinchBusy = false, pinchNext = null;
  async function pinch(nx, ny, scale) {
    if (pinchBusy) {
      const s = (pinchNext ? pinchNext.scale : 1) * scale;
      pinchNext = {nx, ny, scale: Math.max(0.3, Math.min(3.5, s))};
      return;
    }
    pinchBusy = true;
    try {
      const r = await fetch(EXT + '/pinch', {method:'POST', body: JSON.stringify({x: nx, y: ny, scale})});
      if (!r.ok) toast('Pinch unavailable: ' + (await r.text()));
    } catch (e) { toast('Pinch unavailable (helper not running)'); }
    finally {
      pinchBusy = false;
      const n = pinchNext; pinchNext = null;
      if (n && Math.abs(Math.log(n.scale)) > 0.05) pinch(n.nx, n.ny, n.scale);
    }
  }

  // Mouse wheel = scroll (drag), Ctrl + wheel = pinch zoom, Shift + wheel = sideways.
  let zoomAcc = 0, zoomT = 0;
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const p = touchCoords(e);   // viewer.js global: rotation-aware client -> HID 0..65535
    if (e.ctrlKey) {
      zoomAcc += e.deltaY; clearTimeout(zoomT);
      zoomT = setTimeout(() => { const s = zoomAcc < 0 ? 1.8 : 0.55; zoomAcc = 0; pinch(p.x/65535, p.y/65535, s); }, 120);
      return;
    }
    wheelScroll(e, p);
  }, {passive: false});

  // Wheel scrolling as one continuous finger, like a trackpad: touch down on the first tick, move
  // with every tick, lift shortly after the wheel stops (iOS adds its own momentum on the lift).
  // One gesture at a time - separate overlapping swipes per burst of ticks made the finger jump.
  // WHEEL_GAIN: finger travel (HID units, 0..65535 = full screen) per wheel pixel; one notch is ~100 px.
  // The finger rests WHEEL_REST_MS before lifting, which keeps iOS from adding much momentum.
  // localStorage 'ext-wheel' scales the speed (e.g. 1.5 = faster).
  const WHEEL_SPEEDS = [['Slowest', 0.4], ['Slow', 0.65], ['Normal', 1], ['Fast', 1.5], ['Fastest', 2.2]];
  let wheelSpeed = parseFloat(stored('ext-wheel')) || 1;
  const WHEEL_BASE = 22, WHEEL_IDLE_MS = 90, WHEEL_REST_MS = 70;
  const LO = 4000, HI = 61500;
  let wheelDown = false, wheelResting = false, wx = 0, wy = 0, wheelIdle = 0;
  function wheelDeltaToDevice(dx, dy, rotation) {
    const deg = ((rotation % 360) + 360) % 360;
    if (deg === 90) return [dy, dx ? -dx : 0];
    if (deg === 270) return [dy ? -dy : 0, dx];
    if (deg === 180) return [dx ? -dx : 0, dy ? -dy : 0];
    return [dx, dy];
  }
  function wheelScroll(e, p) {
    if (activePointer !== null) return;          // a real mouse drag is in progress
    const unit = e.deltaMode === 1 ? 40 : e.deltaMode === 2 ? 800 : 1;   // lines / pages -> px
    let dx = (e.shiftKey ? e.deltaY : e.deltaX) * unit, dy = (e.shiftKey ? 0 : e.deltaY) * unit;
    const gain = WHEEL_BASE * wheelSpeed;
    dx = -dx * gain; dy = -dy * gain;
    [dx, dy] = wheelDeltaToDevice(dx, dy, visualRotation);
    if (!wheelDown && wheelResting) { wheelResting = false; wheelDown = true; }   // resumed mid-rest: same finger
    if (!wheelDown) {
      // Start where the mouse is, but leave room to travel in the scroll direction.
      wx = Math.max(LO, Math.min(HI, p.x)); wy = Math.max(LO, Math.min(HI, p.y));
      if (dy > 0) wy = Math.min(wy, 26000); else if (dy < 0) wy = Math.max(wy, 39500);
      if (dx > 0) wx = Math.min(wx, 26000); else if (dx < 0) wx = Math.max(wx, 39500);
      wheelDown = true;
      touch('contact', wx, wy);
    }
    let nx = wx + dx, ny = wy + dy;
    if (nx < LO || nx > HI || ny < LO || ny > HI) {
      // Ran out of screen: lift here and carry on from the other side (like re-placing a finger).
      nx = Math.max(LO, Math.min(HI, nx)); ny = Math.max(LO, Math.min(HI, ny));
      touch('contact', nx, ny);
      touch('release', nx, ny);
      wx = dx > 0 ? LO + 2000 : dx < 0 ? HI - 2000 : wx;
      wy = dy > 0 ? LO + 2000 : dy < 0 ? HI - 2000 : wy;
      touch('contact', wx, wy);
    } else {
      wx = nx; wy = ny;
      touch('contact', wx, wy);
    }
    clearTimeout(wheelIdle);
    wheelIdle = setTimeout(async () => {
      wheelDown = false; wheelResting = true;
      await touch('contact', wx, wy);         // hold still a moment: lift with little momentum
      await sleep(WHEEL_REST_MS);
      if (wheelResting) { wheelResting = false; touch('release', wx, wy); }
    }, WHEEL_IDLE_MS);
  }

  // Sharp text: upstream keeps the canvas at the full 1320x2868 stream size and lets CSS shrink
  // it ~3x with `image-rendering:-webkit-optimize-contrast`, which Chromium treats as
  // nearest-neighbour -> jagged text. Instead draw each frame at the on-screen pixel size with
  // the browser's high-quality resampler. Touch mapping is normalised, so it is unaffected.
  const DEFAULT_SCREEN_WIDTH = 1296, DEFAULT_SCREEN_HEIGHT = 2816;
  let natW = 0, natH = 0;          // rotated stream footprint (what the canvas shows)

  // Edge's hardware HEVC decoder (Media Foundation) reports every frame as 1280x720 -- a
  // default -- instead of the stream's real portrait size, so the viewer drew the top 720 rows
  // of a 1328x2896 buffer as a "landscape" strip. Read the true visible size from the SPS
  // (pic size and conformance-window offset) and re-wrap frames whose reported size is wrong.
  let spsW = 0, spsH = 0, spsX = 0, spsY = 0;
  function parseSpsSize(b64) {
    const hv = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
    let p = 22, n = hv[p++], sps = null;
    for (let a = 0; a < n && !sps; a++) {
      const type = hv[p] & 0x3f; p++;
      const cnt = (hv[p] << 8) | hv[p + 1]; p += 2;
      for (let k = 0; k < cnt; k++) {
        const len = (hv[p] << 8) | hv[p + 1]; p += 2;
        if (type === 33 && !sps) sps = hv.subarray(p, p + len);
        p += len;
      }
    }
    if (!sps) return null;
    const rb = [];                                   // strip emulation-prevention bytes
    for (let i = 2, z = 0; i < sps.length; i++) {
      if (z >= 2 && sps[i] === 3) { z = 0; continue; }
      z = sps[i] === 0 ? z + 1 : 0; rb.push(sps[i]);
    }
    let bit = 0;
    const u = (k) => { let v = 0; for (let i = 0; i < k; i++, bit++) v = v * 2 + ((rb[bit >> 3] >> (7 - (bit & 7))) & 1); return v; };
    const ue = () => { let z = 0; while (u(1) === 0 && z < 32) z++; return (1 << z) - 1 + u(z); };
    u(4); const maxSub = u(3); u(1);
    u(88); u(8);                                     // general profile_tier_level
    const subP = [], subL = [];
    for (let i = 0; i < maxSub; i++) { subP.push(u(1)); subL.push(u(1)); }
    if (maxSub > 0) for (let i = maxSub; i < 8; i++) u(2);
    for (let i = 0; i < maxSub; i++) { if (subP[i]) u(88); if (subL[i]) u(8); }
    ue();                                            // sps_seq_parameter_set_id
    const chroma = ue(); if (chroma === 3) u(1);
    let w = ue(), h = ue(), x = 0, y = 0;
    if (u(1)) {                                      // conformance window
      const sw = (chroma === 1 || chroma === 2) ? 2 : 1, sh = chroma === 1 ? 2 : 1;
      const l = ue(), r = ue(), t = ue(), bo = ue();
      x = sw * l; y = sh * t;
      w -= sw * (l + r); h -= sh * (t + bo);
    }
    return (w > 0 && h > 0) ? {width: w, height: h, x, y} : null;
  }
  async function loadSps() {
    try {
      const j = await (await fetch('/codec')).json();
      const s = j.description && parseSpsSize(j.description);
      if (s) {
        spsW = s.width; spsH = s.height; spsX = s.x; spsY = s.y;
        log('stream visible rect from SPS: ' + spsX + ',' + spsY + ' ' + spsW + 'x' + spsH);
      }
    } catch (e) {}
  }
  loadSps();
  setInterval(loadSps, 15000);
  // HEVC is decoded by the browser/device receiving this page.
  (async () => {
    let ok = false;
    try { ok = !!window.VideoDecoder && (await VideoDecoder.isConfigSupported({codec: 'hev1.1.6.L150.B0'})).supported; }
    catch (e) {}
    receiverSupportsHevc = ok;
    hevcSupportChecked = true;
    await refreshAirPlayState();
    if (airplayReceiverEnabled) return;
    if (ok) return;
    const d = document.createElement('div');
    d.id = 'ext-hevc-warning';
    d.style.cssText = 'position:fixed;left:50%;top:40%;transform:translate(-50%,-50%);z-index:99;max-width:300px;' +
      'background:#1c1c20;color:#eee;border:1px solid #3a3a40;border-radius:14px;padding:16px;font:13px system-ui;text-align:center';
    const isWindows = /Windows/i.test(navigator.userAgent);
    d.innerHTML = isWindows
      ? '<b>This device or browser cannot decode HEVC video.</b><br><br>On Windows, install <i>HEVC Video Extensions</i> ' +
        'from the Microsoft Store, then reopen the viewer.<br><br><button class="btn">Open the Store page</button>'
      : '<b>This device or browser cannot decode HEVC video.</b><br><br>Try an up-to-date browser on a device with HEVC ' +
        'WebCodecs support.';
    const storeButton = d.querySelector('button');
    if (storeButton) storeButton.onclick = () => { location.href = 'ms-windows-store://pdp/?ProductId=9NMZLZ57R3T7'; };
    document.body.appendChild(d);
  })();  // the stream restarts at a new size after rotation / reconnect

  function fixFrame(f) {
    // Per frame: iOS switches the buffer to landscape when the foreground app rotates, so the
    // true size can change at any time. Prefer the SPS visible rectangle when it fits the buffer.
    let x = 0, y = 0, w = f.codedWidth, h = f.codedHeight;
    if (spsW && spsH && spsX + spsW <= w && spsY + spsH <= h &&
        (spsW > spsH) === (w > h)) {
      x = spsX; y = spsY; w = spsW; h = spsH;
    }
    if (f.displayWidth === w && f.displayHeight === h && x === 0 && y === 0) return null;
    try {
      return new VideoFrame(f, {visibleRect: {x, y, width: w, height: h}, displayWidth: w, displayHeight: h});
    } catch (e) { return null; }
  }

  let lastDrawAt = Date.now(), everDrew = false;
  window.drawFrame = function (orig) {
    lastDrawAt = Date.now(); everDrew = true;
    const fixed = fixFrame(orig);
    try { drawFixed(fixed || orig); } finally { if (fixed) fixed.close(); }
  };
  function drawFixed(f) {
    const sideways = Math.abs(visualRotation % 180) === 90;
    const fw = f.displayWidth, fh = f.displayHeight;
    const tW = sideways ? fh : fw, tH = sideways ? fw : fh;
    if (tW !== natW || tH !== natH) { natW = tW; natH = tH; window.fitCanvasToViewport(); }
    const dpr = window.devicePixelRatio || 1;
    const cssW = parseFloat(canvas.style.width) || tW, cssH = parseFloat(canvas.style.height) || tH;
    const bw = Math.max(1, Math.min(tW, Math.round(cssW * dpr)));
    const bh = Math.max(1, Math.min(tH, Math.round(cssH * dpr)));
    if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh; }
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    const srcW = _cropSrcW || fw, srcH = _cropSrcH || fh;
    const fpW = sideways ? bh : bw, fpH = sideways ? bw : bh;
    ctx.save();
    ctx.translate(bw / 2, bh / 2);
    if (visualRotation) ctx.rotate(visualRotation * Math.PI / 180);
    ctx.drawImage(f, 0, 0, srcW, srcH, -fpW / 2, -fpH / 2, fpW, fpH);
    ctx.restore();
  };

  // Screenshots: save the latest frame at full stream resolution, not the window-sized canvas.
  function fullResShot(e) {
    if (!lastFrame) return;
    e.preventDefault(); e.stopImmediatePropagation();
    const fixed = fixFrame(lastFrame), src = fixed || lastFrame;
    const sideways = Math.abs(visualRotation % 180) === 90;
    const fw = src.displayWidth, fh = src.displayHeight;
    const c = document.createElement('canvas');
    c.width = sideways ? fh : fw; c.height = sideways ? fw : fh;
    const g = c.getContext('2d');
    g.translate(c.width / 2, c.height / 2);
    if (visualRotation) g.rotate(visualRotation * Math.PI / 180);
    g.drawImage(src, -fw / 2, -fh / 2);
    if (fixed) fixed.close();
    c.toBlob((blob) => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'iphone-' + new Date().toISOString().replace(/[:.]/g, '-') + '.png';
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      toast('Screenshot saved to Downloads');
    }, 'image/png');
  }
  document.getElementById('screenshot').addEventListener('click', fullResShot, true);
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'p') fullResShot(e);
  }, true);

  // Phone-first sizing: replace the viewer's fit so the device fills the window height
  // (minus our toolbar) at the stream's true aspect ratio, in any window size or rotation.
  function stageCenterOffset(leftWidth, rightWidth) {
    return (rightWidth - leftWidth) / 2;
  }
  function centeredStageAvailableWidth(viewportWidth, leftWidth, rightWidth, padding) {
    return Math.max(100, viewportWidth - 2 * Math.max(leftWidth, rightWidth) - padding);
  }
  function stageCanvasAvailableHeight(stageHeight, rowHeight, paddingTop, paddingBottom, gap) {
    return Math.max(100, stageHeight - rowHeight - paddingTop - paddingBottom - gap);
  }
  function centeredDockOffset(screenLeft, screenWidth, dockLeft, dockWidth, currentOffset) {
    return screenLeft + screenWidth / 2 - (dockLeft + dockWidth / 2 - currentOffset);
  }
  function toolbarMaxWidth(screenWidth, viewportWidth) {
    return Math.max(screenWidth, Math.min(viewportWidth - 24, 760));
  }
  window.fitCanvasToViewport = function () {
    if (sharedPipLayout) { sharedPipLayout(); return; }
    // No video yet (e.g. iOS refusing to stream during a call): use the SPS or this screen size.
    if ((!natW || !natH) && compactPref()) {
      natW = spsW || DEFAULT_SCREEN_WIDTH;
      natH = spsH || DEFAULT_SCREEN_HEIGHT;
    }
    if (!natW || !natH) return;
    try { if (compactLayout()) return; } catch (e) { report('compactLayout: ' + e.stack); }
    const frameOn = document.body.classList.contains('frame-on');
    const big = document.body.classList.contains('ext-big');
    const bottom = big ? 0 : row.getBoundingClientRect().height;
    const stacked = window.matchMedia('(max-width: 900px)').matches;
    const trayWidths = stacked ? [0, 0] : ['left-tray', 'right-tray']
      .map(id => document.getElementById(id)?.getBoundingClientRect().width || 0);
    stageWrap.style.setProperty('--ext-center-shift', stageCenterOffset(...trayWidths) + 'px');
    const z = (typeof zoom === 'number' ? zoom : 1);
    stageWrap.classList.toggle('zoomed', z > 1);
    const vw = Math.round(window.visualViewport?.width || document.documentElement.clientWidth);
    const vh = Math.round(window.visualViewport?.height || document.documentElement.clientHeight);
    const fitPadding = big ? 0 : 40;
    const availW = big ? vw : centeredStageAvailableWidth(vw, ...trayWidths, fitPadding);
    const stageStyle = getComputedStyle(stageWrap);
    const stagePaddingTop = parseFloat(stageStyle.paddingTop) || 0;
    const stagePaddingBottom = parseFloat(stageStyle.paddingBottom) || 0;
    const stageGap = parseFloat(stageStyle.rowGap) || parseFloat(stageStyle.gap) || 0;
    const top = document.getElementById('topbar').getBoundingClientRect().height;
    const availH = big ? vh : stacked
      ? vh - top - bottom - fitPadding
      : stageCanvasAvailableHeight(stageWrap.clientHeight, bottom, stagePaddingTop,
          stagePaddingBottom, stageGap);
    const zoomResetButton = document.getElementById('zoom-reset');
    if (zoomResetButton) zoomResetButton.textContent = Math.round(z * 100) + '%';
    const frameExtra = frameOn ? Math.max(10, Math.min(natW, natH) * 0.07) : 0;
    const scale = Math.min(availW / (natW + frameExtra),
                           availH / (natH + frameExtra)) * (big ? 1 : z);
    const w = natW * scale, h = natH * scale;
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    const shortSide = Math.min(w, h);
    const fs = document.getElementById('device-frame').style;
    fs.setProperty('--screen-r', (shortSide * 0.125) + 'px');
    fs.setProperty('--bezel', Math.max(5, shortSide * 0.035) + 'px');
    fs.setProperty('--hw-t', Math.max(3, shortSide * 0.014) + 'px');
    const screenRect = canvas.getBoundingClientRect();
    const dockMaxWidth = toolbarMaxWidth(screenRect.width, vw);
    row.style.setProperty('--ext-dock-max-width', dockMaxWidth + 'px');
    const dockRect = row.getBoundingClientRect();
    const currentDockOffset = parseFloat(row.style.getPropertyValue('--ext-dock-shift')) || 0;
    row.style.setProperty('--ext-dock-shift', centeredDockOffset(
      screenRect.left, screenRect.width, dockRect.left, dockRect.width, currentDockOffset) + 'px');
    positionNotch();
    if (passkeysShown) positionPasskeysKeyboard();
  };
  const refitCanvas = () => {
    window.fitCanvasToViewport();
    if (lastFrame) { try { window.drawFrame(lastFrame); } catch (e) {} }  // re-render at the new size now
  };
  window.addEventListener('resize', refitCanvas);
  window.visualViewport?.addEventListener('resize', refitCanvas);
  window.addEventListener('orientationchange', refitCanvas);
  if (typeof ResizeObserver === 'function') {
    const trayObserver = new ResizeObserver(() => window.fitCanvasToViewport());
    trayObserver.observe(row);
    for (const id of ['left-tray', 'right-tray']) {
      const tray = document.getElementById(id);
      if (tray) trayObserver.observe(tray);
    }
  }
  setTimeout(() => window.fitCanvasToViewport(), 300);

  // ---- Floating iPhone. The browser window is clipped (by the helper, winshape.py) to the phone
  // body, its side buttons and the floating controls; everything else shows the desktop. Drag the
  // phone's rim to move it. The round button beside it (or Ctrl+M, or right-click the rim) shows
  // the floating command buttons.
  const compactPref = () => !sharedViewer && stored('ext-compact') !== '0';
  const extPhone = document.createElement('div'); extPhone.id = 'ext-phone';
  const extBezel = document.createElement('div'); extBezel.id = 'ext-bezel';
  const deviceFrame = document.getElementById('device-frame');
  const frameNotch = document.createElement('div'); frameNotch.id = 'ext-notch';
  deviceFrame.appendChild(frameNotch);
  let sharedPipWindow = null, sharedPipVideo = null, sharedPipButton = null, sharedPipOpening = false;
  let sharedPipLayout = null;
  const isMobileBrowser = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
    (/Macintosh/i.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const supportsCanvasPictureInPicture = () => typeof canvas.captureStream === 'function' &&
    typeof HTMLVideoElement !== 'undefined' &&
    ((document.pictureInPictureEnabled &&
      typeof HTMLVideoElement.prototype.requestPictureInPicture === 'function') ||
     typeof HTMLVideoElement.prototype.webkitSetPresentationMode === 'function');
  async function openCanvasPictureInPicture() {
    const video = document.createElement('video');
    video.muted = true; video.autoplay = true; video.playsInline = true; video.setAttribute('aria-hidden', 'true');
    video.style.cssText = 'position:fixed;left:-2px;top:-2px;width:1px;height:1px;opacity:0;pointer-events:none';
    const stream = canvas.captureStream(30);
    video.srcObject = stream;
    document.body.appendChild(video);
    sharedPipVideo = video;
    let cleaned = false;
    const cleanup = () => {
      if (cleaned) return;
      cleaned = true;
      for (const track of stream.getTracks()) track.stop();
      video.srcObject = null; video.remove();
      if (sharedPipVideo === video) sharedPipVideo = null;
      if (sharedPipButton) sharedPipButton.textContent = 'Floating Phone';
    };
    video.addEventListener('leavepictureinpicture', cleanup, {once: true});
    video.addEventListener('webkitpresentationmodechanged', () => {
      if (video.webkitPresentationMode === 'picture-in-picture') {
        if (sharedPipButton) sharedPipButton.textContent = 'Close Floating Phone';
      } else {
        cleanup();
      }
    });
    video.addEventListener('enterpictureinpicture', () => {
      if (sharedPipButton) sharedPipButton.textContent = 'Close Floating Phone';
    }, {once: true});
    try {
      const playing = video.play();
      const pip = typeof video.requestPictureInPicture === 'function'
        ? video.requestPictureInPicture()
        : video.webkitSetPresentationMode('picture-in-picture');
      await Promise.all([playing, pip]);
    } catch (error) {
      if (document.pictureInPictureElement !== video) cleanup();
      throw error;
    }
  }
  async function toggleSharedPictureInPicture() {
    if (sharedPipWindow && !sharedPipWindow.closed) {
      sharedPipWindow.close();
      return;
    }
    if (sharedPipVideo && (document.pictureInPictureElement === sharedPipVideo ||
        sharedPipVideo.webkitPresentationMode === 'picture-in-picture')) {
      if (document.pictureInPictureElement === sharedPipVideo) await document.exitPictureInPicture();
      else sharedPipVideo.webkitSetPresentationMode('inline');
      return;
    }
    if (isMobileBrowser()) {
      if (!supportsCanvasPictureInPicture()) {
        toast('Video Picture-in-Picture is unavailable in this mobile browser. Keep the viewer open in this tab.');
        return;
      }
      sharedPipOpening = true;
      try {
        await openCanvasPictureInPicture();
      } catch (error) {
        report('Mobile video Picture-in-Picture failed: ' + error);
        toast('This mobile browser could not open video Picture-in-Picture.');
      } finally {
        sharedPipOpening = false;
      }
      return;
    }
    const pipApi = window.documentPictureInPicture;
    if (!sharedViewer || (!pipApi?.requestWindow && typeof window.open !== 'function' &&
        !supportsCanvasPictureInPicture()) || sharedPipOpening) return;
    sharedPipOpening = true;
    let pipWindow = null;
    let placeholder = null;
    let toolsPlaceholder = null;
    let phonePlaceholder = null;
    let homeBarPlaceholder = null;
    let pipMenu = null;
    let originalPipControlStyles = null;
    let originalHardwareStyles = null;
    let originalHomeBarStyle;
    const pipMoved = [];
    const moveIntoPip = (node, dest) => {
      if (!node || node.parentNode === dest) return;
      pipMoved.push([node, node.parentNode, node.nextSibling]);
      dest.appendChild(node);
    };
    const restorePipNodes = () => {
      while (pipMoved.length) {
        const [node, parent, sibling] = pipMoved.pop();
        parent.insertBefore(node, sibling && sibling.parentNode === parent ? sibling : null);
      }
      if (originalHardwareStyles) {
        for (const [node, style] of originalHardwareStyles) {
          if (style === null) node.removeAttribute('style');
          else node.setAttribute('style', style);
        }
        originalHardwareStyles = null;
      }
      if (originalHomeBarStyle !== undefined) {
        if (originalHomeBarStyle === null) homeBar.removeAttribute('style');
        else homeBar.setAttribute('style', originalHomeBarStyle);
        originalHomeBarStyle = undefined;
      }
      if (originalPipControlStyles) {
        for (const [node, style] of originalPipControlStyles) {
          if (style === null) node.removeAttribute('style');
          else node.setAttribute('style', style);
        }
        originalPipControlStyles = null;
      }
    };
    try {
      const pipPadding = 12;
      const phoneAspect = natW > 0 && natH > 0 ? natW / natH : DEFAULT_SCREEN_WIDTH / DEFAULT_SCREEN_HEIGHT;
      const phoneLength = Math.min((screen.availHeight || 900) * 0.84, 1000);
      const rim = Math.max(3, Math.round(phoneLength * 0.0035));
      const bezel = Math.max(7, Math.round(phoneLength * 0.009));
      const edge = rim + bezel;
      const screenHeight = phoneLength - edge * 2;
      const phoneWidth = Math.round(screenHeight * phoneAspect) + edge * 2;
      const pipWidth = Math.round(phoneWidth + pipPadding * 2);
      const pipHeight = Math.round(phoneLength + HOMEBAR_H + HOMEBAR_GAP + pipPadding * 2);
      if (pipApi?.requestWindow) {
        pipWindow = await pipApi.requestWindow({
          width: pipWidth,
          height: pipHeight,
          preferInitialWindowPlacement: true,
        });
      } else {
        pipWindow = window.open(
          '',
          'iDesktopFloatingViewer',
          `popup=yes,width=${pipWidth},height=${pipHeight},resizable=yes`,
        );
        if (!pipWindow) throw new Error('The browser blocked the Floating Phone window.');
        toast('Document PiP is unavailable; opened a floating window with phone tools.');
      }
      sharedPipWindow = pipWindow;
      const pipDoc = pipWindow.document;
      pipDoc.title = 'iDesktop Floating Viewer';
      const base = pipDoc.createElement('base');
      base.href = location.href;
      pipDoc.head.appendChild(base);
      for (const source of document.querySelectorAll('style, link[rel="stylesheet"]')) {
        const copy = source.cloneNode(true);
        if (copy.tagName === 'LINK') copy.href = source.href;
        pipDoc.head.appendChild(copy);
      }

      const style = pipDoc.createElement('style');
      style.textContent =
        'html,body{width:100%;height:100%;margin:0;overflow:hidden;background:#080b11;color:#f3f6fb}' +
        '#ext-pip-stage{position:fixed;z-index:0;inset:0;background:#080b11}';
      pipDoc.head.appendChild(style);
      pipDoc.body.className = 'ext-compact ext-shared-floating';
      const stage = pipDoc.createElement('main');
      stage.id = 'ext-pip-stage';
      toolsPlaceholder = document.createComment('iDesktop PiP tools');
      phonePlaceholder = document.createComment('iDesktop PiP phone');
      homeBarPlaceholder = document.createComment('iDesktop PiP home bar');
      extCtl.parentNode.insertBefore(toolsPlaceholder, extCtl);
      extPhone.parentNode.insertBefore(phonePlaceholder, extPhone);
      homeBar.parentNode.insertBefore(homeBarPlaceholder, homeBar);

      placeholder = document.createElement('div');
      placeholder.id = 'ext-shared-pip-placeholder';
      placeholder.textContent = 'Floating Phone is open. Use its controls or choose Classic window to return.';
      const hardwareButtons = [...deviceFrame.querySelectorAll('.hw')];
      originalHardwareStyles = new Map([...hardwareButtons, camCtl].map(node =>
        [node, node.getAttribute('style')]));
      originalHomeBarStyle = homeBar.getAttribute('style');
      moveIntoPip(canvas, extBezel);
      moveIntoPip(frameNotch, extBezel);
      moveIntoPip(document.getElementById('offline-overlay'), extBezel);
      moveIntoPip(basic, extBezel);
      moveIntoPip(disc, extBezel);
      moveIntoPip(paused, extBezel);
      moveIntoPip(passkeysKeyboard, pipDoc.body);
      for (const button of hardwareButtons) moveIntoPip(button, extPhone);
      deviceFrame.parentNode.replaceChild(placeholder, deviceFrame);
      pipDoc.body.replaceChildren(stage, extPhone, passkeysKeyboard, homeBar, extCtl);
      updateNotchState();
      pipDoc.body.classList.toggle('ext-basic-on', basicOn && basic.naturalWidth > 0);
      if (sharedPipButton) sharedPipButton.textContent = 'Close Floating Phone';
      pipMenu = pipDoc.createElement('div');
      pipMenu.id = 'ext-pip-tools-menu';
      extCtl.appendChild(pipMenu);
      for (const pill of pills) moveIntoPip(pill.el, pipMenu);
      originalPipControlStyles = new Map([extCtl, fab, ...pills.map(pill => pill.el)].map(node =>
        [node, node.getAttribute('style')]));

      sharedPipLayout = () => {
        if (!pipWindow || pipWindow.closed) return;
        const vw = pipWindow.innerWidth, vh = pipWindow.innerHeight;
        const aspect = natW > 0 && natH > 0 ? natW / natH : DEFAULT_SCREEN_WIDTH / DEFAULT_SCREEN_HEIGHT;
        const sideways = aspect > 1;
        const FAB = 40, PH = 32, PW = 196, PAD = pipPadding, GAP = 14;
        const controlWidth = PW;
        const frameFor = (length) => {
          const RIM = Math.max(3, Math.round(length * 0.0035));
          const B = Math.max(7, Math.round(length * 0.009));
          const E = RIM + B;
          let sw, sh;
          if (sideways) { sw = length - 2 * E; sh = sw / aspect; }
          else { sh = length - 2 * E; sw = sh * aspect; }
          sw = Math.round(sw); sh = Math.round(sh);
          const pw = sw + 2 * E, ph = sh + 2 * E;
          return {RIM, B, E, sw, sh, pw, ph, R: Math.round(Math.min(sw, sh) * 0.13) + E};
        };
        const showHomeBar = vh >= 180;
        const homeSpace = showHomeBar ? HOMEBAR_H + HOMEBAR_GAP : 0;
        const controlsGutter = menuOpen && vw >= 420 ? controlWidth + GAP + PAD : 0;
        const phoneAvailW = Math.max(40, vw - PAD * 2 - controlsGutter);
        const phoneAvailH = Math.max(40, vh - PAD * 2 - homeSpace);
        const maxByHeight = sideways ? phoneAvailH * aspect : phoneAvailH;
        const maxByWidth = sideways ? phoneAvailW : phoneAvailW / aspect;
        let length = Math.max(40, Math.min(1000, maxByHeight, maxByWidth));
        let frame = frameFor(length);
        while ((frame.pw > phoneAvailW || frame.ph > phoneAvailH) && length > 40) {
          length = Math.max(40, length - 2);
          frame = frameFor(length);
        }
        const phoneAreaWidth = vw - controlsGutter;
        const X = Math.max(PAD, Math.round((phoneAreaWidth - frame.pw) / 2));
        const OY = Math.max(PAD, Math.round((vh - frame.ph - homeSpace) / 2));
        place(extPhone, X, OY, frame.pw, frame.ph, frame.R);
        place(extBezel, frame.RIM, frame.RIM, frame.pw - 2 * frame.RIM, frame.ph - 2 * frame.RIM,
          frame.R - frame.RIM);
        place(canvas, frame.B, frame.B, frame.sw, frame.sh,
          Math.round(Math.min(frame.sw, frame.sh) * 0.13));
        positionNotch();
        const side = [];
        for (const button of extPhone.querySelectorAll('.hw')) {
          const pos = parseFloat(button.style.getPropertyValue('--pos')) / 100;
          const len = parseFloat(button.style.getPropertyValue('--len')) / 100;
          side.push([button, button.classList.contains('hw-r'), pos, len]);
        }
        side.push([camCtl, true, 0.53, 0.085]);
        for (const [button, right, pos, len] of side) {
          if (!(pos >= 0)) { button.style.display = 'none'; continue; }
          button.style.display = '';
          const span = sideways ? frame.pw : frame.ph;
          const segment = Math.max(4, Math.round(span * len));
          const along = Math.round(span * pos);
          let bx, by, bw, bh;
          if (visualRotation === 90) {
            bx = Math.max(0, Math.min(frame.pw - segment, frame.pw - along - segment));
            by = right ? frame.ph - 1 : -3;
            bw = segment; bh = 4;
          } else if (visualRotation === -90) {
            bx = Math.max(0, Math.min(frame.pw - segment, along));
            by = right ? -3 : frame.ph - 1;
            bw = segment; bh = 4;
          } else {
            const flipped = visualRotation === 180;
            bx = (right !== flipped) ? frame.pw - 1 : -3;
            by = Math.max(0, Math.min(frame.ph - segment, flipped ? frame.ph - along - segment : along));
            bw = 4; bh = segment;
          }
          Object.assign(button.style, {left: bx + 'px', top: by + 'px', width: bw + 'px', height: bh + 'px'});
        }
        const homeWidth = Math.round(Math.min(150, frame.pw * 0.36));
        homeBar.style.display = showHomeBar ? 'flex' : 'none';
        if (showHomeBar) {
          place(homeBar, X + Math.round((frame.pw - homeWidth) / 2),
            OY + frame.ph + HOMEBAR_GAP, homeWidth, HOMEBAR_H, 10);
        }
        if (passkeysShown) positionPasskeysKeyboard();
        extCtl.style.left = '0px';
        extCtl.style.top = '0px';
        extCtl.style.width = vw + 'px';
        extCtl.style.height = vh + 'px';
        extCtl.style.pointerEvents = 'none';
        pipMenu.style.display = menuOpen ? 'flex' : 'none';
        pipMenu.style.position = 'absolute';
        pipMenu.style.left = Math.max(PAD, vw - controlWidth - PAD) + 'px';
        pipMenu.style.top = PAD + 'px';
        pipMenu.style.width = controlWidth + 'px';
        pipMenu.style.height = Math.max(0, vh - PAD * 2 - FAB - GAP) + 'px';
        pipMenu.style.boxSizing = 'border-box';
        pipMenu.style.flexDirection = 'column';
        pipMenu.style.gap = '4px';
        pipMenu.style.overflowY = 'auto';
        pipMenu.style.overflowX = 'hidden';
        pipMenu.style.pointerEvents = 'auto';
        place(fab, vw - PAD - FAB, vh - PAD - FAB, FAB, FAB, 10);
        fab.style.pointerEvents = 'auto';
        for (const pill of pills) {
          const show = menuOpen && !pill.el.classList.contains('hidden-pill');
          pill.el.classList.toggle('show', show);
          if (pill.gap) pill.el.style.marginTop = '8px';
          else pill.el.style.marginTop = '0';
          pill.el.style.position = 'relative';
          pill.el.style.left = 'auto';
          pill.el.style.top = 'auto';
          pill.el.style.width = '100%';
          pill.el.style.height = PH + 'px';
          pill.el.style.flex = '0 0 auto';
          pill.el.style.pointerEvents = 'auto';
          pill.el.style.borderRadius = '8px';
        }
      };
      sharedPipLayout();

      pipWindow.addEventListener('resize', () => {
        if (pipWindow.closed) return;
        sharedPipLayout?.();
      });
      pipWindow.addEventListener('pagehide', () => {
        if (sharedPipWindow !== pipWindow) return;
        if (phonePlaceholder?.isConnected) phonePlaceholder.replaceWith(extPhone);
        if (placeholder?.isConnected) placeholder.replaceWith(deviceFrame);
        if (homeBarPlaceholder?.isConnected) homeBarPlaceholder.replaceWith(homeBar);
        if (toolsPlaceholder?.isConnected) toolsPlaceholder.replaceWith(extCtl);
        restorePipNodes();
        pipMenu?.remove();
        pipMenu = null;
        sharedPipWindow = null;
        sharedPipLayout = null;
        setMenu(false);
        if (sharedPipButton) sharedPipButton.textContent = 'Floating Phone';
        setTimeout(() => window.fitCanvasToViewport(), 0);
      });
      pipWindow.focus();
    } catch (error) {
      if (pipWindow && !pipWindow.closed) pipWindow.close();
      if (phonePlaceholder?.isConnected) phonePlaceholder.replaceWith(extPhone);
      if (placeholder?.isConnected) placeholder.replaceWith(deviceFrame);
      if (homeBarPlaceholder?.isConnected) homeBarPlaceholder.replaceWith(homeBar);
      if (toolsPlaceholder?.isConnected) toolsPlaceholder.replaceWith(extCtl);
      restorePipNodes();
      pipMenu?.remove();
      pipMenu = null;
      sharedPipWindow = null;
      sharedPipLayout = null;
      setMenu(false);
      if (supportsCanvasPictureInPicture()) {
        try {
          await openCanvasPictureInPicture();
          toast('This browser only supports video PiP; use the tab for phone tools.');
          return;
        } catch (fallbackError) {
          report('Picture in Picture failed: ' + error + '; canvas fallback failed: ' + fallbackError);
        }
      } else {
        report('Could not open Picture in Picture: ' + error);
      }
      toast('This browser could not open Picture in Picture.');
    } finally {
      sharedPipOpening = false;
    }
  }
  let proNotch = stored('ext-pro-notch') === '1' || stored('ext-notch-mode') === 'pro';
  let notchButton = null;
  const notchLabel = () => 'Pro Notch: ' + (proNotch ? 'on' : 'off');
  const notchTip = () => 'Show or hide the Pro Dynamic Island over the mirrored screen';
  function updateNotchState() {
    document.body.classList.toggle('ext-notch-visible', proNotch);
    const pipBody = sharedPipWindow && !sharedPipWindow.closed
      ? sharedPipWindow.document.body : null;
    if (pipBody) pipBody.classList.toggle('ext-notch-visible', proNotch);
    if (notchButton) {
      notchButton.textContent = notchLabel();
      notchButton.title = notchTip();
      notchButton.setAttribute('aria-label', notchLabel());
    }
  }
  updateNotchState();
  function positionNotch() {
    if (!canvas.offsetWidth || !canvas.offsetHeight) return;
    const rotation = ((visualRotation % 360) + 360) % 360;
    const shortSide = Math.min(canvas.offsetWidth, canvas.offsetHeight);
    const length = Math.round(shortSide * 0.32);
    const thickness = Math.max(14, Math.round(shortSide * 0.085));
    const inset = Math.max(2, Math.round(shortSide * 0.012));
    let left, top, width, height;
    if (rotation === 90) {
      left = canvas.offsetLeft + canvas.offsetWidth - thickness - inset;
      top = canvas.offsetTop + Math.round((canvas.offsetHeight - length) / 2);
      width = thickness; height = length;
    } else if (rotation === 270) {
      left = canvas.offsetLeft + inset;
      top = canvas.offsetTop + Math.round((canvas.offsetHeight - length) / 2);
      width = thickness; height = length;
    } else if (rotation === 180) {
      left = canvas.offsetLeft + Math.round((canvas.offsetWidth - length) / 2);
      top = canvas.offsetTop + canvas.offsetHeight - thickness - inset;
      width = length; height = thickness;
    } else {
      left = canvas.offsetLeft + Math.round((canvas.offsetWidth - length) / 2);
      top = canvas.offsetTop + inset;
      width = length; height = thickness;
    }
    Object.assign(frameNotch.style, {
      left: Math.round(left) + 'px',
      top: Math.round(top) + 'px',
      width: width + 'px',
      height: height + 'px',
    });
    frameNotch.classList.add('pro');
  }
  function toggleProNotch() {
    proNotch = !proNotch;
    store('ext-pro-notch', proNotch ? '1' : '0');
    store('ext-notch-mode');
    updateNotchState();
    positionNotch();
    refreshLabels();
    if (lastFrame) { try { window.drawFrame(lastFrame); } catch (e) {} }
  }
  const camCtl = document.createElement('div'); camCtl.id = 'ext-camctl';   // Camera Control (cosmetic)
  const extCtl = document.createElement('div'); extCtl.id = 'ext-ctl';
  extPhone.append(extBezel, camCtl); document.body.append(extPhone, extCtl);
  // Home bar under the phone, like the iPhone's home indicator: click = Home; double-click,
  // right-click or drag it upward = App Switcher (a double Home press).
  const homeBar = document.createElement('div');
  homeBar.id = 'ext-homebar'; homeBar.title = 'Click: Home  ·  Double-click, drag up or right-click: App Switcher';
  homeBar.innerHTML = '<span></span>';
  document.body.appendChild(homeBar);
  const HOMEBAR_H = 26, HOMEBAR_GAP = 8;
  let hbDown = null;
  homeBar.addEventListener('pointerdown', (e) => {
    if (e.button === 2) return;
    e.preventDefault(); hbDown = {y: e.clientY, id: e.pointerId};
    try { homeBar.setPointerCapture(e.pointerId); } catch (err) {}
  });
  homeBar.addEventListener('pointerup', (e) => {
    if (!hbDown || e.pointerId !== hbDown.id) return;
    const dy = e.clientY - hbDown.y; hbDown = null;
    if (dy < -14) gestures['App Switcher']();
    else fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                           body: JSON.stringify({name: 'home', state: 'press'})}).catch(() => {});
  });
  homeBar.addEventListener('contextmenu', (e) => { e.preventDefault(); gestures['App Switcher'](); });
  const moved = [];   // [node, parent, nextSibling] so the full layout can be put back
  const moveInto = (node, dest) => { if (!node || node.parentNode === dest) return;
                                     moved.push([node, node.parentNode, node.nextSibling]); dest.appendChild(node); };
  const restoreMoved = () => { while (moved.length) { const [n, p, s] = moved.pop(); p.insertBefore(n, s && s.parentNode === p ? s : null); } };
  const winCmd = (cmd) => sharedViewer ? Promise.resolve(false) :
    fetch(EXT + '/window/cmd', {method: 'POST', body: JSON.stringify({cmd})})
      .then(r => r.ok).catch(() => false);
  async function pinStatus() {
    if (sharedViewer) return;
    for (let attempt = 0; attempt < 20; attempt++) {
      try {
        const response = await fetch(EXT + '/window/cmd', {method: 'POST', body: JSON.stringify({cmd: 'pin-status'})});
        if (response.ok) return (await response.json()).pinned;
      } catch (e) {}
      await new Promise(resolve => setTimeout(resolve, 250));
    }
    report('Could not read the iDesktop pin setting.');
  }
  const ICON = {
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
    apps: '<rect x="4" y="4" width="11" height="14" rx="2"/><path d="M19 7v12a2 2 0 0 1-2 2H9"/>',
    back: '<path d="M15 5l-7 7 7 7"/>',
    cc: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>',
    search: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    siri: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    zin: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M8.5 11h5M11 8.5v5"/>',
    zout: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M8.5 11h5"/>',
    shot: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    big: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    desk: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    sound: '<path d="M4 10v4h4l5 4V6L8 10z"/><path d="M16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>',
    pc: '<rect x="3" y="4" width="13" height="10" rx="1.5"/><path d="M7 18h5M9.5 14v4"/><rect x="18" y="8" width="3.5" height="10" rx="1"/>',
    plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>',
    layout: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    min: '<path d="M6 18h12"/>', close: '<path d="M6 6l12 12M18 6L6 18"/>',
    pinWindowOn: '<path d="M8 3h8l-1 2v4l3 3v2h-5v7l-1 1-1-1v-7H6v-2l3-3V5z"/><path d="M8 3h8"/>',
    pinWindowOff: '<path d="M8 3h8l-1 2v4l3 3v2h-5v7l-1 1-1-1v-7H6v-2l3-3V5z"/><path d="M4 4l16 16"/>',
    auto: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 8V4.5M9.5 13h.01M14.5 13h.01M2.5 12.5v3M21.5 12.5v3"/><circle cx="12" cy="4" r="1"/>',
    dim: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    unplug: '<path d="M7 7l10 10M9 4v4M15 4v4M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',
    scroll: '<rect x="7" y="3" width="10" height="18" rx="5"/><path d="M12 7v4"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>',
    notch: '<rect x="5" y="2.5" width="14" height="19" rx="3"/><path d="M9 5h6"/>',
    pin: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    kbd: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    keys: '<circle cx="7" cy="7" r="2"/><circle cx="17" cy="7" r="2"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/><path d="M9 7h6M7 9v6M17 9v6M9 17h6"/>',
    passkeys: '<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M7 13h.01M11 13h.01M15 13h.01M8 16h8"/>',
    more: '<circle cx="5.5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="18.5" cy="12" r="1.2"/>',
    share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.7 10.7l6.6-4.4M8.7 13.3l6.6 4.4"/>',
  };
  const svg = (k) => '<svg viewBox="0 0 24 24">' + ICON[k] + '</svg>';
  const soundBtnUp = document.getElementById('sound-toggle');
  const upClick = (sel) => () => document.querySelector(sel)?.click();
  const soundOn = () => /disable/i.test(soundBtnUp?.textContent || '');
  const groups = [
    [['home', 'Home', upClick('#bottom-row [data-btn="home"]')],
     ['apps', 'App Switcher', () => gestures['App Switcher']()],
     ['back', 'Back', () => gestures['Back']()],
     ['cc', 'Control Center', () => gestures['Control Center']()],
     ['bell', 'Notifications', () => gestures['Notifications']()],
     ['search', 'Spotlight', () => gestures['Spotlight']()],
     ['siri', 'Siri', upClick('#bottom-row [data-btn="siri"]')],
     ['pin', 'Passcode', openPasscode],
     ['kbd', 'On screen Keyboard', () => toggleKeyboard()],
     ['passkeys', 'Passkeys', togglePasskeysKeyboard],
     ['keys', () => keymapMode ? 'Close Key Mapping' : 'Game Key Mapping', () => setKeymapMode(!keymapMode)],
     ['notch', () => notchLabel(), toggleProNotch]],
    [['zin', 'Zoom in', () => pinch(0.5, 0.5, 1.8)],
     ['zout', 'Zoom out', () => pinch(0.5, 0.5, 0.5)],
     ['shot', 'Screenshot', () => fullResShot({preventDefault() {}, stopImmediatePropagation() {}})],
     ['desk', () => deskOn ? 'Exit Desktop Mode' : 'Desktop Mode', () => setDesktop(!deskOn)]],
    [['sound', () => soundOn() ? 'PC sound: on' : 'PC sound: off',
      () => { const was = soundOn(); soundBtnUp?.click();
              setTimeout(() => { refreshLabels(); if (!was && soundOn()) phoneVolumeMute(); }, 400); }],
     ['pc', 'Sound on PC only', () => phoneVolumeMute()],
     ['dim', () => dimmed ? 'Undim phone' : 'Dim phone', () => toggleDim()],
     ['auto', () => auto.wanted ? 'Automation: on' : 'Automation: off', () => setAutomation(!auto.wanted)]],
    [['plus', 'Bigger', () => resizeL(1.1)],
     ['minus', 'Smaller', () => resizeL(1 / 1.1)],
     ['scroll', () => 'Scroll speed: ' + (WHEEL_SPEEDS.find(w => w[1] === wheelSpeed) || ['Custom'])[0], () => {
       const i = WHEEL_SPEEDS.findIndex(w => w[1] === wheelSpeed);
       wheelSpeed = WHEEL_SPEEDS[(i + 1) % WHEEL_SPEEDS.length][1]; store('ext-wheel', String(wheelSpeed));
     }],
     ['refresh', 'Refresh', () => location.reload()],
     ['layout', 'Classic window', () => {
       if (sharedViewer && sharedPipWindow) { sharedPipWindow.close(); return; }
       store('ext-compact', '0'); setMenu(false); window.fitCanvasToViewport();
     }],
     ['share', () => sharing ? 'Stop sharing' : 'Share IP', toggleLanShare],
     ['unplug', 'Disconnect', () => disconnect()],
     ['min', 'Minimize', () => winCmd('min')],
     ['close', 'Quit', () => winCmd('close'), 'danger']],
  ];
  // Automation = WebDriverAgent (auto-rotate, pinch, "Sound on PC only"). While it runs iOS shows
  // "Automation Running"; holding both volume buttons on the phone also turns it off.
  const CTL = (sharedViewer ? '/__idesktop/ctl' : 'http://127.0.0.1:__CTL_PORT__') + '/automation';
  let sharing = false, sharingPublic = false, sharingWdaVideo = false, sharingAirplay = false, shareUrl = '';
  let shareAirplayName = 'iDevice iPhone';
  const shareEndpoint = () => CTL.replace('/automation', '/share');
  function refreshShareApplyButton() {
    shareDialogPublicLabel.classList.toggle('public-on', shareDialogPublicInput.checked);
    shareDialogWdaLabel.classList.toggle('wda-on', shareDialogWdaInput.checked);
    shareDialogAirplayLabel.classList.toggle('airplay-on', shareDialogAirplayInput.checked);
    const changed = shareDialogPublicInput.checked !== sharingPublic ||
      shareDialogWdaInput.checked !== sharingWdaVideo ||
      shareDialogAirplayInput.checked !== sharingAirplay;
    shareApplyButton.disabled = !sharing || !changed;
    shareApplyButton.textContent = changed ? 'Apply' : 'Applied';
    shareApplyButton.title = 'Apply access, WDA Video, and AirPlay settings. Changing access disconnects existing viewers.';
  }
  function refreshShareButton() {
    shareButton.textContent = sharing ? 'Stop sharing' : 'Share IP';
    shareButton.title = sharing ? 'Stop sharing and revoke access' : 'Share this viewer on your local network';
    shareButton.setAttribute('aria-pressed', String(sharing));
    const host = shareUrl ? new URL(shareUrl).host : '';
    shareAddress.textContent = host ? 'Sharing: ' + host : '';
    shareAddress.classList.toggle('visible', !!host && sharing && !sharedViewer);
  }
  function showShareDialog(url) {
    const address = new URL(url).origin;
    shareDialogAddress.textContent = address;
    shareLinkInput.value = url;
    const publicAccess = sharingPublic;
    shareDialogAirplayName.textContent = 'AirPlay receiver name: ' + (shareAirplayName || 'iDevice iPhone');
    shareDialogDescription.textContent = publicAccess
      ? 'Public access is enabled. Anyone who can reach this IP and port can control this device while sharing is on.'
      : 'Use this IP address and port on another device:';
    shareLinkLabel.textContent = publicAccess
      ? 'Public access link (no token)'
      : 'Access link (includes the temporary access token)';
    shareDialogPublicLabel.classList.toggle('public-on', shareDialogPublicInput.checked);
    refreshShareApplyButton();
    shareCopyStatus.textContent = '';
    if (sharePopup && !sharePopup.closed) {
      if (!shareDialog.open) shareDialog.showModal();
      sharePopup.focus();
    } else if (!sharedViewer && !shareDialog.open) {
      shareDialog.showModal();
    }
  }
  refreshShareButton();
  async function toggleLanShare() {
    let openedSharePopup = false;
    if (!sharing && compactPref()) {
      const popupResult = openSharePopup();
      if (popupResult !== true) {
        toast(popupResult === null
          ? 'Allow pop-up windows to open the sharing information'
          : 'Could not initialize the sharing information window');
        return;
      }
      openedSharePopup = true;
    }
    try {
      const response = await fetch(shareEndpoint(), {
        method: 'POST',
        body: JSON.stringify({
          enabled: !sharing,
          allow_public: shareDialogPublicInput.checked,
          allow_wda_video: shareDialogWdaInput.checked,
          allow_h264: shareDialogAirplayInput.checked,
        }),
      });
      const state = await response.json();
      if (!response.ok) throw new Error(state.error || 'The sharing request failed.');
      sharing = !!state.enabled;
      sharingPublic = !!state.public;
      sharingWdaVideo = !!state.wda_video;
      sharingAirplay = !!state.airplay;
      shareAirplayName = typeof state.airplay_name === 'string' ? state.airplay_name : 'iDevice iPhone';
      if (sharing) {
        shareDialogPublicInput.checked = sharingPublic;
        shareDialogPublicLabel.classList.toggle('public-on', sharingPublic);
        shareDialogWdaInput.checked = sharingWdaVideo;
        shareDialogWdaLabel.classList.toggle('wda-on', sharingWdaVideo);
        shareDialogAirplayInput.checked = sharingAirplay;
        shareDialogAirplayLabel.classList.toggle('airplay-on', sharingAirplay);
      } else {
        shareDialogPublicInput.checked = false;
        shareDialogWdaInput.checked = false;
        shareDialogAirplayInput.checked = false;
      }
      shareUrl = sharing && typeof state.url === 'string' ? state.url : '';
      refreshShareButton();
      refreshShareApplyButton();
      refreshLabels();
      if (sharing && shareUrl) {
        let copied = false;
        try { await navigator.clipboard.writeText(shareUrl); copied = true; } catch (e) {}
        showShareDialog(shareUrl);
        shareCopyStatus.textContent = copied
          ? 'Access link copied. Accept the self-signed HTTPS warning on the other device.'
          : 'Use Copy link below, then accept the self-signed HTTPS warning on the other device.';
      } else {
        toast(sharing ? 'LAN sharing started, but no access link was returned.' : 'LAN sharing stopped.');
      }
    } catch (e) {
      if (openedSharePopup && sharePopup) restoreSharePopup(true);
      toast('Could not change LAN sharing: ' + (e.message || e));
    }
  }
  async function applyShareAccessMode() {
    if (!sharing || shareApplyButton.disabled) return;
    const accessChanged = shareDialogPublicInput.checked !== sharingPublic;
    const wdaChanged = shareDialogWdaInput.checked !== sharingWdaVideo;
    const airplayChanged = shareDialogAirplayInput.checked !== sharingAirplay;
    shareApplyButton.disabled = true;
    try {
      const response = await fetch(shareEndpoint(), {
        method: 'POST',
        body: JSON.stringify({
          enabled: true,
          allow_public: shareDialogPublicInput.checked,
          allow_wda_video: shareDialogWdaInput.checked,
          allow_h264: shareDialogAirplayInput.checked,
        }),
      });
      const state = await response.json();
      if (!response.ok) throw new Error(state.error || 'The access setting could not be applied.');
      sharing = !!state.enabled;
      sharingPublic = !!state.public;
      sharingWdaVideo = !!state.wda_video;
      sharingAirplay = !!state.airplay;
      shareAirplayName = typeof state.airplay_name === 'string' ? state.airplay_name : 'iDevice iPhone';
      shareDialogPublicInput.checked = sharingPublic;
      shareDialogPublicLabel.classList.toggle('public-on', sharingPublic);
      shareDialogWdaInput.checked = sharingWdaVideo;
      shareDialogWdaLabel.classList.toggle('wda-on', sharingWdaVideo);
      shareDialogAirplayInput.checked = sharingAirplay;
      shareDialogAirplayLabel.classList.toggle('airplay-on', sharingAirplay);
      shareUrl = sharing && typeof state.url === 'string' ? state.url : '';
      refreshShareButton();
      refreshShareApplyButton();
      refreshLabels();
      showShareDialog(shareUrl);
      const airplayNote = airplayChanged
        ? sharingAirplay
          ? `AirPlay receiver ${shareAirplayName} is on. Browsers without HEVC will use its H.264 feed after an iPhone connects.`
          : 'AirPlay receiver is off. Browsers will use the normal HEVC stream.'
        : '';
      const wdaNote = wdaChanged
        ? sharingWdaVideo
          ? 'WDA Video support is on. The viewer can use its lower-rate feed only while Automation is already running; this will not start Automation.'
          : 'WDA Video support is off for shared viewers.'
        : '';
      if (accessChanged) {
        let copied = false;
        try { await navigator.clipboard.writeText(shareUrl); copied = true; } catch (e) {}
        shareCopyStatus.textContent = (copied
          ? 'Access setting applied. Existing viewers were disconnected; the new link was copied.'
          : 'Access setting applied. Existing viewers were disconnected; use Copy link to share the new link.') +
          (airplayNote ? ' ' + airplayNote : '') +
          (wdaNote ? ' ' + wdaNote : '');
      } else if (airplayNote || wdaNote) {
        shareCopyStatus.textContent = [airplayNote, wdaNote].filter(Boolean).join(' ');
      }
    } catch (error) {
      refreshShareApplyButton();
      const message = error.message || String(error);
      shareCopyStatus.textContent = message.includes('UxPlay was not found.')
        ? 'Could not enable AirPlay: install UxPlay with its GStreamer runtime, add uxplay.exe to PATH or set IDESKTOP_UXPLAY to its full path, then restart iDesktop and retry.'
        : 'Could not apply sharing settings: ' + message;
    }
  }
  async function refreshShareState() {
    if (sharedViewer) return;
    try {
      const response = await fetch(shareEndpoint(), {cache: 'no-store'});
      if (!response.ok) return;
      const state = await response.json();
      sharing = !!state.enabled;
      sharingPublic = !!state.public;
      sharingWdaVideo = !!state.wda_video;
      sharingAirplay = !!state.airplay;
      shareAirplayName = typeof state.airplay_name === 'string' ? state.airplay_name : 'iDevice iPhone';
      if (sharing) {
        shareDialogPublicInput.checked = sharingPublic;
        shareDialogPublicLabel.classList.toggle('public-on', sharingPublic);
        shareDialogWdaInput.checked = sharingWdaVideo;
        shareDialogWdaLabel.classList.toggle('wda-on', sharingWdaVideo);
        shareDialogAirplayInput.checked = sharingAirplay;
        shareDialogAirplayLabel.classList.toggle('airplay-on', sharingAirplay);
      } else {
        shareDialogPublicInput.checked = false;
        shareDialogWdaInput.checked = false;
        shareDialogAirplayInput.checked = false;
      }
      shareUrl = sharing && typeof state.url === 'string' ? state.url : '';
      refreshShareButton();
      refreshShareApplyButton();
      refreshLabels();
    } catch (e) {}
  }
  setTimeout(refreshShareState, 500);
  let auto = {available: false, wanted: false, running: false}, runnerStartedAt = 0;
  async function pollAutomation() {
    const prev = auto;
    try {
      auto = await (await fetch(CTL, {cache: 'no-store'})).json();
      if (prev.wanted && !auto.wanted) toast('Automation off - auto-rotate and pinch paused');
      if (!prev.running && auto.running) runnerStartedAt = Date.now();   // iOS may ask for the passcode now
    } catch (e) {}
    pills.find(p => p.icon === 'auto')?.el.classList.toggle('hidden-pill', !auto.available);
    refreshLabels();
    if (prev.available !== auto.available) window.fitCanvasToViewport();   // re-shape the controls
  }
  async function setAutomation(on) {
    try {
      auto = await (await fetch(CTL, {method: 'POST', body: JSON.stringify({on})})).json();
      toast(on ? 'Automation on - auto-rotate and pinch available' :
                 'Automation off - no overlay on the phone; auto-rotate and pinch paused');
    } catch (e) { toast('Could not reach the stream'); }
    refreshLabels();
  }
  setInterval(pollAutomation, 3000);
  setTimeout(pollAutomation, 500);
  // During a phone/FaceTime call iOS refuses to (re)start the stream (code 9022); say so on the
  // phone's screen instead of a bare "Stream offline". Upstream keeps retrying, so HD comes back
  // by itself after the call.
  const overlay = document.getElementById('offline-overlay');
  const overlayText = overlay?.querySelector('span');
  const defaultOverlay = overlayText?.textContent;
  setInterval(async () => {
    try {
      const st = await (await fetch(CTL.replace('/automation', '/status'), {cache: 'no-store'})).json();
      streamStalled = !!st.stalled; callBlocked = !!st.call_blocked;
      if (basicOn && !basicIsAirplay && !basicStarting && Date.now() - basicSrcAt > 8000 &&
          typeof st.wda_mjpeg_age === 'number' && st.wda_mjpeg_age > 8) {
        basicFrameAvailable = false;
        basic.removeAttribute('src');
        showBasic(false);
        scheduleBasicRetry();
      }
      if (!overlayText) return;
      if (st.call_blocked) {
        overlayText.textContent = 'Paused by iOS during your call - HD comes back by itself after it ends.';
        if (!lastFrame) overlay.classList.remove('hidden');
      } else if (overlayText.textContent !== defaultOverlay) {
        overlayText.textContent = defaultOverlay;
      }
    } catch (e) {}
  }, 3000);
  setTimeout(() => window.fitCanvasToViewport(), 800);   // phone shape even before the first frame

  // Upstream's viewer gives up for good if /codec keeps failing for ~10 s at startup - which it
  // does for as long as a call blocks the stream. So if this page has never shown a frame, check
  // now and then whether HD is available again and, if so, reload once to start the viewer fresh.
  const loadedAt = Date.now();
  setInterval(async () => {
    if (everDrew || disconnected || !receiverSupportsHevc || Date.now() - loadedAt < 15000) return;
    let last = 0;
    try { last = +sessionStorage.getItem('ext-boot-reload') || 0; } catch (e) {}
    if (Date.now() - last < 20000) return;                         // never loop
    try {
      const r = await fetch('/codec', {cache: 'no-store'});
      if (r.ok && (await r.json()).description) {
        try { sessionStorage.setItem('ext-boot-reload', String(Date.now())); } catch (e) {}
        location.reload();
      }
    } catch (e) {}
  }, 4000);

  // Lite mode: when HD video stops (iOS sends none during calls) and Automation is on,
  // show WebDriverAgent's MJPEG screen feed in the phone's screen instead of "Stream offline";
  // touch keeps going through the same HID path. Back to HD as soon as frames return.
  const MJPEG = sharedViewer ? '/__idesktop/mjpeg/' : 'http://127.0.0.1:__MJPEG_PORT__/';
  const basic = document.createElement('img');
  basic.id = 'ext-basic'; basic.alt = '';
  basic.style.cssText = 'position:fixed;display:none;object-fit:fill;pointer-events:none;z-index:15;background:#000';
  document.body.appendChild(basic);
  let basicOn = false, basicIsAirplay = false, streamStalled = false, callBlocked = false, basicSrcAt = 0;
  let basicRequestId = 0, basicStarting = false, basicFrameAvailable = false;
  let basicRetryDelay = 1000, basicRetryTimer = 0;
  window.__extKeymapPreviewSource = () => basicOn && basicFrameAvailable ? basic : canvas;
  // Reveal the basic feed only once its first picture has arrived (else it's just a black box);
  // until then the "paused during your call" message stays visible.
  const showBasic = (on) => { basic.style.visibility = on ? 'visible' : 'hidden';
                              document.body.classList.toggle('ext-basic-on', on);
                              const pipBody = sharedPipWindow && !sharedPipWindow.closed
                                ? sharedPipWindow.document.body : null;
                              if (pipBody) pipBody.classList.toggle('ext-basic-on', on); };
  basic.addEventListener('load', () => {
    if (!basicOn) return;
    basicStarting = false; basicFrameAvailable = true; basicRetryDelay = 1000;
    showBasic(true);
  });
  function scheduleBasicRetry() {
    if (!basicOn || basicRetryTimer) return;
    const delay = basicRetryDelay;
    basicRetryDelay = Math.min(8000, basicRetryDelay * 2);
    basicRetryTimer = setTimeout(() => {
      basicRetryTimer = 0;
      if (basicOn) startBasicFeed(basicIsAirplay);
    }, delay);
  }
  basic.addEventListener('error', () => {
    basicStarting = false; basicFrameAvailable = false;
    basic.removeAttribute('src');
    showBasic(false);
    scheduleBasicRetry();
  });
  async function startBasicFeed(useAirplay = false) {
    if (basicRetryTimer) { clearTimeout(basicRetryTimer); basicRetryTimer = 0; }
    const requestId = ++basicRequestId;
    basicSrcAt = Date.now();
    basicIsAirplay = useAirplay;
    basicStarting = true; basicFrameAvailable = false;
    if (useAirplay) {
      basic.src = AIRPLAY + '/mjpeg?t=' + basicSrcAt;
      basicStarting = false;
      return;
    }
    try {
      const response = await fetch(EXT + '/mjpeg', {method: 'POST', body: '{}'});
      if (!response.ok) throw new Error('HTTP ' + response.status);
      if (!basicOn || requestId !== basicRequestId) return;
      basicStarting = false;
      basic.src = MJPEG + '?t=' + basicSrcAt;
    } catch (error) {
      if (!basicOn || requestId !== basicRequestId) return;
      basicStarting = false;
      report('WDA MJPEG setup failed: ' + (error.message || error));
      scheduleBasicRetry();
    }
  }
  // Re-place every overlay on the phone's screen (Lite mode picture, paused, disconnected).
  // Called by the floating layout on every change, so they follow a drag frame by frame.
  let pausedShown = false;
  window.__extPlaceOverlays = () => {
    if (basicOn) placeBasic();
    if (disconnected) placeDisc();
    if (pausedShown) placeOver(paused, true);
    positionKeymap();
  };
  function placeBasic() {
    const r = canvas.getBoundingClientRect();
    Object.assign(basic.style, {left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px',
                                borderRadius: canvas.style.borderRadius || '0'});
  }
  setInterval(() => {
    const quiet = Date.now() - lastDrawAt;
    const useAirplayForThisBrowser = hevcSupportChecked && !receiverSupportsHevc && airplayReceiverEnabled;
    const needsWdaForAirplayFallback = useAirplayForThisBrowser && !airplayHasFrame;
    const sharedWdaVideoAllowed = !sharedViewer || auto.share_wda_video;
    const useWdaForAirplayFallback =
      needsWdaForAirplayFallback && auto.running && sharedWdaVideoAllowed;
    if (useAirplayForThisBrowser && airplayHasFrame) {
      if (!basicOn || !basicIsAirplay) {
        basicOn = true;
        basic.style.display = 'block'; showBasic(false);
        startBasicFeed(true);
      }
    } else if (basicOn && basicIsAirplay &&
               (!useAirplayForThisBrowser || !airplayHasFrame)) {
      basicOn = false; basicRequestId++; basicFrameAvailable = false;
      basic.removeAttribute('src');
      basic.style.display = 'none'; showBasic(false);
    }
    if (useWdaForAirplayFallback && !basicOn && document.visibilityState === 'visible') {
      basicOn = true;
      basic.style.display = 'block'; showBasic(false);
      startBasicFeed();
      toast('AirPlay has no picture - using the lower-rate Automation feed');
    }
    // A still screen also sends no frames; only fall back when the server saw a real stall/call.
    if (!airplayReceiverEnabled && !basicOn && quiet > 3000 && streamStalled && auto.running &&
        sharedWdaVideoAllowed &&
        document.visibilityState === 'visible') {
      basicOn = true;
      basic.style.display = 'block'; showBasic(false);
      startBasicFeed();
      toast('HD paused by iOS during the call - Lite mode: still live and controllable, at a lower frame rate');
    } else if (basicOn && !basicIsAirplay && (!auto.running ||
               (!needsWdaForAirplayFallback && (quiet < 1500 || !streamStalled)))) {
      basicOn = false; basicRequestId++; basicFrameAvailable = false;
      if (basicRetryTimer) { clearTimeout(basicRetryTimer); basicRetryTimer = 0; }
      basic.removeAttribute('src');               // closes the MJPEG connection
      basic.style.display = 'none'; showBasic(false);
    }
    if (basicOn) {
      placeBasic();
      // Chromium doesn't reliably fire 'load' for an MJPEG stream; a decoded picture has a size.
      if (basic.naturalWidth > 0) {
        basicFrameAvailable = true; basicStarting = false; basicRetryDelay = 1000;
        showBasic(true);
      } else if (!basicStarting && !basicRetryTimer && Date.now() - basicSrcAt > 8000) {
        startBasicFeed(basicIsAirplay);
      }
    }
    if (disconnected) placeDisc();   // follows the phone when it's dragged
    const basicShowing = basicOn && basicFrameAvailable && basic.style.visibility === 'visible';
    const showPaused = !disconnected && (
      (useAirplayForThisBrowser && !airplayHasFrame && !basicShowing) ||
      (streamStalled && quiet > 3000 && !basicShowing)
    );
    if (showPaused) {
      paused.textContent = useAirplayForThisBrowser && !airplayHasFrame
        ? useWdaForAirplayFallback
          ? 'AirPlay has no picture. Starting the lower-rate Automation feed…'
          : 'Waiting for AirPlay. Select this PC from Screen Mirroring on your iPhone.' +
           (sharedViewer && auto.running && !auto.share_wda_video
             ? ' Enable WDA Video support in the host Share IP settings for a lower-rate fallback.'
             : auto.available && !auto.running
               ? ' Or turn on Automation in the controls for a lower-rate fallback.' : '')
        : callBlocked
        ? 'Paused by iOS during your call. HD comes back by itself after it ends.' +
          (sharedViewer && auto.running && !auto.share_wda_video
           ? ' Enable WDA Video support in the host Share IP settings for a lower-rate feed.' :
           auto.available && !auto.running ? ' Turn on Automation (in the controls) to keep using it in Lite mode meanwhile.' :
           auto.running ? ' Switching to Lite mode…' : '')
        : 'Reconnecting to the screen…';
    }
    pausedShown = showPaused;
    placeOver(paused, showPaused);
  }, 1000);
  // ---- Passcode keypad. iOS hides passcode keypads from screen capture (the "Enable UI
  // Automation" prompt, the lock screen), so the mirror shows the prompt but no keys. This keypad
  // types the digits as keyboard keys instead, which iOS accepts there, wherever its own keys are.
  // It opens by itself only when a passcode is really wanted: once, when Automation's runner has
  // just started and WebDriverAgent hasn't answered for a few seconds (that's the prompt), and on
  // the first click on the mirror while the phone is locked (Automation reports that).
  const HID_DIGIT = {1: 0x1E, 2: 0x1F, 3: 0x20, 4: 0x21, 5: 0x22, 6: 0x23, 7: 0x24, 8: 0x25, 9: 0x26, 0: 0x27};
  const HID_ENTER = 0x28, HID_BACKSPACE = 0x2A, HID_SHIFT = 0xE1, HID_SPACE = 0x2C;
  const HID_CHARACTER_MAP = {
    ...Object.fromEntries([...('abcdefghijklmnopqrstuvwxyz')].map((character, index) =>
      [character, [0x04 + index, false]])),
    ...Object.fromEntries(Object.entries(HID_DIGIT).map(([character, usage]) => [String(character), [usage, false]])),
    ',': [0x36, false], '<': [0x36, true], '.': [0x37, false], '>': [0x37, true],
    '/': [0x38, false], '?': [0x38, true], ';': [0x33, false], ':': [0x33, true],
    "'": [0x34, false], '"': [0x34, true], '[': [0x2F, false], '{': [0x2F, true],
    ']': [0x30, false], '}': [0x30, true], [String.fromCharCode(92)]: [0x31, false], '|': [0x31, true],
    '`': [0x35, false], '~': [0x35, true], '-': [0x2D, false], '_': [0x2D, true],
    '=': [0x2E, false], '+': [0x2E, true], '!': [0x1E, true], '@': [0x1F, true],
    '#': [0x20, true], '$': [0x21, true], '%': [0x22, true], '^': [0x23, true],
    '&': [0x24, true], '*': [0x25, true], '(': [0x26, true], ')': [0x27, true],
  };
  function passkeysKeyReport(character, shifted) {
    if (!Object.hasOwn(HID_CHARACTER_MAP, character)) throw new Error('Unsupported keyboard character');
    const entry = HID_CHARACTER_MAP[character];
    const [usage, needsShift] = entry;
    return shifted || needsShift ? [HID_SHIFT, usage] : [usage];
  }
  function sendPasskeysCharacter(character, shifted) {
    const usages = passkeysKeyReport(character, shifted);
    return usages.includes(HID_SHIFT)
      ? hidKeys([HID_SHIFT], false).then(() => hidKeys(usages))
      : hidKeys(usages);
  }
  const pin = document.createElement('div');
  pin.id = 'ext-pin';
  pin.style.cssText = 'position:fixed;display:none;z-index:17;background:rgba(12,12,14,.94);color:#fff;' +
    'flex-direction:column;align-items:center;justify-content:center;gap:18px;font:15px system-ui;box-sizing:border-box';
  pin.innerHTML =
    '<div style="font-weight:600;font-size:16px">Type your iPhone passcode</div>' +
    '<div style="color:#9a9aa2;font-size:12px;max-width:80%;text-align:center;line-height:1.4">' +
    'iOS hides its keypad from mirroring. These keys type on the phone (or use your PC keyboard). ' +
    'Codes longer than 6 digits: press Done at the end.</div>' +
    '<button class="btn" data-k="wake" title="Presses Home: on the lock screen that opens the Enter Passcode screen">' +
    "Passcode screen not up yet? Show it</button>" +
    '<div id="ext-pin-dots" style="height:12px;letter-spacing:6px;font-size:20px;line-height:12px"></div>' +
    '<div id="ext-pin-keys" style="display:grid;grid-template-columns:repeat(3,64px);gap:14px 22px"></div>' +
    '<div style="display:flex;gap:28px">' +
    '<button class="btn" data-k="close">Close</button><button class="btn" data-k="del">Delete</button>' +
    '<button class="btn" data-k="ok">Done</button></div>';
  document.body.appendChild(pin);
  const pinKeys = pin.querySelector('#ext-pin-keys'), pinDots = pin.querySelector('#ext-pin-dots');
  for (const d of [1, 2, 3, 4, 5, 6, 7, 8, 9, null, 0, null]) {
    const k = document.createElement('div');
    if (d !== null) {
      k.textContent = d; k.dataset.k = d;
      k.style.cssText = 'width:64px;height:64px;border-radius:50%;background:#2c2c31;display:flex;align-items:center;' +
        'justify-content:center;font-size:26px;cursor:pointer;user-select:none';
    }
    pinKeys.appendChild(k);
  }
  let pinShown = false, pinAuto = false, pinDismissedAt = 0, pinCount = 0, wdaOk = false, autoWaitSince = 0;
  let phoneLocked = false, lockDismissed = false, typedAt = 0, holdUntil = 0, pinShownAt = 0, promptFor = -1;
  // Keys go out strictly one after another: two quick clicks must not overlap (key A down, key B
  // down, both up), which iOS can read as one key and the code comes out short.
  let keyChain = Promise.resolve();
  function hidKeys(usages, releaseAfter = true) {
    keyChain = keyChain.then(async () => {
      let failure = null;
      for (const reportUsages of releaseAfter ? [usages, []] : [usages]) {
        try {
          const response = await fetch('/key', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                body: JSON.stringify({usages: reportUsages})});
          if (!response.ok) throw new Error('HTTP ' + response.status);
        } catch (error) {
          failure = failure || error;
        }
        await sleep(30);
      }
      if (failure) throw failure;
    }).catch((error) => {
      report('Keyboard input failed: ' + (error.message || error));
      toast('Could not send keyboard input');
    });
    return keyChain;
  }
  const hidKey = (usage) => hidKeys([usage]);
  function showPin(on, auto = false) {
    if (on && !pinShown) pinShownAt = Date.now();
    pinShown = on; pinAuto = on && auto;
    if (!on) { pinCount = 0; pinDots.textContent = ''; }
    placeOver(pin, on);
  }
  async function wakePasscodeScreen() {
    try {
      const response = await fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                               body: JSON.stringify({name: 'home', state: 'press'})});
      if (!response.ok) throw new Error('HTTP ' + response.status);
      pinCount = 0; pinDots.textContent = '';
    } catch (error) {
      report('Could not show the iPhone passcode screen: ' + (error.message || error));
      toast('Could not show the iPhone passcode screen');
    }
  }
  function openPasscode() {
    const needsPasscode = phoneLocked || (auto.wanted && auto.running && !wdaOk);
    showPin(true, needsPasscode);
  }
  pin.addEventListener('pointerdown', async (e) => {
    const k = e.target.dataset && e.target.dataset.k;
    if (k === undefined) return;
    e.preventDefault(); e.stopPropagation();
    if (Date.now() - pinShownAt < 500) return;   // a click meant for the screen as the keypad appeared
    if (k === 'wake') {
      await wakePasscodeScreen(); return;
    }
    if (k === 'close') { pinDismissedAt = Date.now(); if (phoneLocked) lockDismissed = true; showPin(false); return; }
    if (k === 'del') { pinCount = Math.max(0, pinCount - 1); pinDots.textContent = '•'.repeat(pinCount); await hidKey(HID_BACKSPACE); return; }
    // After a code goes in, give iOS time to check it (and our lock poll time to catch up) before
    // the keypad may open again - otherwise it pops back up over a phone that's unlocking.
    if (k === 'ok') { holdUntil = Date.now() + 6000; pinCount = 0; await hidKey(HID_ENTER); showPin(false); return; }
    e.target.style.background = '#4a4a52'; setTimeout(() => { e.target.style.background = '#2c2c31'; }, 120);
    // First digit of a code: clear whatever is already in the phone's passcode field first (taps
    // on the mirror land on iOS's hidden keys, so stray clicks type digits nobody sees).
    const fresh = pinCount === 0;
    pinCount++; pinDots.textContent = '•'.repeat(pinCount); typedAt = Date.now();
    if (fresh) for (let i = 0; i < 12; i++) hidKey(HID_BACKSPACE);
    await hidKey(HID_DIGIT[k]);
  });
  { const prev = window.__extPlaceOverlays;
    window.__extPlaceOverlays = () => { prev?.(); if (pinShown) placeOver(pin, true); }; }
  // Locked phone: the first click on the mirror opens the keypad instead of tapping the lock screen
  // (that's someone wanting in). After Close, clicks reach the lock screen until the next lock.
  window.addEventListener('pointerdown', (e) => {
    if (e.target !== canvas || e.button !== 0 || !phoneLocked || pinShown || lockDismissed) return;
    e.preventDefault(); e.stopImmediatePropagation();
    showPin(true, true);
  }, true);
  setInterval(() => {
    // Automation's runner just started and WebDriverAgent isn't answering: iOS is most likely
    // waiting for the passcode to "Enable UI Automation". Only then, and once per start - a slow or
    // stuck WebDriverAgent later on is not a passcode prompt.
    if (auto.wanted && auto.running && !wdaOk) autoWaitSince = autoWaitSince || Date.now();
    else autoWaitSince = 0;
    if (!pinShown && autoWaitSince && Date.now() - autoWaitSince > 7000 && promptFor !== runnerStartedAt &&
        Date.now() - runnerStartedAt < 90000 && Date.now() > holdUntil) {
      promptFor = runnerStartedAt; showPin(true, true);
    }
    const now = Date.now();
    if (!phoneLocked) lockDismissed = false;
    // iOS checks a full code by itself (no Done needed): a pause after 4+ digits means it went in.
    // iOS submits 4- and 6-digit codes by itself; longer (custom) codes need Done / Enter. A long
    // pause right after 4 or 6 digits means iOS checked it: if the phone is still locked it was
    // wrong, so start the dots over. Any other length waits for Done (which also resets them).
    if (pinShown && (pinCount === 4 || pinCount === 6) && now - typedAt > 4000) { pinCount = 0; pinDots.textContent = ''; }
    if (pinShown && pinAuto && wdaOk && !phoneLocked) showPin(false);   // prompt answered / unlocked
    if (pinShown) placeOver(pin, true);
  }, 1000);
  // iOS doesn't report keyboard visibility, so this indicator reflects toggles sent from iDesktop.
  const toggleKeyboard = async () => {
    try {
      const response = await fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                               body: JSON.stringify({name: 'keyboard'})});
      if (!response.ok) throw new Error('HTTP ' + response.status);
      keyboardToggleOn = !keyboardToggleOn;
      refreshKeyboardToggle();
      toast(keyboardToggleOn ? 'On-screen keyboard assumed on' : 'On-screen keyboard assumed off');
    } catch (error) {
      report('Could not toggle the iPhone on-screen keyboard: ' + (error.message || error));
      toast('Could not toggle the iPhone on-screen keyboard');
    }
  };
  const passkeysKeyboard = document.createElement('section');
  passkeysKeyboard.id = 'ext-passkeys';
  passkeysKeyboard.setAttribute('aria-label', 'Passkeys custom keyboard');
  passkeysKeyboard.innerHTML =
    '<div id="ext-passkeys-head"><button type="button" aria-label="Hide custom keyboard">Hide</button></div>' +
    '<div id="ext-passkeys-rows"></div>';
  document.body.appendChild(passkeysKeyboard);
  const passkeysRows = passkeysKeyboard.querySelector('#ext-passkeys-rows');
  let passkeysShown = false, passkeysSymbols = false, passkeysShift = false, passkeysCapsLock = false;
  let lastShiftTapAt = 0;
  const alphaRows = [
    [...'qwertyuiop'].map((value) => ({label: value, value})),
    [...'asdfghjkl'].map((value) => ({label: value, value})),
    [
      {label: '⇧', aria: 'Shift', action: 'shift', actionClass: true},
      ...[...'zxcvbnm'].map((value) => ({label: value, value})),
      {label: '⌫', aria: 'Backspace', action: 'backspace', actionClass: true},
    ],
    [
      {label: '123', action: 'symbols', actionClass: true},
      {label: ',', value: ','},
      {label: ' ', aria: 'Space', value: ' ', actionClass: true, space: true},
      {label: '.', value: '.'},
      {label: '↵', aria: 'Return', action: 'enter', actionClass: true},
    ],
  ];
  const symbolRows = [
    [...'1234567890'].map((value) => ({label: value, value})),
    [
      ...['-', '/', ':', ';', '(', ')', '$', '&', '@', '"'].map((value) => ({label: value, value})),
    ],
    [
      {label: '#+=', action: 'moreSymbols', actionClass: true},
      ...['.', ',', '?', '!', "'"].map((value) => ({label: value, value})),
      {label: '⌫', aria: 'Backspace', action: 'backspace', actionClass: true},
    ],
    [
      {label: 'ABC', action: 'letters', actionClass: true},
      {label: ' ', aria: 'Space', value: ' ', actionClass: true, space: true},
      {label: '↵', aria: 'Return', action: 'enter', actionClass: true},
    ],
  ];
  const moreSymbolRows = [
    ['[', ']', '{', '}', '#', '%', '^', '*', '+', '='].map((value) => ({label: value, value})),
    ['_', String.fromCharCode(92), '|', '~', '<', '>', '-', ':', ';', '/']
      .map((value) => ({label: value, value})),
    [
      {label: '123', action: 'primarySymbols', actionClass: true},
      ...['.', ',', '?', '!', "'"].map((value) => ({label: value, value})),
      {label: '⌫', aria: 'Backspace', action: 'backspace', actionClass: true},
    ],
    [
      {label: 'ABC', action: 'letters', actionClass: true},
      {label: ' ', aria: 'Space', value: ' ', actionClass: true, space: true},
      {label: '↵', aria: 'Return', action: 'enter', actionClass: true},
    ],
  ];
  let passkeysMoreSymbols = false;
  function togglePasskeysShift(now) {
    if (now === undefined) now = Date.now();
    if (passkeysCapsLock) {
      passkeysCapsLock = false;
      passkeysShift = false;
      lastShiftTapAt = 0;
      return;
    }
    if (passkeysShift && lastShiftTapAt && now - lastShiftTapAt <= 500) {
      passkeysCapsLock = true;
      lastShiftTapAt = 0;
      return;
    }
    passkeysShift = !passkeysShift;
    lastShiftTapAt = passkeysShift ? now : 0;
  }
  function clearPasskeysShift() {
    passkeysShift = false;
    passkeysCapsLock = false;
    lastShiftTapAt = 0;
  }
  function passkeysKeyboardHeight(screenHeight) {
    return Math.round(Math.min(280, Math.max(160, screenHeight * 0.44)));
  }
  function positionPasskeysKeyboard() {
    if (!passkeysShown) return;
    const r = canvas.getBoundingClientRect();
    const height = Math.min(r.height, passkeysKeyboardHeight(r.height));
    Object.assign(passkeysKeyboard.style, {
      position: 'fixed',
      left: r.left + 'px',
      top: r.bottom - height + 'px',
      width: r.width + 'px',
      height: height + 'px',
      margin: '0',
      borderRadius: getComputedStyle(canvas).borderRadius || '0',
    });
  }
  function passkeysKeyButton(key) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'ext-passkeys-key' +
      (key.actionClass ? ' action' : '') + (key.space ? ' space' : '');
    const isLetter = typeof key.value === 'string' && /^[a-z]$/i.test(key.value);
    const label = passkeysShift && isLetter ? key.value.toUpperCase() : key.label;
    button.textContent = label;
    button.setAttribute('aria-label', key.action === 'shift'
      ? passkeysCapsLock ? 'Caps Lock on' : passkeysShift ? 'Shift on' : 'Shift off' : key.aria || label);
    if (key.action === 'shift') {
      button.setAttribute('aria-pressed', String(passkeysShift));
      button.classList.toggle('caps-lock', passkeysCapsLock);
    }
    button.addEventListener('click', async (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (key.action === 'shift') {
        togglePasskeysShift();
        renderPasskeysKeyboard();
      } else if (key.action === 'symbols') {
        passkeysSymbols = true;
        passkeysMoreSymbols = false;
        clearPasskeysShift();
        renderPasskeysKeyboard();
      } else if (key.action === 'letters') {
        passkeysSymbols = false;
        passkeysMoreSymbols = false;
        clearPasskeysShift();
        renderPasskeysKeyboard();
      } else if (key.action === 'primarySymbols') {
        passkeysSymbols = true;
        passkeysMoreSymbols = false;
        clearPasskeysShift();
        renderPasskeysKeyboard();
      } else if (key.action === 'moreSymbols') {
        passkeysSymbols = true;
        passkeysMoreSymbols = true;
        clearPasskeysShift();
        renderPasskeysKeyboard();
      } else if (key.action === 'backspace') {
        await hidKey(HID_BACKSPACE);
      } else if (key.action === 'enter') {
        await hidKey(HID_ENTER);
      } else if (key.value === ' ') {
        await hidKey(HID_SPACE);
      } else if (key.value) {
        const character = /^[a-z]$/i.test(key.value) ? key.value.toLowerCase() : key.value;
        await sendPasskeysCharacter(character, passkeysShift);
        if (passkeysShift && !passkeysCapsLock) {
          passkeysShift = false;
          lastShiftTapAt = 0;
          renderPasskeysKeyboard();
        }
      }
    });
    return button;
  }
  function renderPasskeysKeyboard() {
    const rows = passkeysMoreSymbols ? moreSymbolRows : passkeysSymbols ? symbolRows : alphaRows;
    passkeysRows.replaceChildren(...rows.map((keys) => {
      const row = document.createElement('div');
      row.className = 'ext-passkeys-row';
      for (const key of keys) row.appendChild(passkeysKeyButton(key));
      return row;
    }));
    positionPasskeysKeyboard();
  }
  function togglePasskeysKeyboard() {
    passkeysShown = !passkeysShown;
    passkeysKeyboard.classList.toggle('open', passkeysShown);
    if (passkeysShown) {
      if (!sharedPipLayout) document.body.appendChild(passkeysKeyboard);
      renderPasskeysKeyboard();
    }
    window.fitCanvasToViewport();
  }
  function hidePasskeysKeyboard() {
    passkeysShown = false;
    passkeysKeyboard.classList.remove('open');
    clearPasskeysShift();
    window.fitCanvasToViewport();
  }
  passkeysKeyboard.querySelector('#ext-passkeys-head button')
    .addEventListener('click', hidePasskeysKeyboard);
  window.addEventListener('resize', () => { if (passkeysShown) positionPasskeysKeyboard(); });
  window.visualViewport?.addEventListener('resize', () => { if (passkeysShown) positionPasskeysKeyboard(); });
  { const prev = window.__extPlaceOverlays;
    window.__extPlaceOverlays = () => { prev?.(); if (passkeysShown) positionPasskeysKeyboard(); }; }
  // Buttons that only work while Automation (WebDriverAgent) runs: shown dimmed when it's off.
  const NEEDS_AUTO = new Set(['zin', 'zout']);
  // Dim the phone's own screen (keyboard brightness keys); the captured picture isn't affected.
  let dimmed = stored('ext-dim') === '1';
  async function press(name, n) {
    for (let i = 0; i < n; i++) {
      await fetch('/button', {method: 'POST', headers: {'Content-Type': 'application/json'},
                              body: JSON.stringify({name})}).catch(() => {});
      await sleep(60);
    }
  }
  // Mute the phone without sending a volume-up press afterward. iOS may also mute the mirrored PC
  // audio at zero; do not raise the phone volume again after reaching mute.
  let volBusy = false;
  async function phoneVolumeMute() {
    if (volBusy) return; volBusy = true;
    try {
      await press('volume-down', 17);
      toast('iPhone volume muted. iOS may also mute audio mirrored to this PC.');
    } finally { volBusy = false; }
  }
  async function toggleDim() {
    dimmed = !dimmed; store('ext-dim', dimmed ? '1' : '0'); refreshLabels();
    if (dimmed) { await press('brightness-down', 16); toast('Phone screen dimmed - the mirror stays bright'); }
    else { await press('brightness-up', 8); toast('Phone screen back to medium brightness'); }
  }
  // Disconnect: the stream process ends (phone released); the launcher keeps this window and
  // waits for Reconnect, which goes through the helper because the stream server is gone.
  const disc = document.createElement('div');
  disc.id = 'ext-disc';
  disc.innerHTML = '<div>Disconnected from your iPhone</div><button class="btn" type="button">Reconnect</button>';
  disc.style.cssText = 'position:fixed;display:none;z-index:16;background:#000;color:#ddd;font:14px system-ui;' +
    'flex-direction:column;align-items:center;justify-content:center;gap:14px;text-align:center';
  document.body.appendChild(disc);
  let disconnected = false;
  // Our own "paused" screen: iOS blocks HD during calls; upstream's offline box only shows by its
  // own rules (not once video has played), so the call message could stay invisible.
  const paused = document.createElement('div');
  paused.id = 'ext-paused';
  paused.style.cssText = disc.style.cssText.replace('z-index:16', 'z-index:14') + ';padding:24px;box-sizing:border-box;line-height:1.45';
  document.body.appendChild(paused);
  function placeOver(el, show) {
    const r = canvas.getBoundingClientRect();
    Object.assign(el.style, {left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px',
                             borderRadius: canvas.style.borderRadius || '0', display: show ? 'flex' : 'none'});
  }
  function placeDisc() {
    const r = canvas.getBoundingClientRect();
    Object.assign(disc.style, {left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px',
                               borderRadius: canvas.style.borderRadius || '0', display: disconnected ? 'flex' : 'none'});
  }
  async function disconnect() {
    disconnected = true; setMenu(false); placeDisc();
    disc.querySelector('div').textContent = 'Disconnected from your iPhone';
    try { await fetch(CTL.replace('/automation', '/disconnect'), {method: 'POST', body: '{}'}); } catch (e) {}
  }
  disc.querySelector('button').addEventListener('click', async () => {
    disc.querySelector('div').textContent = 'Reconnecting…';
    try { await fetch(EXT + '/reconnect', {method: 'POST', body: '{}'}); } catch (e) {}
    for (let i = 0; i < 90; i++) {           // wait for the stream server to come back, then reload
      await sleep(1000);
      // Any answer from the page itself means the stream server is back (/codec may still be
      // failing, e.g. during a call, until the video starts).
      try { if ((await fetch('/', {cache: 'no-store'})).ok) { location.reload(); return; } } catch (e) {}
    }
    disc.querySelector('div').textContent = "Couldn't reconnect - is the iPhone nearby and unlocked?";
  });
  window.addEventListener('resize', () => { if (disconnected) placeDisc(); });
  const pills = [];
  // Hover help (also in the README's "Floating controls" table).
  const TIPS = {
    home: 'Go to the home screen (or middle-click the screen, Ctrl+H)',
    back: 'Swipe in from the left edge - "back" in most apps',
    cc: 'Swipe down from the top-right corner',
    bell: 'Swipe down from the top-left: notifications',
    search: 'Swipe down on the home screen: search',
    siri: 'Hold the side button for Siri (Ctrl+S)',
    pin: 'Open the custom passcode keypad. Does not read or save your code',
    kbd: "Show or hide the iPhone's built-in on-screen keyboard",
    passkeys: 'Open a custom keyboard for typing into the focused iPhone field; it does not access saved Apple Passkeys',
    zin: 'Two-finger zoom in at the screen centre (or Ctrl + mouse wheel). Needs Automation',
    zout: 'Two-finger zoom out (or Ctrl + mouse wheel). Needs Automation',
    shot: 'Save a full-resolution screenshot to Downloads (Ctrl+P)',
    desk: 'Extra-small text on the phone: denser, iPad-like layouts. Click again to restore your text size',
    sound: "Play the phone's sound through this PC (on/off). Uses AirPlay audio while AirPlay is connected. Turning it on also sets the iPhone volume to 0%; iOS may mute the mirrored audio too",
    pc: 'Set the iPhone volume to 0%. iOS may also mute the audio mirrored to this PC ' +
        '(done automatically whenever PC sound is turned on)',
    notch: notchTip(),
    apps: 'Open the App Switcher (or double-click the bar under the phone)',
    auto: 'WebDriverAgent helper: auto-rotate, pinch zoom, and Lite mode during calls. ' +
          'While on, iOS shows "Automation Running" (holding both volume buttons on the phone also turns it off)',
    plus: 'Make the phone bigger (Ctrl+Up)', minus: 'Make the phone smaller (Ctrl+Down)',
    scroll: 'How far one mouse-wheel notch scrolls the phone: click to cycle Slowest / Slow / Normal / Fast / Fastest',
    refresh: 'Reload the viewer and reconnect the picture - if it ever looks frozen (also F5)',
    layout: 'Switch to the normal window with toolbar, accessibility and clipboard panels',
    share: 'Share interactive viewer access over HTTPS on your local network. Stop sharing to revoke the link.',
    dim: 'Turn the screen of the phone itself down to minimum brightness - the mirror here stays bright. ' +
         'For near-black, also set Settings > Accessibility > Display & Text Size > Reduce White Point',
    unplug: 'Stop mirroring and release the phone (the "Automation Running" notice goes away too). ' +
            'The phone stays on your desktop with a Reconnect button',
    min: 'Minimize iDesktop', close: 'Close iDesktop',
  };
  groups.forEach((g, gi) => {
    const visible = sharedViewer ? g.filter(([icon]) => !['share', 'min', 'close'].includes(icon)) : g;
    visible.forEach(([icon, label, fn, cls], i) => {
      const el = document.createElement('div'); el.className = 'ext-pill' + (cls ? ' ' + cls : '');
      if (TIPS[icon]) el.title = TIPS[icon];
      el.innerHTML = svg(icon) + '<span></span>';
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        if (NEEDS_AUTO.has(icon) && !auto.running) {
          toast(auto.available ? 'Needs Automation - turn on "Automation" in this menu first'
                               : 'Needs the optional WebDriverAgent extra (see the README)');
          return;
        }
        fn(); setTimeout(refreshLabels, 60);
      });
      extCtl.appendChild(el); pills.push({el, label, icon, gap: gi > 0 && i === 0});
    });
  });
  function refreshLabels() {
    for (const p of pills) {
      p.el.querySelector('span').textContent = typeof p.label === 'function' ? p.label() : p.label;
      if (p.icon === 'sound') p.el.classList.toggle('on', soundOn());
      if (p.icon === 'notch') {
        p.el.classList.toggle('on', proNotch);
        p.el.title = notchTip();
      }
      if (p.icon === 'desk') p.el.classList.toggle('on', deskOn);
      if (p.icon === 'keys') p.el.classList.toggle('on', keymapMode);
      if (p.icon === 'auto') p.el.classList.toggle('on', auto.wanted);
      if (p.icon === 'dim') p.el.classList.toggle('on', dimmed);
      if (p.icon === 'share') p.el.classList.toggle('on', sharing);
      p.el.classList.toggle('needs-auto', NEEDS_AUTO.has(p.icon) && !auto.running);
    }
    refreshKeyboardToggle();
  }
  function refreshKeyboardToggle() {
    const pressed = String(keyboardToggleOn);
    const title = keyboardToggleOn
      ? 'On screen Keyboard: assumed on. Click to toggle off. Toggling it on the iPhone may desynchronize this indicator.'
      : 'On screen Keyboard: assumed off. Click to toggle on. Toggling it on the iPhone may desynchronize this indicator.';
    if (onScreenKeyboardButton) {
      onScreenKeyboardButton.classList.toggle('ext-toggle-on', keyboardToggleOn);
      onScreenKeyboardButton.setAttribute('aria-pressed', pressed);
      onScreenKeyboardButton.title = title;
    }
    const pill = pills.find((item) => item.icon === 'kbd');
    if (pill) {
      pill.el.classList.toggle('on', keyboardToggleOn);
      pill.el.setAttribute('aria-pressed', pressed);
      pill.el.title = title;
    }
  }
  refreshKeyboardToggle();
  const fab = document.createElement('div'); fab.className = 'ext-fab'; fab.title = 'Controls (Ctrl+M)';
  fab.innerHTML = svg('more'); extCtl.appendChild(fab);
  const pinFab = document.createElement('div'); pinFab.className = 'ext-fab';
  if (!sharedViewer) extCtl.appendChild(pinFab);
  let pinOn = true, compactOn = false;
  const updatePinButton = () => {
    const enabled = compactOn;
    pinFab.classList.toggle('disabled', !enabled);
    pinFab.setAttribute('aria-disabled', enabled ? 'false' : 'true');
    pinFab.classList.toggle('on', pinOn);
    pinFab.title = enabled
      ? (pinOn ? 'Always on top: on (click to turn off)' : 'Always on top: off (click to turn on)')
      : 'Pin to window is available in Floating Phone mode';
    pinFab.setAttribute('aria-label', pinFab.title);
    pinFab.innerHTML = svg(pinOn ? 'pinWindowOn' : 'pinWindowOff');
  };
  updatePinButton();
  pinFab.addEventListener('click', async (e) => {
    e.stopPropagation();
    if (!compactOn) return;
    const next = !pinOn;
    if (!await winCmd(next ? 'pin-on' : 'pin-off')) {
      report('Could not change the iDesktop pin setting.');
      return;
    }
    pinOn = next;
    updatePinButton();
  });
  pinStatus().then(enabled => {
    if (typeof enabled === 'boolean') { pinOn = enabled; updatePinButton(); }
  });
  const minFab = document.createElement('div'); minFab.className = 'ext-fab';
  minFab.title = 'Minimize iDesktop'; minFab.setAttribute('aria-label', minFab.title);
  minFab.innerHTML = svg('min');
  if (!sharedViewer) extCtl.appendChild(minFab);
  minFab.addEventListener('click', (e) => { e.stopPropagation(); winCmd('min'); });
  fab.addEventListener('click', (e) => { e.stopPropagation(); setMenu(!menuOpen); });
  { const b = document.createElement('button'); b.className = 'btn'; b.id = 'ext-to-compact';
    if (sharedViewer) {
      sharedPipButton = b; b.textContent = 'Floating Phone';
      const canPip = isMobileBrowser()
        ? supportsCanvasPictureInPicture()
        : !!window.documentPictureInPicture?.requestWindow ||
          typeof window.open === 'function' || supportsCanvasPictureInPicture();
      b.title = canPip
        ? 'Open the mirror and phone tools in a floating window'
        : 'Picture in Picture is not supported by this browser';
      b.disabled = !canPip;
      b.addEventListener('click', toggleSharedPictureInPicture);
      row.prepend(b);
    } else {
      b.textContent = 'Floating Phone';
      b.title = 'Just the phone, floating on the desktop (Ctrl+M for controls)';
      b.addEventListener('click', () => { store('ext-compact', '1'); window.fitCanvasToViewport(); });
      row.appendChild(b);
    }
  }
  notchButton = document.createElement('button');
  notchButton.className = 'btn';
  notchButton.addEventListener('click', toggleProNotch);
  row.appendChild(notchButton);
  updateNotchState();

  let menuOpen = false;
  function setMenu(on) {
    menuOpen = on; fab.innerHTML = svg(on ? 'close' : 'more');
    refreshLabels(); window.fitCanvasToViewport();
  }
  function resizeL(f) {
    const cur = parseFloat(stored('ext-L')) || Math.min(screen.availHeight * 0.9, 1000);
    store('ext-L', String(Math.round(cur * f))); window.fitCanvasToViewport();
    if (lastFrame) { try { window.drawFrame(lastFrame); } catch (e) {} }
  }
  let layoutBusy = false, layoutNext = null, layoutSent = '', layoutWanted = '';
  async function postLayout(spec) {
    if (sharedViewer) return;
    const s = JSON.stringify(spec); layoutWanted = s;
    if (s === layoutSent && !layoutNext) return;
    layoutNext = s;
    if (layoutBusy) return; layoutBusy = true;
    try {
      while (layoutNext) {
        const b = layoutNext; layoutNext = null;
        let ok = false;
        try { const r = await fetch(EXT + '/window/layout', {method: 'POST', body: b});
              ok = r.ok; if (!ok) report('window layout: ' + await r.text()); } catch (e) {}
        if (ok) layoutSent = b;
        else setTimeout(() => { if (layoutWanted === b && layoutSent !== b) postLayout(JSON.parse(b)); }, 1500);  // helper (re)starting
      }
    } finally { layoutBusy = false; }
  }
  const place = (el, x, y, w, h, r) => Object.assign(el.style, {left: x + 'px', top: y + 'px', width: w + 'px',
                                                                  height: h + 'px', borderRadius: r + 'px'});
  // Called first thing by fitCanvasToViewport; true when it handled the layout.
  function compactLayout() {
    const big = document.body.classList.contains('ext-big');
    const want = compactPref() && !big;
    const dpr = window.devicePixelRatio || 1;
    if (want !== compactOn) {
      compactOn = want; document.body.classList.toggle('ext-compact', want);
      updatePinButton();
      if (want) {
        document.body.appendChild(passkeysKeyboard);
        moveInto(canvas, extBezel); moveInto(frameNotch, extBezel);
        moveInto(document.getElementById('offline-overlay'), extBezel);
        for (const hw of document.querySelectorAll('#device-frame .hw')) moveInto(hw, extPhone);
        refreshLabels();
      } else {
        restoreMoved(); menuOpen = false; homeBar.style.display = 'none'; fab.innerHTML = svg('more'); toastEl.removeAttribute('style');
        canvas.removeAttribute('style');
        for (const hw of document.querySelectorAll('#device-frame .hw'))
          for (const k of ['left', 'top', 'width', 'height', 'display']) hw.style.removeProperty(k);
        const h = Math.round(screen.availHeight * 0.95);
        postLayout(big ? {off: true} : {off: true, dpr, size: [Math.round(h * 0.52), h]});
        setTimeout(() => window.fitCanvasToViewport(), 50);
      }
    }
    if (!want) return false;
    // The window is maximized (see winshape: no DWM shadow/border that way) and clipped to the
    // phone, so the phone's position is just an offset inside the page.
    const full = innerWidth >= screen.availWidth * 0.9;
    const sideways = natW > natH;
    let L = parseFloat(stored('ext-L')) || Math.min(screen.availHeight * 0.88, 1000);
    const belowBase = bigFloat ? 0 : HOMEBAR_H + HOMEBAR_GAP;
    L = Math.max(320, Math.min(L, sideways ? screen.availWidth * 0.9 :
      (full ? innerHeight - 6 - belowBase : screen.availHeight * 0.97 - belowBase)));
    if (bigFloat) L = sideways ? Math.min(innerWidth - 250, (innerHeight - 10) * natW / natH) : innerHeight - 10;
    const below = belowBase;
    const RIM = Math.max(3, Math.round(L * 0.0035)), B = Math.max(7, Math.round(L * 0.009)), E = RIM + B;
    let sw, sh;
    if (sideways) { sw = L - 2 * E; sh = sw * natH / natW; } else { sh = L - 2 * E; sw = sh * natW / natH; }
    sw = Math.round(sw); sh = Math.round(sh);
    const pw = sw + 2 * E, ph = sh + 2 * E, sr = Math.round(Math.min(sw, sh) * 0.13), R = sr + E;
    const PAD = 4, FAB = 42, PH = 32, PW = 196, CXR = pw + PAD + 14;   // controls column, relative
    const FAB_GAP = 6, FAB_STACK = FAB * 3 + FAB_GAP * 2;
    if (full) {
      const maxX = innerWidth - (PAD + CXR + FAB + 4), maxY = innerHeight - ph - 2 - below;
      posX = Math.max(0, Math.min(posX, maxX)); posY = Math.max(0, Math.min(posY, maxY));
    }
    const OX = Math.round(bigFloat ? (innerWidth - pw) / 2 - PAD - 100 : posX);
    const OY = Math.round(bigFloat ? (innerHeight - ph) / 2 : posY), X = OX + PAD;
    place(extPhone, X, OY, pw, ph, R);
    place(extBezel, RIM, RIM, pw - 2 * RIM, ph - 2 * RIM, R - RIM);
    place(canvas, B, B, sw, sh, sr);
    positionNotch();
    // Home bar centred under the phone (hidden in Big Screen).
    const hbW = Math.round(Math.min(150, pw * 0.36));
    homeBar.style.display = bigFloat ? 'none' : 'flex';
    place(homeBar, Math.round(X + (pw - hbW) / 2), OY + ph + HOMEBAR_GAP, hbW, HOMEBAR_H, 10);
    Object.assign(toastEl.style, {left: (X + pw / 2) + 'px', top: (OY + ph - 70) + 'px', bottom: 'auto'});
    const shapes = [{x: X, y: OY, w: pw, h: ph, r: R}];
    if (!bigFloat) shapes.push({x: Math.round(X + (pw - hbW) / 2), y: OY + ph + HOMEBAR_GAP, w: hbW, h: HOMEBAR_H, r: 10});
    // Keep hardware buttons attached to their physical edges as the mirror rotates.
    const side = [];
    for (const hw of extPhone.querySelectorAll('.hw')) {
      const pos = parseFloat(hw.style.getPropertyValue('--pos')) / 100, len = parseFloat(hw.style.getPropertyValue('--len')) / 100;
      side.push([hw, hw.classList.contains('hw-r'), pos, len]);
    }
    side.push([camCtl, true, 0.53, 0.085]);
    for (const [el, right, pos, len] of side) {
      if (!(pos >= 0)) { el.style.display = 'none'; continue; }
      el.style.display = '';
      const span = sideways ? pw : ph;
      const segment = Math.max(4, Math.round(span * len));
      const along = Math.round(span * pos);
      let bx, by, bw, bh;
      if (visualRotation === 90) {
        bx = Math.max(0, Math.min(pw - segment, pw - along - segment));
        by = right ? ph - 1 : -3;
        bw = segment; bh = 4;
      } else if (visualRotation === -90) {
        bx = Math.max(0, Math.min(pw - segment, along));
        by = right ? -3 : ph - 1;
        bw = segment; bh = 4;
      } else {
        const flipped = visualRotation === 180;
        bx = (right !== flipped) ? pw - 1 : -3;
        by = Math.max(0, Math.min(ph - segment, flipped ? ph - along - segment : along));
        bw = 4; bh = segment;
      }
      Object.assign(el.style, {left: bx + 'px', top: by + 'px', width: bw + 'px', height: bh + 'px'});
      shapes.push({x: X + bx, y: OY + by, w: bw, h: bh, r: 2});
    }
    // Floating controls beside the phone: on the right if they fit on screen, else on the left;
    // a second column when the list is taller than the space below the phone's top.
    const GAPC = 8, STEP = PH + 4, Y0 = FAB_STACK + 14;
    const bottomLimit = (full ? innerHeight : screen.availHeight) - OY - 6;
    const placed = [];
    let y = Y0, col = 0;
    for (const p of pills) {
      p.el.classList.toggle('show', menuOpen && !p.el.classList.contains('hidden-pill'));
      if (!p.el.classList.contains('show')) continue;
      if (p.gap && y > Y0) y += 8;
      if (y + PH > bottomLimit && y > Y0) { col++; y = Y0; }
      placed.push([p, col, y]);
      y += STEP;
    }
    const cols = placed.length ? col + 1 : 0;
    const ctlW = Math.max(FAB, cols * PW + (cols - 1) * GAPC);
    const rightX = X + CXR, leftX = X - 14 - ctlW;
    const onLeft = full && rightX + ctlW > innerWidth - 4 && leftX >= 4;
    const CX = onLeft ? leftX : rightX;
    Object.assign(extCtl.style, {left: CX + 'px', top: OY + 'px'});
    const fabX = onLeft ? ctlW - FAB : 0;
    // Small corner radii on purpose: the window region that cuts these out isn't anti-aliased,
    // so large round ends show stair steps; 8-10 px corners look crisp.
    const fabOffsets = floatingButtonOffsets(FAB, FAB_GAP);
    for (const [index, button] of [fab, pinFab, minFab].entries()) {
      const by = fabOffsets[index];
      place(button, fabX, by, FAB, FAB, 10);
      shapes.push({x: CX + fabX, y: OY + by, w: FAB, h: FAB, r: 10});
    }
    for (const [p, c, py] of placed) {
      const px = onLeft ? ctlW - PW - c * (PW + GAPC) : c * (PW + GAPC);   // column 0 next to the phone
      place(p.el, px, py, PW, PH, 8);
      shapes.push({x: CX + px, y: OY + py, w: PW, h: PH, r: 8});
    }
    try { window.__extPlaceOverlays?.(); } catch (e) {}   // overlays follow the phone (drag)
    // Big Screen: the whole (maximized) window is shown, black around the phone.
    if (bigFloat) shapes.splice(0, shapes.length, {x: 0, y: 0, w: innerWidth, h: innerHeight, r: 0});
    postLayout({dpr, maximize: true, shapes});
    return true;
  }
  // Back from the background/minimized: re-send the shape so the helper re-clips and repaints the
  // whole window (Edge can otherwise show a stale copy of the old picture next to the new one).
  const reshape = () => { if (compactOn && document.visibilityState === 'visible') { layoutSent = ''; window.fitCanvasToViewport(); } };
  document.addEventListener('visibilitychange', () => setTimeout(reshape, 50));
  window.addEventListener('focus', () => setTimeout(reshape, 50));
  // Re-send the shape now and then so a restarted helper picks it up again.
  setInterval(() => { if (compactOn) { layoutSent = ''; window.fitCanvasToViewport(); } }, 10000);
  // Drag the phone's rim / bezel to move it (it moves inside the maximized, clipped window).
  let posX = 40, posY = 8;
  { const sp = (stored('ext-pos') || '').split(',').map(Number); if (sp.length === 2 && sp.every(isFinite)) [posX, posY] = sp; }
  let dragId = null, dLX = 0, dLY = 0, dragRaf = 0;
  const isRim = (t) => t === extPhone || t === extBezel || t === camCtl;
  extPhone.addEventListener('pointerdown', (e) => {
    if (!isRim(e.target) || e.button !== 0 || bigFloat) return;
    dragId = e.pointerId; extPhone.setPointerCapture(dragId); dLX = e.clientX; dLY = e.clientY; e.preventDefault();
  });
  extPhone.addEventListener('pointermove', (e) => {
    if (e.pointerId !== dragId) return;
    posX += e.clientX - dLX; posY += e.clientY - dLY; dLX = e.clientX; dLY = e.clientY;
    if (!dragRaf) dragRaf = requestAnimationFrame(() => { dragRaf = 0; window.fitCanvasToViewport(); });
  });
  const endDrag = (e) => { if (e.pointerId !== dragId) return; dragId = null;
                           store('ext-pos', Math.round(posX) + ',' + Math.round(posY)); };
  extPhone.addEventListener('pointerup', endDrag); extPhone.addEventListener('pointercancel', endDrag);
  extPhone.addEventListener('contextmenu', (e) => { if (!isRim(e.target)) return; e.preventDefault(); setMenu(!menuOpen); });
  window.addEventListener('keydown', (e) => {
    if (!e.ctrlKey || e.altKey) return;
    if (e.key.toLowerCase() === 'm') { e.preventDefault(); e.stopImmediatePropagation(); if (compactOn) setMenu(!menuOpen); }
    else if (compactOn && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
      e.preventDefault(); e.stopImmediatePropagation(); resizeL(e.key === 'ArrowUp' ? 1.1 : 1 / 1.1);
    }
  }, true);

  // The host captures Windows keys as F13/F14 so they act as iPad-style Command modifiers.
  CODE_TO_HID.F13 = 0xE3; CODE_TO_HID.F14 = 0xE7;

  // Self-update: the server rebuilds this page from viewer_layer.py on every load; when it
  // changes, reload so new buttons/fixes appear without touching the stream session.
  let pageText = null, lastInputAt = Date.now();
  for (const ev of ['pointerdown', 'pointermove', 'pointerup', 'keydown', 'wheel'])
    window.addEventListener(ev, () => { lastInputAt = Date.now(); }, {capture: true, passive: true});
  // Back from the background: ask for a keyframe right away (~0.1-0.3 s) instead of waiting for
  // the encoder's next one; /pli is upstream's lightweight recovery (no stream restart).
  let pliAt = 0;
  const freshFrame = () => {
    if (document.visibilityState !== 'visible' || Date.now() - pliAt < 2000) return;
    pliAt = Date.now();
    fetch('/pli', {method: 'POST', cache: 'no-store'}).catch(() => {});
  };
  document.addEventListener('visibilitychange', freshFrame);
  window.addEventListener('focus', freshFrame);
  setInterval(async () => {
    try {
      const t = await (await fetch('/', {cache: 'no-store'})).text();
      if (pageText === null) pageText = t;
      // Don't reload mid-touch - unless the "touch" is stale (a drag that ended outside the window
      // can leave activePointer set, which used to block updates for good).
      else if (t !== pageText && (!activePointer || Date.now() - lastInputAt > 10000)) location.reload();
    } catch (e) {}
  }, 4000);

  // Auto-rotate: follow the foreground app's orientation (the stream itself stays portrait).
  // window.EXT_ROT_SIGN flips the left/right mapping if it turns out backwards.
  window.EXT_ROT_SIGN = window.EXT_ROT_SIGN || 1;
  let autoRot = true;
  setInterval(async () => {
    if (!autoRot) return;
    try {
      const o = await (await fetch(EXT + '/orientation', {cache: 'no-store'})).json();
      wdaOk = !!o.ok; phoneLocked = !!(o.ok && o.locked);
      if (!o.ok) return;
      let deg = 0;
      if (o.landscape) deg = (o.z === 270 ? -90 : 90) * window.EXT_ROT_SIGN;  // verified on iPhone17,2: z=270 -> -90
      if (deg !== visualRotation) { setVisualRotation(deg); window.fitCanvasToViewport(); }
    } catch (e) {}
  }, 600);

  // Turn on two-way clipboard sync once the viewer has wired its buttons.
  setTimeout(() => {
    const b = document.getElementById('clipboard-sync');
    if (b && /off/i.test(b.textContent)) b.click();
  }, 1500);
})();
</script>
"""
