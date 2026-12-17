/**
 * GateOS DoorHan V1 — Wokwi wiring demo (not production firmware).
 *
 * Shows how ESP32 pulses two relays:
 *   GPIO4 → K1 START
 *   GPIO5 → K2 PED
 *
 * Open this folder in Wokwi (diagram.json + this sketch).
 * Real GateOS MQTT firmware lives in ../main (ESP-IDF) and uses a different lab pin map.
 */

static const int PIN_START = 4;
static const int PIN_PED = 5;
static const unsigned PULSE_MS = 400;
static const unsigned GAP_MS = 2000;

void pulse(int pin) {
  digitalWrite(pin, HIGH);
  delay(PULSE_MS);
  digitalWrite(pin, LOW);
}

void setup() {
  pinMode(PIN_START, OUTPUT);
  pinMode(PIN_PED, OUTPUT);
  digitalWrite(PIN_START, LOW);
  digitalWrite(PIN_PED, LOW);
  Serial.begin(115200);
  Serial.println("GateOS DoorHan V1 demo: GPIO4=START, GPIO5=PED");
}

void loop() {
  Serial.println("Pulse START (GPIO4)");
  pulse(PIN_START);
  delay(GAP_MS);

  Serial.println("Pulse PED (GPIO5)");
  pulse(PIN_PED);
  delay(GAP_MS);
}
