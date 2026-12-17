#!/usr/bin/env bash
# Launch Wokwi CLI simulation for GateOS ESP32-S3 lab firmware.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FW="$ROOT/firmware/esp32-s3"
cd "$FW"

if [[ -z "${WOKWI_CLI_TOKEN:-}" ]]; then
  echo "WOKWI_CLI_TOKEN is not set."
  echo "Create a token at https://wokwi.com/dashboard/ci and export it."
  echo "The token must never be committed or exposed to the browser."
  exit 2
fi

if [[ ! -f build/gateos_esp32_s3.elf && ! -f build/*.elf ]]; then
  echo "Firmware ELF missing — run scripts/wokwi/build_firmware.sh first."
  exit 1
fi

# Prefer project binary name; fall back to first elf in build/
ELF=$(ls build/gateos_esp32_s3.elf 2>/dev/null || ls build/*.elf | head -1)
BIN=$(ls build/gateos_esp32_s3.bin 2>/dev/null || ls build/*.bin | head -1 || true)

if ! command -v wokwi-cli >/dev/null 2>&1; then
  echo "Installing wokwi-cli via npm..."
  npm install -g wokwi-cli
fi

echo "Starting Wokwi simulation (interactive). Ctrl+C to stop."
exec wokwi-cli . --elf "$ELF" ${BIN:+--firmware "$BIN"}
