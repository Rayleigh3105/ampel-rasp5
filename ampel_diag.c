#include <gpiod.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main() {
    struct gpiod_chip *chip = gpiod_chip_open("/dev/gpiochip0");
    if (!chip) { perror("open gpiochip0"); return 1; }

    unsigned int lines[] = {22, 23, 24};
    const char *names[] = {"ROT (GPIO 22)", "GELB (GPIO 23)", "GRUEN (GPIO 24)"};
    int nlines = 3;

    struct gpiod_line_settings *settings = gpiod_line_settings_new();
    gpiod_line_settings_set_direction(settings, GPIOD_LINE_DIRECTION_OUTPUT);
    gpiod_line_settings_set_output_value(settings, GPIOD_LINE_VALUE_INACTIVE);

    struct gpiod_line_config *line_cfg = gpiod_line_config_new();
    gpiod_line_config_add_line_settings(line_cfg, lines, nlines, settings);

    struct gpiod_request_config *req_cfg = gpiod_request_config_new();
    gpiod_request_config_set_consumer(req_cfg, "ampel-diag");

    struct gpiod_line_request *req = gpiod_chip_request_lines(chip, req_cfg, line_cfg);
    if (!req) { perror("request_lines"); return 1; }

    printf(">>> Start: alle 3 Pins explizit AUS (5 Sek beobachten)\n");
    for (int i = 0; i < nlines; i++)
        gpiod_line_request_set_value(req, lines[i], GPIOD_LINE_VALUE_INACTIVE);
    sleep(5);

    for (int i = 0; i < nlines; i++) {
        printf(">>> %s AN (5 Sek)\n", names[i]);
        fflush(stdout);
        gpiod_line_request_set_value(req, lines[i], GPIOD_LINE_VALUE_ACTIVE);
        sleep(5);
        gpiod_line_request_set_value(req, lines[i], GPIOD_LINE_VALUE_INACTIVE);
        printf("    %s AUS\n", names[i]);
        fflush(stdout);
        sleep(1);
    }

    printf(">>> Ende: alle aus, halten 3 Sek\n");
    sleep(3);

    gpiod_line_request_release(req);
    gpiod_chip_close(chip);
    return 0;
}
