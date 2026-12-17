#include "gpio_io.h"

#include "driver/gpio.h"
#include "gpio_config.generated.h"

void gpio_io_init(void) {
  gpio_config_t in = {
      .pin_bit_mask = (1ULL << GATEOS_GPIO_LIMIT_OPEN) | (1ULL << GATEOS_GPIO_LIMIT_CLOSED) |
                      (1ULL << GATEOS_GPIO_PHOTOELECTRIC) | (1ULL << GATEOS_GPIO_OBSTRUCTION) |
                      (1ULL << GATEOS_GPIO_MANUAL_BUTTON) | (1ULL << GATEOS_GPIO_POWER_OK),
      .mode = GPIO_MODE_INPUT,
      .pull_up_en = GPIO_PULLUP_DISABLE,
      .pull_down_en = GPIO_PULLDOWN_ENABLE,
      .intr_type = GPIO_INTR_DISABLE,
  };
  gpio_config(&in);

  gpio_config_t out = {
      .pin_bit_mask = (1ULL << GATEOS_GPIO_MOTOR_RELAY) | (1ULL << GATEOS_GPIO_DIRECTION_OPEN) |
                      (1ULL << GATEOS_GPIO_DIRECTION_CLOSE),
      .mode = GPIO_MODE_OUTPUT,
      .pull_up_en = GPIO_PULLUP_DISABLE,
      .pull_down_en = GPIO_PULLDOWN_DISABLE,
      .intr_type = GPIO_INTR_DISABLE,
  };
  gpio_config(&out);
  gpio_io_set_outputs(false, false, false);
}

void gpio_io_read_inputs(sensor_signals_t *out) {
  out->limit_open = gpio_get_level(GATEOS_GPIO_LIMIT_OPEN) == 1;
  out->limit_closed = gpio_get_level(GATEOS_GPIO_LIMIT_CLOSED) == 1;
  out->photoelectric = gpio_get_level(GATEOS_GPIO_PHOTOELECTRIC) == 1;
  out->obstruction = gpio_get_level(GATEOS_GPIO_OBSTRUCTION) == 1;
  out->manual_button = gpio_get_level(GATEOS_GPIO_MANUAL_BUTTON) == 1;
  out->power_ok = gpio_get_level(GATEOS_GPIO_POWER_OK) == 1;
  out->motor_relay = gpio_get_level(GATEOS_GPIO_MOTOR_RELAY) == 1;
  out->direction_open = gpio_get_level(GATEOS_GPIO_DIRECTION_OPEN) == 1;
  out->direction_close = gpio_get_level(GATEOS_GPIO_DIRECTION_CLOSE) == 1;
}

void gpio_io_set_outputs(bool motor_relay, bool dir_open, bool dir_close) {
  gpio_set_level(GATEOS_GPIO_MOTOR_RELAY, motor_relay ? 1 : 0);
  gpio_set_level(GATEOS_GPIO_DIRECTION_OPEN, dir_open ? 1 : 0);
  gpio_set_level(GATEOS_GPIO_DIRECTION_CLOSE, dir_close ? 1 : 0);
}

void gpio_io_apply_demo_limits(float position_pct, sensor_signals_t *inout) {
  /* When physical switches are not wired (lab), derive limits from position. */
  if (!inout->limit_open && !inout->limit_closed) {
    inout->limit_open = position_pct >= 99.5f;
    inout->limit_closed = position_pct <= 0.5f;
  }
}
