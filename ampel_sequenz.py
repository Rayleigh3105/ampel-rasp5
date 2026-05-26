#!/usr/bin/env python3
import gpiod
import time
from gpiod.line import Direction, Value

SEQUENCE = [(22, "ROT"), (23, "GELB"), (24, "GRUEN")]
DURATION = 60.0
STEP = 0.4

with gpiod.request_lines(
    "/dev/gpiochip0",
    consumer="ampel-seq",
    config={
        gpio: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
        for gpio, _ in SEQUENCE
    },
) as request:

    print(f">>> Lauflicht ROT→GELB→GRÜN für {DURATION:.0f} Sek", flush=True)
    end = time.monotonic() + DURATION
    while time.monotonic() < end:
        for gpio, _ in SEQUENCE:
            for g, _ in SEQUENCE:
                request.set_value(g, Value.ACTIVE if g == gpio else Value.INACTIVE)
            time.sleep(STEP)
            if time.monotonic() >= end:
                break

    for gpio, _ in SEQUENCE:
        request.set_value(gpio, Value.INACTIVE)
    print(">>> Fertig.", flush=True)
