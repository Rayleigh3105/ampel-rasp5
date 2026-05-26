#!/usr/bin/env python3
import gpiod
import time
from gpiod.line import Direction, Value

LINES = {22: "ROT", 23: "GELB", 24: "GRUEN"}

with gpiod.request_lines(
    "/dev/gpiochip0",
    consumer="ampel-diag",
    config={
        gpio: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
        for gpio in LINES
    },
) as request:

    print(">>> Start: alle AUS — schau 5 Sek auf die Ampel. Leuchtet ROT trotzdem?", flush=True)
    for gpio in LINES:
        request.set_value(gpio, Value.INACTIVE)
    time.sleep(5)

    for gpio, name in LINES.items():
        print(f">>> {name} (GPIO {gpio}) AN für 5 Sek", flush=True)
        request.set_value(gpio, Value.ACTIVE)
        time.sleep(5)
        request.set_value(gpio, Value.INACTIVE)
        print(f"    {name} AUS", flush=True)
        time.sleep(1)

    print(">>> Fertig — Pins werden jetzt freigegeben.", flush=True)
