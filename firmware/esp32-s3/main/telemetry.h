#pragma once

#include "gate_fsm.h"
#include "gpio_io.h"

void telemetry_publish(gate_state_t state, float position_pct, float movement_progress_pct,
                       const sensor_signals_t *sensors);
void status_publish_online(void);
void ack_publish(const char *command_id, const char *status, const char *message,
                 gate_state_t state);
void event_publish(const char *event_type, const char *severity, const char *message,
                   gate_state_t state);
