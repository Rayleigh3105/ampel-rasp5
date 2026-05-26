# Party-Ampel

Eine 3-Lampen-Verkehrsampel (Rot / Gelb / Grün) wird von einem Raspberry Pi über GPIO geschaltet. Steuerung über die Kommandozeile (Diagnose- und Effektskripte) oder bequem vom Handy über einen integrierten Webserver mit mehreren vorgefertigten Modi.

Gedacht für **Partys**: Ampel wird sichtbar im Raum aufgehängt, Gäste schalten von ihrem Telefon zwischen Stroboskop, Polizei-Blinken, Disco-Modus, echter Ampelphase usw. Ein systemd-Service sorgt dafür, dass alles automatisch beim Boot startet — Pi einstecken, fertig.

> **Hinweis:** Einige Modi enthalten schnelle Helligkeitswechsel (Stroboskop, Wild, Disco). Personen mit photosensitiver Epilepsie sollten vorsichtig sein.

---

## Inhalt

1. [Hardware](#hardware)
2. [Pin-Belegung](#pin-belegung)
3. [Installation](#installation)
4. [Schnellstart](#schnellstart)
5. [Skripte im Überblick](#skripte-im-überblick)
6. [Webserver](#webserver)
   - [Modi](#modi)
   - [HTTP-API](#http-api)
   - [Mobile UI](#mobile-ui)
7. [Autostart per systemd](#autostart-per-systemd)
8. [Anpassen](#anpassen)
9. [Fehlerbehebung](#fehlerbehebung)
10. [Dateiübersicht](#dateiübersicht)

---

## Hardware

| Komponente            | Anmerkung                                                       |
|-----------------------|------------------------------------------------------------------|
| Raspberry Pi          | Getestet auf Pi mit Raspberry Pi OS (Debian 13, systemd 257)     |
| Ampel mit 3 Lampen    | Rot, Gelb, Grün — separat ansteuerbar (z. B. Relais oder LEDs)   |
| Verkabelung           | Eine Steuerleitung pro Lampe an GPIO 22, 23, 24 + gemeinsames GND |
| Stromversorgung       | Lampen brauchen je nach Typ eigene Versorgung (z. B. 230 V via Relais-Modul, oder 12 V LEDs mit Treiber). Der Pi schaltet nur die Signalleitung, nicht die Last. |

Der Pi gibt an den GPIO-Pins **3.3 V Logikpegel** aus. Verbraucher größer als ein LED + Vorwiderstand müssen über ein Relais oder einen Transistor/MOSFET geschaltet werden — nicht direkt am Pin.

## Pin-Belegung

| Lampe  | GPIO (BCM) | Header-Pin |
|--------|-----------:|-----------:|
| ROT    | 22         | 15         |
| GELB   | 23         | 16         |
| GRÜN   | 24         | 18         |
| GND    | —          | 6, 9, 14, 20, 25, 30, 34, 39 |

Belegung ändern: siehe [Anpassen](#anpassen).

> **Achtung — Verkabelung prüfen!** Es ist sehr leicht, Gelb und Grün am Stecker zu vertauschen. Vor der ersten Nutzung das Diagnose-Skript laufen lassen.

---

## Installation

Voraussetzungen auf einem aktuellen Raspberry Pi OS (Bookworm/Trixie) sind in der Regel bereits erfüllt:

```bash
# Python-Bibliothek für moderne libgpiod (Pi 5 + neueres OS):
sudo apt install -y python3-gpiod

# Sicherstellen, dass der eigene User in der gpio-Gruppe ist:
groups | grep -q gpio || sudo usermod -aG gpio "$USER"
# (nach Änderung einmal aus- und einloggen)
```

Repository klonen / Dateien an den gewünschten Ort kopieren. In dieser Doku wird angenommen, dass alles unter `/home/pi/synlux_BR3/` liegt — Pfade in `ampel.service` und `install_service.sh` ggf. anpassen.

---

## Schnellstart

```bash
cd /home/pi/synlux_BR3

# 1. Verkabelung prüfen (jede Lampe geht nacheinander 5 Sek an)
python3 ampel_diag.py

# 2. Webserver starten (manuell zum Testen — Default-Port 8080)
python3 ampel_server.py

# Im Browser am Handy / Laptop im selben Netz:
#   http://<pi-hostname>.local:8080/   (via mDNS/avahi)
#   http://<pi-ip>:8080/                (Pi-IP via 'hostname -I')

# Hinweis: Der systemd-Service (siehe unten) lauscht auf Port 80,
# dort ist die UI ohne Port-Angabe erreichbar: http://<pi-hostname>.local/
```

Beim Webserver stoppt **Strg-C** den Prozess und schaltet alle Lampen sauber aus.

Für dauerhaften Betrieb mit Autostart: [systemd-Service installieren](#autostart-per-systemd).

---

## Skripte im Überblick

| Datei                | Zweck                                                                    |
|----------------------|--------------------------------------------------------------------------|
| `ampel_diag.py`      | Diagnose: schaltet ROT, GELB, GRÜN nacheinander je 5 Sek an              |
| `ampel_diag.c`       | Gleiche Funktion in C (zur Demonstration der libgpiod-C-API)             |
| `ampel_wild.py`      | 15 Sek zufälliges Blinken aller drei Lampen                              |
| `ampel_sequenz.py`   | 60 Sek Lauflicht ROT → GELB → GRÜN (je 0.4 Sek)                          |
| `ampel_server.py`    | Webserver mit HTML-UI, REST-API und 13 Modi (Hauptanwendung)             |
| `ampel.service`      | systemd-Unit-Datei für Autostart                                         |
| `install_service.sh` | Installiert + aktiviert den systemd-Service                              |

Alle Skripte verwenden `gpiod` (libgpiod v2), nicht das veraltete `RPi.GPIO`. Das funktioniert auf Pi 4 und Pi 5 gleichermaßen, da am Pi 5 die alte sysfs-GPIO-Schnittstelle entfällt.

---

## Webserver

`ampel_server.py` ist ein eigenständiger HTTP-Server (Python-Standardbibliothek `http.server`, **keine externen Dependencies außer `gpiod`**). Er:

- Hält die drei GPIO-Lines exklusiv für den Server-Prozess.
- Serviert eine einzige HTML-Seite mit Steuer-UI.
- Bietet eine kleine JSON-REST-API zum Schalten und Modus-Wechsel.
- Führt Modi in einem Background-Thread aus; ein Wechsel stoppt den vorigen Thread sauber via `threading.Event`.

Standardport beim manuellen Aufruf: **8080**. Der systemd-Service lauscht auf **80** (siehe [Autostart](#autostart-per-systemd)). Anderer Port via Argument: `python3 ampel_server.py 9000`.

> Ports unter 1024 sind "privileged" — ein normaler User darf da nicht binden. Der systemd-Service löst das per `AmbientCapabilities=CAP_NET_BIND_SERVICE`. Manuell ginge auch `sudo python3 ampel_server.py 80`, aber dann läuft der Prozess als root, was man vermeiden sollte.

### Modi

| Modus                  | Beschreibung                                                                    |
|------------------------|----------------------------------------------------------------------------------|
| `manuell`              | Animation aus — Lampen manuell schalten (wird automatisch aktiv, sobald man eine Lampe antippt) |
| `alle_an`              | Alle drei dauerhaft an                                                          |
| `aus`                  | Alle aus                                                                         |
| `ampel`                | Echte Ampelphase: rot 3 s → rot+gelb 1 s → grün 3 s → gelb 1 s → wiederholt    |
| `lauflicht`            | rot → gelb → grün, je 0.35 s                                                    |
| `lauflicht_schnell`    | wie `lauflicht`, je 0.09 s                                                      |
| `strobo`               | Alle drei synchron, 10 Hz                                                       |
| `polizei`              | Rot ↔ Grün, ca. 4 Hz                                                            |
| `wild`                 | Zufallsblinken mit zufälligen Dauern (40–180 ms)                                |
| `disco`                | Zufällige Pattern aus 8 vordefinierten Lampenkombinationen                      |
| `herzschlag`           | Doppelpuls (Lub-Dub), ca. 1 Hz                                                  |
| `pingpong`             | rot → gelb → grün → gelb → ..., 0.22 s                                          |
| `sos`                  | Morse-SOS: 3× kurz, 3× lang, 3× kurz, Pause, Wiederholung                       |

### HTTP-API

| Methode | Pfad                        | Wirkung                                                                  | Body |
|--------:|-----------------------------|--------------------------------------------------------------------------|------|
| GET     | `/`                         | Liefert die HTML-Steuer-UI                                              | –    |
| GET     | `/api/state`                | Liefert aktuellen Zustand `{lights: {...}, mode: "..."}`                | –    |
| POST    | `/api/light/{rot\|gelb\|gruen}` | Toggelt eine einzelne Lampe. Wechselt automatisch in `manuell`         | –    |
| POST    | `/api/mode/{name}`          | Aktiviert einen Modus (siehe Tabelle oben). Stoppt sauber den vorigen   | –    |

Antwortformat (immer JSON):
```json
{"lights": {"rot": true, "gelb": false, "gruen": false}, "mode": "manuell"}
```

Beispiele mit `curl`:
```bash
curl http://localhost/api/state
curl -X POST http://localhost/api/light/rot
curl -X POST http://localhost/api/mode/disco
curl -X POST http://localhost/api/mode/aus
```

### Mobile UI

Die HTML-Seite ist gezielt fürs Handy gebaut:

- **Layout via CSS-Grid** mit `100dvh` und `overflow: hidden` — komplette UI passt ohne Scrollen in den Viewport (Lampen schrumpfen via `dvh`, Modus-Grid füllt den Restplatz mit `grid-auto-rows: 1fr`).
- **Touch-Targets ≥ 42 px**, `touch-action: manipulation` (kein 300 ms-Delay), Drücken erzeugt `scale(0.96)`-Feedback und `navigator.vibrate(...)` haptisch.
- **`Screen Wake Lock`** aktiv solange der Tab sichtbar ist — das Handy schläft nicht ein.
- **`safe-area-inset-*`** + `viewport-fit=cover` → Notch und Home-Indicator werden respektiert.
- **Realistisches Ampelgehäuse** mit drei Glas-Birnen-Lampen (radialer Verlauf + Glow im Ein-Zustand).
- **Aktive Mode-Kachel** mit Pink→Orange-Verlauf und langsamem Shimmer.
- **Farb-Akzent oben auf jeder Kachel**, charakteristisch pro Modus (Disco = Regenbogen, Polizei = R/G-Hälften, SOS = Morse-Muster usw.).
- **„Alles aus"** als letzte rote Kachel im Grid — kein Sticky-Bar, der Inhalt überdeckt.

Fonts: `Monoton` (Headline) + `Bricolage Grotesque` (Body) von Google Fonts — Fallback auf System-Fonts wenn offline.

---

## Autostart per systemd

Damit der Server beim Booten ohne Anmeldung startet:

```bash
sudo bash /home/pi/synlux_BR3/install_service.sh
```

Das Skript:

1. Stoppt eine ggf. manuell laufende `ampel_server.py`-Instanz.
2. Kopiert `ampel.service` nach `/etc/systemd/system/`.
3. `systemctl daemon-reload`.
4. `systemctl enable ampel.service` — Autostart aktiv.
5. `systemctl restart ampel.service` — startet jetzt.
6. Zeigt den Status.

### Wichtige Kommandos danach

```bash
sudo systemctl status ampel       # Status anzeigen
sudo systemctl restart ampel      # neu starten (z. B. nach Code-Änderung)
sudo systemctl stop ampel         # anhalten (Lampen gehen aus)
sudo systemctl start ampel        # wieder starten
sudo systemctl disable ampel      # Autostart deaktivieren
journalctl -u ampel -f            # Logs live verfolgen
```

### Details zur Unit-Datei

```ini
[Service]
User=pi
WorkingDirectory=/home/pi/synlux_BR3
ExecStart=/usr/bin/python3 /home/pi/synlux_BR3/ampel_server.py 80

AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=true

KillSignal=SIGINT
TimeoutStopSec=5
Restart=on-failure
RestartSec=3
```

- Läuft **als User `pi`**, nicht als root. `pi` muss in der `gpio`-Gruppe sein (Standardeinstellung auf Pi OS).
- **Port 80**: `AmbientCapabilities=CAP_NET_BIND_SERVICE` erlaubt das Binden des privilegierten Ports, ohne den Prozess als root zu starten. `CapabilityBoundingSet=` und `NoNewPrivileges=true` engen das System weiter ein — nur diese eine Berechtigung, kein Privileg-Eskalations-Pfad.
- `KillSignal=SIGINT` statt SIGTERM: der `finally:`-Block im Python-Code wird ausgelöst, schaltet alle Lampen aus und gibt die GPIO-Lines sauber frei.
- `Restart=on-failure` mit 3 s Pause — bei Crash kommt der Server selbst zurück.
- Wartet auf `network-online.target`, damit der Server beim Boot nicht startet bevor das WLAN/LAN steht.

---

## Anpassen

### GPIO-Pins ändern

In `ampel_server.py` (und in den Diagnose-Skripten) gibt es eine zentrale Definition:

```python
LIGHTS = [("rot", 22), ("gelb", 23), ("gruen", 24)]
```

Pins anpassen und Service neu starten.

### Port ändern

Argument an den Server-Start anhängen:

```bash
python3 ampel_server.py 9000
```

Für den systemd-Service in `ampel.service` die Zeile anpassen:

```ini
ExecStart=/usr/bin/python3 /home/pi/synlux_BR3/ampel_server.py 9000
```

Dann `sudo cp` → `daemon-reload` → `restart`. Oder einfach erneut `install_service.sh` ausführen, wenn die Quelle aktualisiert wurde.

### Neuen Modus hinzufügen

1. Funktion `mode_<name>(ctrl, stop)` in `ampel_server.py` definieren. Konvention:

   ```python
   def mode_doppelblink(ctrl, stop):
       while not stop.is_set():
           ctrl.set_many({"rot": True, "gelb": True, "gruen": True})
           if stop.wait(0.15): return
           ctrl.set_many({"rot": False, "gelb": False, "gruen": False})
           if stop.wait(0.15): return
   ```

   `stop.wait(dauer)` gibt `True` zurück, wenn vorzeitig gestoppt wird — dann sofort returnen.

2. Eintrag im `MODES`-Dictionary ergänzen:

   ```python
   MODES = {
       ...
       "doppelblink": (mode_doppelblink, "Doppelblink"),
   }
   ```

3. Service neu starten — der Modus erscheint automatisch in der UI (die HTML-Seite holt die Modus-Liste serverseitig).

### UI-Farben/Layout anpassen

CSS und HTML stehen direkt als String `HTML_PAGE` in `ampel_server.py`. CSS-Variablen am Anfang (`:root`) sind die einfachsten Stellschrauben (`--rot`, `--gelb`, `--gruen`, `--accent-a`, `--accent-b`, `--bg`).

---

## Fehlerbehebung

### „Device or resource busy" beim Start

Eine andere `ampel_server.py`-Instanz hält die GPIO-Lines noch.

```bash
pgrep -af ampel_server.py            # Welche Prozesse laufen?
sudo systemctl stop ampel             # Falls der Service läuft
pkill -INT -f ampel_server.py         # Notfalls: manuelle Instanz beenden
```

### Webseite erreichbar aber Lampen leuchten falsch

Verkabelung: Gelb und Grün sind sehr leicht zu vertauschen. Prüfen mit `python3 ampel_diag.py`. Wenn falsch → entweder Adern am Stecker tauschen oder `LIGHTS`-Tupel im Code anpassen.

### Webseite zeigt 200 OK aber Lampen reagieren nicht

GPIO-Zugriffsrechte fehlen. Sicherstellen, dass der ausführende User in der `gpio`-Gruppe ist:

```bash
id $USER | grep -o 'gpio'
# erwartet: "gpio"
```

Wenn nicht: `sudo usermod -aG gpio "$USER"`, einmal aus- und einloggen.

### Service crasht endlos (Restart-Loop)

```bash
journalctl -u ampel -n 50 --no-pager
```

zeigt die letzten 50 Log-Zeilen. Typische Ursachen:

- Port 80 (Service) bzw. 8080 (manuell) schon belegt → Port in `ampel.service` ändern.
- `python3-gpiod` nicht installiert → siehe [Installation](#installation).
- Datei verschoben oder Pfad in `ExecStart` falsch.

### Lampen leuchten nach manuellem `kill -9` weiter

Bei einem harten Kill läuft das `finally:` im Python-Code nicht. Lösung:

```bash
python3 -c "
import gpiod
from gpiod.line import Direction, Value
with gpiod.request_lines('/dev/gpiochip0', consumer='reset',
    config={p: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE) for p in (22,23,24)}) as r:
    pass
"
```

Oder einfach den Service kurz starten und sauber stoppen.

---

## Dateiübersicht

```
synlux_BR3/
├── ampel_diag.py            # Diagnose (Python)
├── ampel_diag.c             # Diagnose (C, Demo der libgpiod-C-API)
├── ampel_wild.py            # Standalone: 15 Sek wildes Blinken
├── ampel_sequenz.py         # Standalone: 60 Sek Lauflicht
├── ampel_server.py          # HAUPTANWENDUNG: Webserver mit Modi und HTML-UI
├── ampel.service            # systemd-Unit für Autostart
├── install_service.sh       # Installiert + aktiviert den Service
└── AMPEL.md                 # diese Doku
```

---

## Lizenz

MIT — siehe `LICENSE`.
