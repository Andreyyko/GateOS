idf_component_register(
  SRCS
    "main.c"
    "gate_fsm.c"
    "gpio_io.c"
    "mqtt_bridge.c"
    "telemetry.c"
    "command_handler.c"
  INCLUDE_DIRS "."
  REQUIRES
    nvs_flash
    esp_wifi
    esp_event
    esp_netif
    mqtt
    json
    driver
)
