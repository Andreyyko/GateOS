#pragma once

#include <stdbool.h>

typedef enum {
  GATE_CLOSED = 0,
  GATE_OPENING,
  GATE_OPEN,
  GATE_CLOSING,
  GATE_STOPPED,
  GATE_FAULT,
  GATE_UNKNOWN,
} gate_state_t;

typedef enum {
  CMD_OPEN = 0,
  CMD_CLOSE,
  CMD_STOP,
  CMD_RESET_FAULT,
  CMD_INJECT_FAULT,
} gate_cmd_t;

const char *gate_state_str(gate_state_t s);
bool gate_can_accept(gate_state_t state, gate_cmd_t cmd);
