#include "mqtt_bridge.h"

#include <stdio.h>
#include <string.h>

#include "config.h"
#include "esp_log.h"
#include "mqtt_client.h"

static const char *TAG = "gateos_mqtt";
static esp_mqtt_client_handle_t s_client;
static mqtt_cmd_cb_t s_cmd_cb;
static bool s_connected;

static void topic_for(char *buf, size_t n, const char *leaf) {
  snprintf(buf, n, "%s/devices/%s/%s", GATEOS_TOPIC_PREFIX, GATEOS_DEVICE_ID, leaf);
}

static void on_event(void *args, esp_event_base_t base, int32_t event_id, void *event_data) {
  esp_mqtt_event_handle_t ev = event_data;
  switch ((esp_mqtt_event_id_t)event_id) {
    case MQTT_EVENT_CONNECTED: {
      s_connected = true;
      char t[128];
      topic_for(t, sizeof(t), "commands");
      esp_mqtt_client_subscribe(s_client, t, 1);
      ESP_LOGI(TAG, "connected; subscribed %s", t);
      break;
    }
    case MQTT_EVENT_DISCONNECTED:
      s_connected = false;
      ESP_LOGW(TAG, "disconnected");
      break;
    case MQTT_EVENT_DATA:
      if (s_cmd_cb && ev->topic && strstr(ev->topic, "/commands")) {
        s_cmd_cb(ev->data, ev->data_len);
      }
      break;
    default:
      break;
  }
}

void mqtt_bridge_start(mqtt_cmd_cb_t on_command) {
  s_cmd_cb = on_command;
  char lwt_topic[128];
  topic_for(lwt_topic, sizeof(lwt_topic), "lwt");
  const char *lwt =
      "{\"device_id\":\"" GATEOS_DEVICE_ID
      "\",\"connection\":\"OFFLINE\",\"last_error\":\"LWT\",\"capabilities\":[\"OPEN\",\"CLOSE\","
      "\"STOP\",\"TELEMETRY\"]}";

  esp_mqtt_client_config_t cfg = {
      .broker.address.uri = GATEOS_MQTT_HOST,
      .credentials.username = GATEOS_MQTT_USER,
      .credentials.authentication.password = GATEOS_MQTT_PASS,
      .session.last_will.topic = lwt_topic,
      .session.last_will.msg = lwt,
      .session.last_will.qos = 1,
      .session.last_will.retain = true,
  };
  s_client = esp_mqtt_client_init(&cfg);
  esp_mqtt_client_register_event(s_client, ESP_EVENT_ANY_ID, on_event, NULL);
  esp_mqtt_client_start(s_client);
}

bool mqtt_bridge_connected(void) { return s_connected; }

void mqtt_bridge_publish(const char *leaf, const char *payload, int qos, bool retain) {
  if (!s_client) return;
  char t[128];
  topic_for(t, sizeof(t), leaf);
  esp_mqtt_client_publish(s_client, t, payload, 0, qos, retain ? 1 : 0);
}
