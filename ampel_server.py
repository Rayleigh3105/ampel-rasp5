#!/usr/bin/env python3
"""Webserver zur Ansteuerung der 3-Lampen-Ampel (GPIO 22/23/24).

Aufruf: python3 ampel_server.py [port]
Standard-Port: 8080. Im LAN erreichbar unter http://<pi-ip>:8080/
"""
import json
import random
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gpiod
from gpiod.line import Direction, Value

LIGHTS = [("rot", 22), ("gelb", 23), ("gruen", 24)]
PIN_BY_NAME = {n: p for n, p in LIGHTS}


class Controller:
    def __init__(self):
        self._req = gpiod.request_lines(
            "/dev/gpiochip0",
            consumer="ampel-web",
            config={
                pin: gpiod.LineSettings(
                    direction=Direction.OUTPUT, output_value=Value.INACTIVE
                )
                for _, pin in LIGHTS
            },
        )
        self._lock = threading.Lock()
        self.state = {name: False for name, _ in LIGHTS}

    def set_many(self, mapping):
        with self._lock:
            for name, on in mapping.items():
                self._req.set_value(
                    PIN_BY_NAME[name], Value.ACTIVE if on else Value.INACTIVE
                )
                self.state[name] = bool(on)

    def set(self, name, on):
        self.set_many({name: on})

    def all_off(self):
        self.set_many({n: False for n, _ in LIGHTS})

    def close(self):
        try:
            self.all_off()
        finally:
            self._req.release()


# --- Modes -----------------------------------------------------------------
# Each mode is a function (ctrl, stop_event). Return when stop is set.


def mode_alle_an(ctrl, stop):
    ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
    stop.wait()


def mode_aus(ctrl, stop):
    ctrl.all_off()
    stop.wait()


def mode_ampel(ctrl, stop):
    while not stop.is_set():
        ctrl.set_many({"rot": True, "gelb": False, "gruen": False})
        if stop.wait(3): return
        ctrl.set_many({"rot": True, "gelb": True, "gruen": False})
        if stop.wait(1): return
        ctrl.set_many({"rot": False, "gelb": False, "gruen": True})
        if stop.wait(3): return
        ctrl.set_many({"rot": False, "gelb": True, "gruen": False})
        if stop.wait(1): return


def mode_lauflicht(ctrl, stop):
    seq = ["rot", "gelb", "gruen"]
    i = 0
    while not stop.is_set():
        ctrl.set_many({n: (n == seq[i]) for n in seq})
        if stop.wait(0.35): return
        i = (i + 1) % len(seq)


def mode_lauflicht_schnell(ctrl, stop):
    seq = ["rot", "gelb", "gruen"]
    i = 0
    while not stop.is_set():
        ctrl.set_many({n: (n == seq[i]) for n in seq})
        if stop.wait(0.09): return
        i = (i + 1) % len(seq)


def mode_strobo(ctrl, stop):
    while not stop.is_set():
        ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
        if stop.wait(0.05): return
        ctrl.set_many({"rot": False, "gelb": False, "gruen": False})
        if stop.wait(0.05): return


def mode_polizei(ctrl, stop):
    while not stop.is_set():
        ctrl.set_many({"rot": True, "gelb": False, "gruen": False})
        if stop.wait(0.12): return
        ctrl.set_many({"rot": False, "gelb": False, "gruen": True})
        if stop.wait(0.12): return


def mode_wild(ctrl, stop):
    while not stop.is_set():
        ctrl.set_many({n: random.random() < 0.5 for n, _ in LIGHTS})
        if stop.wait(random.uniform(0.04, 0.18)): return


