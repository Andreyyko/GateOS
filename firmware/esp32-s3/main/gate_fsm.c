#include "gate_fsm.h"

const char *gate_state_str(gate_state_t s) {
  switch (s) {
    case GATE_CLOSED: return "CLOSED";
    case GATE_OPENING: return "OPENING";
    case GATE_OPEN: return "OPEN";
    case GATE_CLOSING: return "CLOSING";
    case GATE_STOPPED: return "STOPPED";
    case GATE_FAULT: return "FAULT";
    default: return "UNKNOWN";
  }
}

bool gate_can_accept(gate_state_t state, gate_cmd_t cmd) {
  if (cmd == CMD_STOP) {
    return state == GATE_OPENING || state == GATE_CLOSING;
  }
  if (cmd == CMD_RESET_FAULT) {
    return state == GATE_FAULT;
  }
  if (cmd == CMD_OPEN) {
    return state == GATE_CLOSED || state == GATE_STOPPED;
  }
  if (cmd == CMD_CLOSE) {
    return state == GATE_OPEN || state == GATE_STOPPED;
  }
  if (cmd == CMD_INJECT_FAULT) {
    return true;
  }
  return false;
}
