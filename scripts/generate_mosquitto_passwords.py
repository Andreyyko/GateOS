#!/usr/bin/env python3
"""Generate Mosquitto 2.x $7$ PBKDF2-SHA512 password file for local development."""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
from pathlib import Path


def mosquitto_hash(password: str, rounds: int = 101) -> str:
    salt = os.urandom(12)
    dk = hashlib.pbkdf2_hmac("sha512", password.encode("utf-8"), salt, rounds, dklen=64)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(dk).decode("ascii")
    return f"$7${rounds}${salt_b64}${hash_b64}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("infra/mosquitto/config/passwords.txt"),
    )
    parser.add_argument("--backend-user", default="gateos_backend")
    parser.add_argument("--backend-password", default="mqtt_backend_password_change_me")
    parser.add_argument("--device-user", default="gateos_device")
    parser.add_argument("--device-password", default="mqtt_device_password_change_me")
    args = parser.parse_args()

    users = {
        args.backend_user: args.backend_password,
        args.device_user: args.device_password,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        "".join(f"{u}:{mosquitto_hash(p)}\n" for u, p in users.items()),
        encoding="utf-8",
    )
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