def mode_disco(ctrl, stop):
    patterns = [
        {"rot": True, "gelb": False, "gruen": False},
        {"rot": False, "gelb": True, "gruen": False},
        {"rot": False, "gelb": False, "gruen": True},
        {"rot": True, "gelb": True, "gruen": False},
        {"rot": False, "gelb": True, "gruen": True},
        {"rot": True, "gelb": False, "gruen": True},
        {"rot": True, "gelb": True, "gruen": True},
        {"rot": False, "gelb": False, "gruen": False},
    ]
    while not stop.is_set():
        ctrl.set_many(random.choice(patterns))
        if stop.wait(random.uniform(0.08, 0.22)): return


def mode_sos(ctrl, stop):
    short, long, gap, letter_gap = 0.2, 0.6, 0.2, 0.6
    sos = [(short,) * 3, (long,) * 3, (short,) * 3]
    while not stop.is_set():
        for letter in sos:
            for d in letter:
                ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
                if stop.wait(d): return
                ctrl.set_many({"rot": False, "gelb": False, "gruen": False})
                if stop.wait(gap): return
            if stop.wait(letter_gap - gap): return
        if stop.wait(1.4): return


def mode_herzschlag(ctrl, stop):
    while not stop.is_set():
        ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
        if stop.wait(0.09): return
        ctrl.set_many({"rot": False, "gelb": False, "gruen": False})
        if stop.wait(0.11): return
        ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
        if stop.wait(0.09): return
        ctrl.set_many({"rot": False, "gelb": False, "gruen": False})
        if stop.wait(0.8): return


def mode_pingpong(ctrl, stop):
    seq = ["rot", "gelb", "gruen", "gelb"]
    i = 0
    while not stop.is_set():
        ctrl.set_many({n: (n == seq[i]) for n in ["rot", "gelb", "gruen"]})
        if stop.wait(0.22): return
        i = (i + 1) % len(seq)


MODES = {
    "manuell":           (None,                  "Manuell"),
    "alle_an":           (mode_alle_an,          "Alle AN"),
    "aus":               (mode_aus,              "Alle AUS"),
    "ampel":             (mode_ampel,            "Echte Ampel"),
    "lauflicht":         (mode_lauflicht,        "Lauflicht"),
    "lauflicht_schnell": (mode_lauflicht_schnell,"Lauflicht schnell"),
    "strobo":            (mode_strobo,           "Stroboskop"),
    "polizei":           (mode_polizei,          "Polizei"),
    "wild":              (mode_wild,             "Wild"),
    "disco":             (mode_disco,            "Disco"),
    "herzschlag":        (mode_herzschlag,       "Herzschlag"),
    "pingpong":          (mode_pingpong,         "Ping-Pong"),
    "sos":               (mode_sos,              "SOS"),
}


class Runner:
    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.current_mode = "manuell"
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def set_mode(self, name):
        if name not in MODES:
            return False
        with self._lock:
            self._stop.set()
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=2.0)
            self._stop = threading.Event()
            self.current_mode = name
            fn = MODES[name][0]
            if fn is None:
                self._thread = None
            else:
                stop = self._stop
                self._thread = threading.Thread(
                    target=fn, args=(self.ctrl, stop), daemon=True
                )
                self._thread.start()
            return True


