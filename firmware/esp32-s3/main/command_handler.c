#include "command_handler.h"

#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "config.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "gate_fsm.h"
#include "gpio_io.h"
#include "telemetry.h"

static gate_state_t s_state = GATE_CLOSED;
static float s_pos = 0.0f;
static float s_start_pos = 0.0f;
static bool s_moving;
static bool s_opening;
static int64_t s_move_start_us;
static char s_active_cmd[64];
static sensor_signals_t s_sensors;

static void stop_motion(const char *reason) {
  s_moving = false;
  gpio_io_set_outputs(false, false, false);
  s_sensors.motor_relay = false;
  s_sensors.direction_open = false;
  s_sensors.direction_close = false;
  if (s_state == GATE_OPENING || s_state == GATE_CLOSING) {
    s_state = GATE_STOPPED;
  }
  if (s_active_cmd[0]) {
    ack_publish(s_active_cmd, "FAILED", reason, s_state);
    s_active_cmd[0] = 0;
  }
}

void command_handler_on_message(const char *json, int len) {
  char *buf = calloc(1, (size_t)len + 1);
  if (!buf) return;
  memcpy(buf, json, (size_t)len);
  cJSON *root = cJSON_Parse(buf);
  free(buf);
  if (!root) return;

  const cJSON *action = cJSON_GetObjectItem(root, "action");
  const cJSON *cid = cJSON_GetObjectItem(root, "command_id");
  if (!cJSON_IsString(action) || !cJSON_IsString(cid)) {
    cJSON_Delete(root);
    return;
  }

  gate_cmd_t cmd = CMD_STOP;
  if (strcmp(action->valuestring, "OPEN") == 0) cmd = CMD_OPEN;
  else if (strcmp(action->valuestring, "CLOSE") == 0) cmd = CMD_CLOSE;
  else if (strcmp(action->valuestring, "STOP") == 0) cmd = CMD_STOP;
  else if (strcmp(action->valuestring, "RESET_FAULT") == 0) cmd = CMD_RESET_FAULT;
  else if (strcmp(action->valuestring, "INJECT_FAULT") == 0) cmd = CMD_INJECT_FAULT;

  if (!gate_can_accept(s_state, cmd)) {
    ack_publish(cid->valuestring, "FAILED", "invalid transition", s_state);
    cJSON_Delete(root);
    return;
  }

  ack_publish(cid->valuestring, "ACCEPTED", NULL, s_state);

  if (cmd == CMD_STOP) {
    stop_motion("STOP");
    event_publish("COMMAND_STOP", "INFO", "Stop requested", s_state);
    cJSON_Delete(root);
    return;
  }

  if (cmd == CMD_RESET_FAULT) {
    s_state = GATE_STOPPED;
    ack_publish(cid->valuestring, "COMPLETED", "fault cleared", s_state);
    cJSON_Delete(root);
    return;
  }

  if (cmd == CMD_INJECT_FAULT) {
    s_sensors.obstruction = true;
    event_publish("OBSTRUCTION_DETECTED", "WARNING", "Injected obstruction", s_state);
    if (s_moving && !s_opening) stop_motion("obstruction");
    ack_publish(cid->valuestring, "COMPLETED", "fault injected", s_state);
    cJSON_Delete(root);
    return;
  }

  strncpy(s_active_cmd, cid->valuestring, sizeof(s_active_cmd) - 1);
  s_moving = true;
  s_opening = (cmd == CMD_OPEN);
  s_state = s_opening ? GATE_OPENING : GATE_CLOSING;
  s_start_pos = s_pos;
  s_move_start_us = esp_timer_get_time();
  gpio_io_set_outputs(true, s_opening, !s_opening);
  s_sensors.motor_relay = true;
  s_sensors.direction_open = s_opening;
  s_sensors.direction_close = !s_opening;
  ack_publish(cid->valuestring, "EXECUTING", NULL, s_state);
  cJSON_Delete(root);
}

void command_handler_tick(void) {
  sensor_signals_t raw;
  gpio_io_read_inputs(&raw);
  /* Preserve injected obstruction unless cleared by physical low + not injecting */
  bool injected = s_sensors.obstruction && !raw.obstruction;
  s_sensors = raw;
  if (injected) s_sensors.obstruction = true;
  if (!s_sensors.power_ok) {
    /* Wokwi: unconnected pin may read 0 — default power OK when undriven in demo */
    s_sensors.power_ok = true;
  }
  gpio_io_apply_demo_limits(s_pos, &s_sensors);

  if (s_moving) {
    if (raw.power_ok == false) {
      /* only fault if pin explicitly driven; skip for floating demo */
    }
    if (!s_opening && (s_sensors.obstruction || s_sensors.photoelectric)) {
      event_publish(s_sensors.obstruction ? "OBSTRUCTION_DETECTED" : "PHOTOELECTRIC_TRIP",
                    "WARNING", "Safety interrupt while closing", s_state);
      stop_motion("safety interrupt");
    } else {
      int64_t elapsed = esp_timer_get_time() - s_move_start_us;
      float dur_us = (s_opening ? GATEOS_OPEN_MS : GATEOS_CLOSE_MS) * 1000.0f;
      float progress = (float)elapsed / dur_us;
      if (progress > 1.0f) progress = 1.0f;
      float end = s_opening ? 100.0f : 0.0f;
      s_pos = s_start_pos + (end - s_start_pos) * progress;

      telemetry_publish(s_state, s_pos, progress * 100.0f, &s_sensors);

      if (progress >= 1.0f || (s_opening && s_sensors.limit_open) ||
          (!s_opening && s_sensors.limit_closed)) {
        s_pos = end;
        s_state = s_opening ? GATE_OPEN : GATE_CLOSED;
        s_moving = false;
        gpio_io_set_outputs(false, false, false);
        s_sensors.motor_relay = false;
        s_sensors.direction_open = false;
        s_sensors.direction_close = false;
        if (s_active_cmd[0]) {
          ack_publish(s_active_cmd, "COMPLETED", NULL, s_state);
          s_active_cmd[0] = 0;
        }
        telemetry_publish(s_state, s_pos, -1.0f, &s_sensors);
      }
      return;
    }
  }

  telemetry_publish(s_state, s_pos, -1.0f, &s_sensors);
}
