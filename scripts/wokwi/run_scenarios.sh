#!/usr/bin/env bash
# Run automated Wokwi scenarios (requires WOKWI_CLI_TOKEN + built firmware).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FW="$ROOT/firmware/esp32-s3"
cd "$FW"

if [[ -z "${WOKWI_CLI_TOKEN:-}" ]]; then
  echo "SKIP: WOKWI_CLI_TOKEN not configured — scenarios not executed."
  exit 0
fi

if ! command -v wokwi-cli >/dev/null 2>&1; then
  npm install -g wokwi-cli
fi

ELF=$(ls build/*.elf 2>/dev/null | head -1 || true)
if [[ -z "$ELF" ]]; then
  echo "No firmware ELF — build first with scripts/wokwi/build_firmware.sh"
  exit 1
fi

failed=0
for scenario in scenarios/*.yaml; do
  echo "==> $scenario"
  if ! wokwi-cli . --elf "$ELF" --scenario "$scenario" --timeout 30000; then
    echo "FAILED $scenario"
    failed=1
  fi
done

exit $failed
