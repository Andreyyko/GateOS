#pragma once

/* Demo / Wokwi defaults — override via menuconfig or build flags in production. */
#ifndef GATEOS_DEVICE_ID
#define GATEOS_DEVICE_ID "esp32-s3-lab-001"
#endif

#ifndef GATEOS_MQTT_HOST
#define GATEOS_MQTT_HOST "mqtt://host.wokwi.internal"
#endif

#ifndef GATEOS_MQTT_PORT
#define GATEOS_MQTT_PORT 1883
#endif

#ifndef GATEOS_MQTT_USER
#define GATEOS_MQTT_USER "gateos_device"
#endif

#ifndef GATEOS_MQTT_PASS
#define GATEOS_MQTT_PASS "mqtt_device_password_change_me"
#endif

#ifndef GATEOS_TOPIC_PREFIX
#define GATEOS_TOPIC_PREFIX "gateos"
#endif

#ifndef GATEOS_WIFI_SSID
#define GATEOS_WIFI_SSID "Wokwi-GUEST"
#endif

#ifndef GATEOS_WIFI_PASS
#define GATEOS_WIFI_PASS ""
#endif

#define GATEOS_HEARTBEAT_MS 5000
#define GATEOS_TELEMETRY_MS 500
#define GATEOS_OPEN_MS 4000
#define GATEOS_CLOSE_MS 4000
