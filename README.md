<div align="center">

# ampel-rasp5

**Webgesteuerte 3-Lampen-Party-Ampel für den Raspberry Pi**

13 Modi · mobile-optimierte UI · systemd-Autostart · keine externen Dependencies

![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%204%2F5-c51a4a?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![libgpiod](https://img.shields.io/badge/GPIO-libgpiod%20v2-555?style=flat-square)
![Autostart](https://img.shields.io/badge/Autostart-systemd-fbb040?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-22b14b?style=flat-square)

[Schnellstart](#schnellstart) · [Modi](#modi-im-überblick) · [Architektur](#architektur) · [Vollständige Doku](AMPEL.md)

</div>

---

## Idee

Eine echte Ampel hängt im Partyraum. Jeder Gast holt sein Handy raus, öffnet eine lokale Web-Adresse und steuert die Lampen — entweder manuell oder über fertige Modi vom Lauflicht über Polizei-Blinken bis SOS-Morse. Beim Stromeinschalten startet alles von selbst; kein Bildschirm, keine Tastatur, kein Login nötig.

```mermaid
flowchart LR
    P["Handy<br/>Browser"] -- WLAN --> S["Raspberry&nbsp;Pi<br/>Port 80"]
    S -- GPIO&nbsp;22 --> R((ROT))
    S -- GPIO&nbsp;23 --> Y((GELB))
    S -- GPIO&nbsp;24 --> G((GRÜN))
    style R fill:#ff2236,color:#fff,stroke:#ff5a6e,stroke-width:2px
    style Y fill:#ffb800,color:#222,stroke:#ffd24a,stroke-width:2px
    style G fill:#1cd96b,color:#fff,stroke:#3dffa0,stroke-width:2px
```

## Features

- **Mobile Web-UI** — passt ohne Scrollen in den Viewport, Wake-Lock hält das Handy wach, Vibration als Feedback, Add-to-Homescreen-tauglich
- **13 Modi** — von echter Ampelphase bis Stroboskop, Disco und Morse-SOS
- **REST-API** — saubere JSON-Endpunkte für externe Steuerung oder Automation
- **Sauberer Modus-Wechsel** — alter Thread wird vorm Start des neuen vollständig gestoppt, keine flackernden Übergänge
- **Garantiertes Aufräumen** — beim systemd-Stop gehen alle Lampen aus (`KillSignal=SIGINT` triggert `finally:`-Block)
- **Autostart per systemd** — Pi einstecken, Ampel ist da
- **Keine externen Python-Dependencies** außer `gpiod` (Stdlib `http.server`)
- **libgpiod v2** — funktioniert auf Pi 4 und Pi 5 (alte sysfs-GPIO gibt's am Pi 5 nicht mehr)

## Hardware

| Lampe | GPIO (BCM) | Header-Pin |
|------|-----------:|----------:|
| ROT  | 22 | 15 |
| GELB | 23 | 16 |
| GRÜN | 24 | 18 |
| GND  | —  | 6, 9, 14, 20, 25, 30, 34, 39 |

> Der Pi gibt **3,3 V Logikpegel** aus — Lampen brauchen eine eigene Stromversorgung. Das Schalten erfolgt über ein **Relais-** oder **MOSFET-Modul** dazwischen. Niemals direkt eine 230-V-Last an einen GPIO!

```mermaid
flowchart TD
    subgraph Pi["Raspberry Pi"]
        G22["GPIO 22"]
        G23["GPIO 23"]
        G24["GPIO 24"]
        GND["GND"]
    end
    subgraph Relay["3-Kanal Relais- / MOSFET-Modul"]
        K1["Kanal 1"]
        K2["Kanal 2"]
        K3["Kanal 3"]
    end
    PSU["Lampen-Netzteil<br/>230 V oder 12 V"]
    R(("ROT"))
    Y(("GELB"))
    Gr(("GRÜN"))

    G22 --> K1
    G23 --> K2
    G24 --> K3
    GND -.- Relay
    K1 --> R
    K2 --> Y
    K3 --> Gr
    PSU --- R
    PSU --- Y
    PSU --- Gr

    style R fill:#ff2236,color:#fff,stroke:#ff5a6e,stroke-width:2px
    style Y fill:#ffb800,color:#222,stroke:#ffd24a,stroke-width:2px
    style Gr fill:#1cd96b,color:#fff,stroke:#3dffa0,stroke-width:2px
    style PSU fill:#222,color:#eee
```

## Schnellstart

```bash
# 1. python-gpiod installieren (einmalig)
sudo apt install -y python3-gpiod

# 2. Verkabelung prüfen — jede Lampe leuchtet 5 Sek nacheinander
python3 ampel_diag.py

# 3. Webserver starten (manuell zum Testen — Default-Port 8080)
python3 ampel_server.py
```

Im Browser am Handy im selben WLAN öffnen:

```
http://<pi-hostname>.local:8080/   # via mDNS, ohne IP merken
http://<pi-ip>:8080/               # alternativ
```

Die Pi-IP findet man mit `hostname -I`.

### Beim Booten automatisch starten (Port 80)

```bash
sudo bash install_service.sh
```

Das Skript installiert die `ampel.service` als systemd-Unit, aktiviert Autostart und startet den Server **auf Port 80**. Die Web-UI ist danach ohne Port-Angabe erreichbar:

```
http://<pi-hostname>.local/
```

Der Service erhält dafür nur die Capability `CAP_NET_BIND_SERVICE` — er läuft weiterhin als unprivilegierter User `pi`, nicht als root.

## Modi im Überblick

| Modus | Was passiert | Akzent in UI |
|---|---|---|
| `manuell` | Lampen einzeln antippen (wird auch automatisch aktiv, sobald man eine Lampe drückt) | — |
| `alle_an` | Alle drei dauerhaft an | R-Y-G Verlauf |
| `aus` | Alle aus | rote Kachel unten rechts |
| `ampel` | rot 3 s → rot+gelb 1 s → grün 3 s → gelb 1 s | Drittel R / Y / G |
| `lauflicht` | rot → gelb → grün, 350 ms | Verlauf R → Y → G |
| `lauflicht_schnell` | wie oben, 90 ms | wie oben |
| `strobo` | Alle synchron, 10 Hz | weißer Lichtstrich |
| `polizei` | Rot ↔ Grün, 4 Hz | R / G Hälften |
| `wild` | Zufallsblinken, zufällige Dauern (40–180 ms) | bunt-zufällig |
| `disco` | 8 vordefinierte Pattern, zufällig getriggert | Regenbogen |
| `herzschlag` | Lub-Dub-Doppelpuls, ca. 1 Hz | rot |
| `pingpong` | R → Y → G → Y → … | R ↔ G mit Lücke |
| `sos` | Morse: · · · — — — · · ·  | Punkt-Muster |

## Architektur

`ampel_server.py` ist ein einziger Python-Prozess mit drei Schichten:

```mermaid
sequenceDiagram
    actor User as Gast (Handy)
    participant UI as Web-UI
    participant Srv as HTTP-Handler
    participant Run as Runner
    participant Thr as Modus-Thread
    participant GPIO as gpiod

    User->>UI: Tippt "disco"
    UI->>Srv: POST /api/mode/disco
    Srv->>Run: set_mode("disco")
    Run->>Thr: stop_event.set()
    Note right of Thr: alter Thread<br/>beendet sich sauber
    Run->>Thr: start neuen Thread
    Srv-->>UI: JSON: {mode:"disco", ...}
    loop bis Stop-Event
        Thr->>GPIO: set_many(pattern)
        GPIO-->>Thr: ok
        Thr->>Thr: sleep(80–220 ms)
    end
    UI->>UI: Active-Kachel mit Shimmer-Animation
```

**Komponenten in `ampel_server.py`:**

| Klasse / Modul | Aufgabe |
|---|---|
| `Controller` | Hält die `gpiod.LineRequest`, atomar via `Lock`, kennt aktuellen Lichtzustand |
| `Runner` | Managed genau einen aktiven Modus-Thread; Wechsel = `stop_event.set()` + `join()` + neuer Thread |
| `MODES` | Dict `name → (function, label)`; Funktionen sind reguläre Worker, die auf `stop_event.wait(seconds)` reagieren |
| `Handler` | `BaseHTTPRequestHandler` — serviert die einseitige HTML-UI und JSON-API ohne Framework |

## REST-API

| Methode | Pfad | Wirkung |
|--------:|------|--------|
| `GET`  | `/`  | HTML-Steuer-UI |
| `GET`  | `/api/state` | aktueller Zustand als JSON |
| `POST` | `/api/light/{rot\|gelb\|gruen}` | togglet einzelne Lampe, wechselt in `manuell` |
| `POST` | `/api/mode/{name}` | aktiviert Modus |

Antwort immer:
```json
{ "lights": { "rot": true, "gelb": false, "gruen": false }, "mode": "manuell" }
```

Beispiele:
```bash
curl http://pi.local/api/state
curl -X POST http://pi.local/api/light/rot
curl -X POST http://pi.local/api/mode/disco
curl -X POST http://pi.local/api/mode/aus
```

## Repository

```
ampel-rasp5/
├── ampel_server.py        ← Hauptanwendung: Webserver + UI + Modi
├── ampel_diag.py / .c     ← GPIO-Verkabelungs-Diagnose
├── ampel_wild.py          ← Standalone-Skript: 15 Sek wild blinken
├── ampel_sequenz.py       ← Standalone-Skript: 60 Sek Lauflicht
├── ampel.service          ← systemd-Unit
├── install_service.sh     ← installiert + aktiviert den Service
├── AMPEL.md               ← ausführliche Doku
└── README.md              ← diese Datei
```

## Dokumentation

Tiefergehend mit Pin-Layout, Anpassung, Troubleshooting, neuen Modi hinzufügen:

→ **[AMPEL.md](AMPEL.md)**

## Lizenz

[MIT](LICENSE)

---

<div align="center">

> **Hinweis:** Stroboskop / Wild / Disco enthalten schnelle Helligkeitswechsel.<br/>Personen mit photosensitiver Epilepsie sollten vorsichtig sein.

</div>
