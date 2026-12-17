#include "telemetry.h"

#include <stdio.h>
#include <string.h>
#include <time.h>

#include "cJSON.h"
#include "config.h"
#include "mqtt_bridge.h"

static void iso_now(char *buf, size_t n) {
  time_t t = time(NULL);
  struct tm tm;
  gmtime_r(&t, &tm);
  strftime(buf, n, "%Y-%m-%dT%H:%M:%SZ", &tm);
}

void telemetry_publish(gate_state_t state, float position_pct, float movement_progress_pct,
                       const sensor_signals_t *sensors) {
  char ts[32];
  iso_now(ts, sizeof(ts));
  cJSON *root = cJSON_CreateObject();
  cJSON_AddStringToObject(root, "device_id", GATEOS_DEVICE_ID);
  cJSON_AddStringToObject(root, "timestamp", ts);
  cJSON_AddStringToObject(root, "gate_state", gate_state_str(state));
  cJSON_AddNumberToObject(root, "position_pct", position_pct);
  if (movement_progress_pct >= 0) {
    cJSON_AddNumberToObject(root, "movement_progress_pct", movement_progress_pct);
  } else {
    cJSON_AddNullToObject(root, "movement_progress_pct");
  }
  cJSON *s = cJSON_CreateObject();
  cJSON_AddBoolToObject(s, "limit_open", sensors->limit_open);
  cJSON_AddBoolToObject(s, "limit_closed", sensors->limit_closed);
  cJSON_AddBoolToObject(s, "photoelectric", sensors->photoelectric);
  cJSON_AddBoolToObject(s, "obstruction", sensors->obstruction);
  cJSON_AddBoolToObject(s, "manual_button", sensors->manual_button);
  cJSON_AddBoolToObject(s, "power_ok", sensors->power_ok);
  cJSON_AddBoolToObject(s, "motor_relay", sensors->motor_relay);
  cJSON_AddBoolToObject(s, "direction_open", sensors->direction_open);
  cJSON_AddBoolToObject(s, "direction_close", sensors->direction_close);
  cJSON_AddItemToObject(root, "sensors", s);
  cJSON_AddStringToObject(root, "firmware_version", "0.8.0-lab");
  char *payload = cJSON_PrintUnformatted(root);
  if (payload) {
    mqtt_bridge_publish("telemetry", payload, 1, false);
    cJSON_free(payload);
  }
  cJSON_Delete(root);
}

void status_publish_online(void) {
  char ts[32];
  iso_now(ts, sizeof(ts));
  cJSON *root = cJSON_CreateObject();
  cJSON_AddStringToObject(root, "device_id", GATEOS_DEVICE_ID);
  cJSON_AddStringToObject(root, "connection", "ONLINE");
  cJSON_AddStringToObject(root, "firmware_version", "0.8.0-lab");
  cJSON_AddStringToObject(root, "hardware_model", "esp32-s3-gateos-lab");
  cJSON *caps = cJSON_CreateArray();
  cJSON_AddItemToArray(caps, cJSON_CreateString("OPEN"));
  cJSON_AddItemToArray(caps, cJSON_CreateString("CLOSE"));
  cJSON_AddItemToArray(caps, cJSON_CreateString("STOP"));
  cJSON_AddItemToArray(caps, cJSON_CreateString("TELEMETRY"));
  cJSON_AddItemToObject(root, "capabilities", caps);
  cJSON_AddStringToObject(root, "timestamp", ts);
  char *payload = cJSON_PrintUnformatted(root);
  if (payload) {
    mqtt_bridge_publish("status", payload, 1, true);
    cJSON_free(payload);
  }
  cJSON_Delete(root);
}

void ack_publish(const char *command_id, const char *status, const char *message,
                 gate_state_t state) {
  char ts[32];
  iso_now(ts, sizeof(ts));
  cJSON *root = cJSON_CreateObject();
  cJSON_AddStringToObject(root, "command_id", command_id);
  cJSON_AddStringToObject(root, "device_id", GATEOS_DEVICE_ID);
  cJSON_AddStringToObject(root, "status", status);
  if (message) cJSON_AddStringToObject(root, "message", message);
  cJSON_AddStringToObject(root, "gate_state", gate_state_str(state));
  cJSON_AddStringToObject(root, "timestamp", ts);
  char *payload = cJSON_PrintUnformatted(root);
  if (payload) {
    mqtt_bridge_publish("ack", payload, 1, false);
    cJSON_free(payload);
  }
  cJSON_Delete(root);
}

void event_publish(const char *event_type, const char *severity, const char *message,
                   gate_state_t state) {
  char ts[32];
  iso_now(ts, sizeof(ts));
  cJSON *root = cJSON_CreateObject();
  cJSON_AddStringToObject(root, "device_id", GATEOS_DEVICE_ID);
  cJSON_AddStringToObject(root, "event_type", event_type);
  cJSON_AddStringToObject(root, "severity", severity);
  if (message) cJSON_AddStringToObject(root, "message", message);
  cJSON_AddStringToObject(root, "gate_state", gate_state_str(state));
  cJSON_AddStringToObject(root, "timestamp", ts);
  cJSON_AddObjectToObject(root, "payload");
  char *payload = cJSON_PrintUnformatted(root);
  if (payload) {
    mqtt_bridge_publish("events", payload, 1, false);
    cJSON_free(payload);
  }
  cJSON_Delete(root);
}
