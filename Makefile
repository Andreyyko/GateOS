.PHONY: up down infra logs test protocol-test passwords

up:
	docker compose up --build

down:
	docker compose down

infra:
	docker compose up -d postgres mosquitto

logs:
	docker compose logs -f --tail=100

passwords:
	python3 scripts/generate_mosquitto_passwords.py

protocol-test:
	python3 -m pytest packages/protocol/tests -q

test:
	python3 -m pytest packages/protocol/tests apps/api/tests apps/simulator/tests -q
