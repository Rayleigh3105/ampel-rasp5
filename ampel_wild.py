#!/usr/bin/env python3
import gpiod
import random
import time
from gpiod.line import Direction, Value

LINES = {22: "ROT", 23: "GELB", 24: "GRUEN"}
DURATION = 15.0

with gpiod.request_lines(
    "/dev/gpiochip0",
    consumer="ampel-wild",
    config={
        gpio: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
        for gpio in LINES
    },
) as request:

    print(f">>> Wildes Blinken für {DURATION:.0f} Sek", flush=True)
    end = time.monotonic() + DURATION
    while time.monotonic() < end:
        for gpio in LINES:
            request.set_value(gpio, Value.ACTIVE if random.random() < 0.5 else Value.INACTIVE)
        time.sleep(random.uniform(0.04, 0.18))

    for gpio in LINES:
        request.set_value(gpio, Value.INACTIVE)
    print(">>> Fertig.", flush=True)
