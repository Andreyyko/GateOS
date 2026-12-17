#pragma once

#include <stdbool.h>

typedef void (*mqtt_cmd_cb_t)(const char *json, int len);

void mqtt_bridge_start(mqtt_cmd_cb_t on_command);
bool mqtt_bridge_connected(void);
void mqtt_bridge_publish(const char *leaf, const char *payload, int qos, bool retain);
