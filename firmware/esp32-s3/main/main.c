#include <string.h>

#include "command_handler.h"
#include "config.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "gpio_io.h"
#include "mqtt_bridge.h"
#include "nvs_flash.h"
#include "telemetry.h"

static const char *TAG = "gateos_main";

static void wifi_init(void) {
  ESP_ERROR_CHECK(esp_netif_init());
  ESP_ERROR_CHECK(esp_event_loop_create_default());
  esp_netif_create_default_wifi_sta();
  wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
  ESP_ERROR_CHECK(esp_wifi_init(&cfg));
  wifi_config_t wifi_config = {0};
  strncpy((char *)wifi_config.sta.ssid, GATEOS_WIFI_SSID, sizeof(wifi_config.sta.ssid));
  strncpy((char *)wifi_config.sta.password, GATEOS_WIFI_PASS, sizeof(wifi_config.sta.password));
  ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
  ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
  ESP_ERROR_CHECK(esp_wifi_start());
  ESP_ERROR_CHECK(esp_wifi_connect());
}

static void control_task(void *arg) {
  (void)arg;
  int hb = 0;
  while (1) {
    command_handler_tick();
    if (++hb >= (GATEOS_HEARTBEAT_MS / GATEOS_TELEMETRY_MS)) {
      hb = 0;
      if (mqtt_bridge_connected()) {
        status_publish_online();
      }
    }
    vTaskDelay(pdMS_TO_TICKS(GATEOS_TELEMETRY_MS));
  }
}

void app_main(void) {
  ESP_LOGI(TAG, "GateOS ESP32-S3 lab firmware starting device_id=%s", GATEOS_DEVICE_ID);
  ESP_ERROR_CHECK(nvs_flash_init());
  wifi_init();
  gpio_io_init();
  mqtt_bridge_start(command_handler_on_message);
  xTaskCreate(control_task, "gateos_ctrl", 8192, NULL, 5, NULL);
}
