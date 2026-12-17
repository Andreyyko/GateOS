#!/usr/bin/env bash
# GateOS Phase 7 stack verification — Definition of Done smoke checks.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API="${API_URL:-http://localhost:8000}"
SIM="${SIMULATOR_URL:-http://localhost:8100}"
WEB="${WEB_URL:-http://localhost:3000}"
EMAIL="${GATEOS_EMAIL:-owner@gateos.example}"
PASSWORD="${GATEOS_PASSWORD:-GateOS-Dev-Owner-1}"

echo "==> Health"
curl -fsS "$API/health" | tee /tmp/gateos-health.json
python3 - <<'PY'
import json
h=json.load(open("/tmp/gateos-health.json"))
assert h["status"]=="ok", h
assert h.get("phase",0)>=8, h
print("API phase", h.get("phase"), "version", h.get("version"))
PY
curl -fsS "$API/ready" | tee /tmp/gateos-ready.json
python3 - <<'PY'
import json
r=json.load(open("/tmp/gateos-ready.json"))
assert r["status"] in ("ready","degraded"), r
assert r["checks"]["database"] is True, r
print("ready", r["status"], "mqtt", r["checks"].get("mqtt"))
PY
curl -fsS "$SIM/health" | tee /tmp/gateos-sim.json
python3 - <<'PY'
import json
s=json.load(open("/tmp/gateos-sim.json"))
assert s["status"]=="ok", s
assert s.get("mqtt_connected") is True, s
print("simulator mqtt_connected", s["mqtt_connected"], "state", s.get("gate_state"))
PY
curl -fsS -o /dev/null -w "web_login=%{http_code}\n" "$WEB/login" | grep 200

echo "==> Login + org + gate"
TOKEN_JSON=$(curl -fsS -X POST "$API/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}")
TOKEN=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])' <<<"$TOKEN_JSON")
ORG=$(curl -fsS "$API/api/v1/organizations" -H "Authorization: Bearer $TOKEN" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["id"])')
GATE=$(curl -fsS "$API/api/v1/gates" -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["items"][0]["id"])')
DEVICE=$(curl -fsS "$API/api/v1/devices" -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin)["items"][0]; print(d["id"], d["connection_status"], d["external_id"])')
echo "org=$ORG gate=$GATE device=$DEVICE"

echo "==> OPEN command lifecycle"
CMD=$(curl -fsS -X POST "$API/api/v1/gates/$GATE/commands" \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  -H 'Content-Type: application/json' \
  -d '{"action":"OPEN","expires_in":30}')
CMD_ID=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])' <<<"$CMD")
echo "command=$CMD_ID"
for i in $(seq 1 40); do
  STATUS=$(curl -fsS "$API/api/v1/commands/$CMD_ID" \
    -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])')
  echo "  poll $i status=$STATUS"
  if [[ "$STATUS" == "COMPLETED" || "$STATUS" == "FAILED" || "$STATUS" == "EXPIRED" ]]; then
    break
  fi
  sleep 0.5
done
[[ "$STATUS" == "COMPLETED" ]] || { echo "OPEN did not complete: $STATUS"; exit 1; }

GATE_STATE=$(curl -fsS "$API/api/v1/gates/$GATE" \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  | python3 -c 'import json,sys; g=json.load(sys.stdin); print(g["reported_state"], g.get("position_pct"))')
echo "gate after open: $GATE_STATE"
python3 - <<PY
state, pos = """$GATE_STATE""".split(" ", 1)
assert state == "OPEN", state
assert float(pos) >= 99.0, pos
print("position OK")
PY

echo "==> Events persisted"
EVENTS=$(curl -fsS "$API/api/v1/events?page_size=5" \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG")
python3 - <<PY
import json
d=json.loads('''$EVENTS''')
assert d["meta"]["total"] >= 1, d
print("events total", d["meta"]["total"])
PY

echo "==> CLOSE back to idle"
curl -fsS -X POST "$API/api/v1/gates/$GATE/commands" \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG" \
  -H 'Content-Type: application/json' \
  -d '{"action":"CLOSE","expires_in":30}' >/dev/null
sleep 6

echo "==> Stack verification passed"