# --- HTTP ------------------------------------------------------------------

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,user-scalable=no,maximum-scale=1">
<meta name="theme-color" content="#07060a">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Ampel">
<title>Party-Ampel</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Monoton&family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;12..96,800&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #07060a;
    --bg-deep: #1a0824;
    --text: #f5f3ef;
    --muted: #8a8694;
    --accent-a: #ff2e7e;
    --accent-b: #ff7a3d;
    --rot:   #ff2236;
    --gelb:  #ffb800;
    --gruen: #1cd96b;
    --tile-bg: #16131c;
    --tile-edge: #2a2535;
    color-scheme: dark;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; padding: 0; }
  body {
    height: 100dvh;
    overflow: hidden;
    background:
      radial-gradient(ellipse 80% 50% at 50% -5%, var(--bg-deep) 0%, transparent 55%),
      radial-gradient(ellipse 70% 40% at 50% 105%, #240a18 0%, transparent 60%),
      var(--bg);
    background-attachment: fixed;
    color: var(--text);
    font-family: 'Bricolage Grotesque', system-ui, -apple-system, sans-serif;
    font-weight: 500;
    -webkit-user-select: none; user-select: none;
    overscroll-behavior: none;

    display: grid;
    grid-template-rows: auto auto 1fr;
    gap: clamp(6px, 1.2dvh, 12px);
    padding:
      calc(10px + env(safe-area-inset-top))
      max(12px, env(safe-area-inset-right))
      calc(12px + env(safe-area-inset-bottom))
      max(12px, env(safe-area-inset-left));
  }
  body::before {
    content: '';
    position: fixed; inset: -20%;
    background: conic-gradient(from 0deg,
      #ff2e7e22, transparent 20%,
      #ffb80022, transparent 45%,
      #1cd96b22, transparent 70%,
      #ff2e7e22);
    filter: blur(70px);
    animation: orb 32s linear infinite;
    pointer-events: none;
    z-index: -1;
    opacity: 0.55;
  }
  @keyframes orb { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

  .header { text-align: center; min-width: 0; }
  .header h1 {
    font-family: 'Monoton', system-ui, sans-serif;
    font-weight: 400;
    font-size: clamp(1.8rem, 8.5vw, 2.6rem);
    letter-spacing: 0.04em;
    margin: 0;
    line-height: 1;
    background: linear-gradient(180deg, #ff5a6e 0%, #ffd24a 50%, #1cd96b 100%);
    -webkit-background-clip: text; background-clip: text; color: transparent;
    filter: drop-shadow(0 0 18px rgba(255, 90, 110, 0.22));
  }
  .mode-current {
    display: inline-flex; align-items: center; gap: 8px;
    margin-top: 6px;
    color: var(--muted);
    font-size: 0.7rem;
    letter-spacing: 0.3em;
    text-transform: uppercase;
    font-weight: 600;
  }
  .mode-current b {
    color: var(--text);
    letter-spacing: 0.04em;
    font-weight: 800;
    text-transform: none;
    font-size: 0.88rem;
  }
  .pulse {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--accent-a);
    box-shadow: 0 0 10px var(--accent-a);
    animation: pulse 1.6s ease-in-out infinite;
  }
  @keyframes pulse {
    0%, 100% { opacity: 0.35; transform: scale(0.7); }
    50%      { opacity: 1;    transform: scale(1.15); }
  }
  .err {
    color: #ff8b8b;
    font-size: 0.78rem;
    margin-top: 2px;
    min-height: 0;
  }
  .err:empty { display: none; }

  .housing-wrap {
    display: flex; align-items: center; justify-content: center;
    position: relative;
    min-height: 0;
  }
  .housing-wrap::before {
    content: '';
    position: absolute; inset: 6%;
    background: radial-gradient(ellipse at center, #ff7a3d22, transparent 65%);
    filter: blur(28px);
    pointer-events: none;
  }
  .housing {
    --lamp-size: clamp(56px, min(19vw, 10dvh), 100px);
    width: max-content;
    padding: 12px 12px 14px;
    background: linear-gradient(180deg, #1c1825 0%, #0a080d 100%);
    border-radius: 24px;
    border: 1px solid #2a2435;
    box-shadow:
      inset 0 1px 0 #3a324a,
      inset 0 -2px 8px #06050a,
      0 24px 60px -20px #000,
      0 0 0 1px #00000099;
    display: flex; flex-direction: column;
    gap: clamp(6px, 1dvh, 10px);
    position: relative;
  }
  .housing::before {
    content: '';
    position: absolute; inset: 4px;
    border-radius: 20px;
    pointer-events: none;
    background: radial-gradient(ellipse at 30% 0%, #ffffff14, transparent 55%);
  }

  .lamp {
    position: relative;
    width: var(--lamp-size);
    height: var(--lamp-size);
    border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, #1d1a25 0%, #0a080d 70%);
    border: 2px solid #0a080d;
    box-shadow:
      inset 0 4px 12px #00000099,
      inset 0 -2px 6px #ffffff10;
    cursor: pointer;
    touch-action: manipulation;
    transition: transform 0.08s ease;
    display: flex; align-items: center; justify-content: center;
  }
  .lamp::after {
    content: attr(data-label);
    color: #2a2434;
    font-weight: 800;
    letter-spacing: 0.12em;
    font-size: clamp(0.58rem, 1.6dvh, 0.78rem);
    transition: color 0.12s, text-shadow 0.12s;
  }
  .lamp:active { transform: scale(0.96); }

  .lamp.on.rot {
    background: radial-gradient(circle at 32% 28%, #ff9ba6 0%, #ff2236 28%, #8a0014 75%, #3a0008 100%);
    box-shadow:
      0 0 0 2px #ff174d55,
      0 0 44px 8px #ff1f4ebb,
      inset 0 4px 12px #ff506688,
      inset 0 -6px 14px #50000088;
  }
  .lamp.on.rot::after { color: #ffe3e6; text-shadow: 0 1px 4px #000a; }
  .lamp.on.gelb {
    background: radial-gradient(circle at 32% 28%, #fff2b1 0%, #ffb800 26%, #a06b00 75%, #3a2500 100%);
    box-shadow:
      0 0 0 2px #ffc83b55,
      0 0 44px 8px #ffc83bbb,
      inset 0 4px 12px #ffd55088,
      inset 0 -6px 14px #503400aa;
  }
  .lamp.on.gelb::after { color: #2a1700; text-shadow: 0 1px 2px #ffd58399; }
  .lamp.on.gruen {
    background: radial-gradient(circle at 32% 28%, #c6ffd9 0%, #1cd96b 28%, #006c2b 75%, #00200d 100%);
    box-shadow:
      0 0 0 2px #3dffa055,
      0 0 44px 8px #3dffa0bb,
      inset 0 4px 12px #6dffa688,
      inset 0 -6px 14px #00401aaa;
  }
  .lamp.on.gruen::after { color: #e3ffe9; text-shadow: 0 1px 4px #000a; }

  .modes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    grid-auto-rows: 1fr;
    gap: 7px;
    min-height: 0;
  }
  @media (min-width: 480px) { .modes { grid-template-columns: repeat(4, 1fr); } }
  @media (min-width: 720px) { .modes { grid-template-columns: repeat(6, 1fr); } }

  .modes button {
    appearance: none;
    border: 1px solid var(--tile-edge);
    background: linear-gradient(180deg, #1a1722 0%, var(--tile-bg) 100%);
    color: var(--text);
    font-family: inherit;
    font-weight: 700;
    font-size: clamp(0.72rem, 1.7dvh, 0.88rem);
    letter-spacing: 0.01em;
    padding: 8px 6px 6px;
    border-radius: 13px;
    cursor: pointer;
    touch-action: manipulation;
    transition: transform 0.08s, background 0.18s, border-color 0.18s, box-shadow 0.18s, color 0.18s;
    line-height: 1.12;
    position: relative;
    overflow: hidden;
    min-height: 42px;
    box-shadow: inset 0 1px 0 #ffffff08, 0 6px 14px -8px #000;
  }
  .modes button:active { transform: scale(0.96); }
  .modes button::after {
    content: '';
    position: absolute;
    top: 0; left: 10px; right: 10px;
    height: 2.5px;
    border-radius: 0 0 3px 3px;
    opacity: 0.9;
  }
  .modes button[data-mode="alle_an"]::after { background: linear-gradient(90deg, var(--rot), var(--gelb), var(--gruen)); }
  .modes button[data-mode="ampel"]::after   { background: linear-gradient(90deg, var(--rot) 0 33%, var(--gelb) 33% 66%, var(--gruen) 66% 100%); }
  .modes button[data-mode="lauflicht"]::after,
  .modes button[data-mode="lauflicht_schnell"]::after { background: linear-gradient(90deg, var(--rot), var(--gelb), var(--gruen)); }
  .modes button[data-mode="strobo"]::after  { background: linear-gradient(90deg, transparent, #fff 30%, #fff 70%, transparent); }
  .modes button[data-mode="polizei"]::after { background: linear-gradient(90deg, var(--rot) 0 50%, var(--gruen) 50% 100%); }
  .modes button[data-mode="wild"]::after    { background: linear-gradient(90deg, var(--rot), #fff, var(--gruen), var(--gelb), var(--rot)); }
  .modes button[data-mode="disco"]::after   { background: linear-gradient(90deg, #ff00ea, #00d2ff, var(--gelb), var(--rot), var(--gruen)); }
  .modes button[data-mode="herzschlag"]::after { background: var(--rot); }
  .modes button[data-mode="pingpong"]::after   { background: linear-gradient(90deg, var(--rot), transparent 40%, transparent 60%, var(--gruen)); }
  .modes button[data-mode="sos"]::after        { background: repeating-linear-gradient(90deg, #fff 0 4px, transparent 4px 9px, #fff 9px 18px, transparent 18px 23px); }

  .modes button.active {
    background: linear-gradient(135deg, var(--accent-a) 0%, var(--accent-b) 100%);
    border-color: #ff5a8c;
    color: #fff;
    box-shadow: 0 0 0 2px #ff2e7e33, 0 10px 28px -10px #ff2e7e88;
  }
  .modes button.active::before {
    content: '';
    position: absolute; inset: 0;
    background: linear-gradient(120deg, transparent 30%, #ffffff33 50%, transparent 70%);
    animation: shimmer 2.4s linear infinite;
    pointer-events: none;
  }
  @keyframes shimmer {
    from { transform: translateX(-100%); }
    to   { transform: translateX(100%); }
  }

  .modes button.off {
    background: linear-gradient(180deg, #2a1018 0%, #160608 100%);
    border-color: #5a1422;
    color: #ffb4c0;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
  }
  .modes button.off::after { background: var(--rot); }
  .modes button.off.active {
    background: linear-gradient(180deg, #c01228 0%, #6a0a18 100%);
    color: #fff;
    border-color: #ff5a6e;
  }
  .modes button.off.active::before { display: none; }
</style>
</head>
<body>
  <header class="header">
    <h1>PARTY·AMPEL</h1>
    <div class="mode-current" aria-live="polite">
      <span class="pulse" aria-hidden="true"></span>
      <span>Modus · <b id="mode-name">…</b></span>
    </div>
    <div class="err" id="err" role="status" aria-live="polite"></div>
  </header>

  <div class="housing-wrap">
    <div class="housing" role="group" aria-label="Ampel">
      <div class="lamp rot"   data-label="ROT"  id="lamp-rot"   role="button" aria-label="Rot umschalten" tabindex="0"></div>
      <div class="lamp gelb"  data-label="GELB" id="lamp-gelb"  role="button" aria-label="Gelb umschalten" tabindex="0"></div>
      <div class="lamp gruen" data-label="GRÜN" id="lamp-gruen" role="button" aria-label="Grün umschalten" tabindex="0"></div>
    </div>
  </div>

  <nav class="modes" id="modes" aria-label="Modi"></nav>

<script>
const MODES = __MODES_JSON__;
const modesEl = document.getElementById('modes');
const errEl = document.getElementById('err');
const modeNameEl = document.getElementById('mode-name');

function buzz(ms) {
  if (!navigator.vibrate) return;
  try { navigator.vibrate(ms); } catch (_) {}
}

let wakeLock = null;
async function requestWakeLock() {
  if (!('wakeLock' in navigator)) return;
  try {
    wakeLock = await navigator.wakeLock.request('screen');
    wakeLock.addEventListener('release', () => { wakeLock = null; });
  } catch (_) {}
}

let pollTimer = null;
function startPolling() { if (!pollTimer) pollTimer = setInterval(refresh, 1000); }
function stopPolling()  { if (pollTimer) { clearInterval(pollTimer); pollTimer = null; } }

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') {
    requestWakeLock(); refresh(); startPolling();
  } else { stopPolling(); }
});

function makeModeButtons() {
  for (const [key, label] of MODES) {
    if (key === 'manuell') continue;
    const b = document.createElement('button');
    b.textContent = label;
    b.dataset.mode = key;
    if (key === 'aus') b.classList.add('off');
    b.addEventListener('click', () => { buzz(key === 'aus' ? 35 : 18); setMode(key); });
    modesEl.appendChild(b);
  }
}

async function api(path, opts) {
  try {
    const r = await fetch(path, opts);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return await r.json();
  } catch (e) {
    errEl.textContent = 'Fehler: ' + e.message;
    setTimeout(() => { if (errEl.textContent.startsWith('Fehler')) errEl.textContent = ''; }, 2500);
    return null;
  }
}

function render(state) {
  if (!state) return;
  for (const c of ['rot','gelb','gruen']) {
    document.getElementById('lamp-'+c).classList.toggle('on', !!state.lights[c]);
  }
  const found = MODES.find(m => m[0] === state.mode);
  modeNameEl.textContent = found ? found[1] : state.mode;
  for (const btn of modesEl.querySelectorAll('button')) {
    btn.classList.toggle('active', btn.dataset.mode === state.mode);
  }
}

async function toggle(color) {
  buzz(14);
  render(await api('/api/light/' + color, {method:'POST', body:'{}'}));
}
async function setMode(name) {
  render(await api('/api/mode/' + name, {method:'POST'}));
}
async function refresh() {
  render(await api('/api/state'));
}

for (const c of ['rot','gelb','gruen']) {
  const el = document.getElementById('lamp-'+c);
  el.addEventListener('click', () => toggle(c));
  el.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); toggle(c); } });
}
makeModeButtons();
requestWakeLock();
refresh();
startPolling();
</script>
</body>
</html>
"""


def render_page():
    modes_json = json.dumps([[k, v[1]] for k, v in MODES.items()])
    return HTML_PAGE.replace("__MODES_JSON__", modes_json).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "AmpelWeb/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _state_payload(self):
        return {"lights": dict(self.server.ctrl.state), "mode": self.server.runner.current_mode}

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            body = self.server.page
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/state":
            return self._send_json(200, self._state_payload())
        self.send_response(404); self.end_headers()

    def do_POST(self):
        runner, ctrl = self.server.runner, self.server.ctrl
        if self.path.startswith("/api/light/"):
            color = self.path.rsplit("/", 1)[-1]
            if color not in PIN_BY_NAME:
                return self._send_json(400, {"error": "unbekannte farbe"})
            if runner.current_mode != "manuell":
                runner.set_mode("manuell")
            ctrl.set(color, not ctrl.state[color])
            return self._send_json(200, self._state_payload())
        if self.path.startswith("/api/mode/"):
            name = self.path.rsplit("/", 1)[-1]
            if not runner.set_mode(name):
                return self._send_json(400, {"error": "unbekannter modus"})
            return self._send_json(200, self._state_payload())
        self.send_response(404); self.end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    ctrl = Controller()
    runner = Runner(ctrl)
    httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    httpd.ctrl = ctrl
    httpd.runner = runner
    httpd.page = render_page()
    print(f">>> Ampel-Webserver läuft auf http://0.0.0.0:{port}/", flush=True)
    print(">>> Mit Ctrl-C beenden.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n>>> Stoppe…", flush=True)
    finally:
        runner.set_mode("aus")
        time.sleep(0.1)
        ctrl.close()
        httpd.server_close()


if __name__ == "__main__":
    main()
