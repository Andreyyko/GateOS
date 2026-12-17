#pragma once

#include <stdbool.h>

typedef struct {
  bool limit_open;
  bool limit_closed;
  bool photoelectric;
  bool obstruction;
  bool manual_button;
  bool power_ok;
  bool motor_relay;
  bool direction_open;
  bool direction_close;
} sensor_signals_t;

void gpio_io_init(void);
void gpio_io_read_inputs(sensor_signals_t *out);
void gpio_io_set_outputs(bool motor_relay, bool dir_open, bool dir_close);
void gpio_io_apply_demo_limits(float position_pct, sensor_signals_t *inout);
