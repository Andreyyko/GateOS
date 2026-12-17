#!/usr/bin/env bash
# Build GateOS ESP32-S3 firmware with ESP-IDF (local or Docker).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FW="$ROOT/firmware/esp32-s3"
cd "$FW"

python3 "$ROOT/scripts/generate_gpio_artifacts.py"

if [[ -n "${IDF_PATH:-}" && -f "$IDF_PATH/export.sh" ]]; then
  # shellcheck disable=SC1091
  source "$IDF_PATH/export.sh"
  idf.py set-target esp32s3
  idf.py build
  echo "Built with local IDF → $FW/build"
  exit 0
fi

if command -v docker >/dev/null 2>&1; then
  echo "Building via espressif/idf Docker image..."
  docker run --rm -v "$FW:/project" -w /project espressif/idf:v5.2.1 \
    bash -lc 'idf.py set-target esp32s3 && idf.py build'
  echo "Built with Docker IDF → $FW/build"
  exit 0
fi

echo "ESP-IDF not found and Docker unavailable."
echo "Install ESP-IDF or Docker, then re-run."
exit 1
