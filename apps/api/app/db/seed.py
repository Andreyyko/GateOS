"""Seed development data.

Usage:
  python -m app.db.seed
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.device import Device
from app.models.enums import ConnectionStatus, DeviceType, GateState, UserRole
from app.models.gate import Gate, GateDevice
from app.models.organization import Organization, Site
from app.models.user import OrganizationMembership, User
from app.services.slugs import slugify

logger = logging.getLogger("gateos.seed")

DEMO_EMAIL = "owner@gateos.example"
DEMO_PASSWORD = "GateOS-Dev-Owner-1"


async def seed() -> None:
    SessionLocal = get_session_factory()
    async with SessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == DEMO_EMAIL))
        if existing.scalar_one_or_none() is not None:
            logger.info("Seed skipped — demo user already exists (%s)", DEMO_EMAIL)
            return

        user = User(
            email=DEMO_EMAIL,
            full_name="Demo Owner",
            hashed_password=hash_password(DEMO_PASSWORD),
            is_active=True,
        )
        db.add(user)
        await db.flush()

        org = Organization(
            name="GateOS Demo",
            slug=slugify("GateOS Demo"),
            description="Seeded development organization",
        )
        db.add(org)
        await db.flush()

        db.add(
            OrganizationMembership(
                organization_id=org.id,
                user_id=user.id,
                role=UserRole.OWNER,
            )
        )

        site = Site(
            organization_id=org.id,
            name="Main Entrance",
            address="1 Demo Way",
            timezone="UTC",
        )
        db.add(site)
        await db.flush()

        gate = Gate(
            site_id=site.id,
            name="Front Gate",
            description="Primary driveway gate",
            reported_state=GateState.UNKNOWN,
        )
        db.add(gate)
        await db.flush()

        device = Device(
            organization_id=org.id,
            external_id="sim-gate-001",
            name="Virtual Gate Controller 1",
            device_type=DeviceType.VIRTUAL,
            firmware_version="sim-0.1.0",
            hardware_model="GATEOS-VIRTUAL-S3",
            connection_status=ConnectionStatus.UNKNOWN,
            reported_state=GateState.UNKNOWN,
            capabilities=["OPEN", "CLOSE", "STOP", "TELEMETRY", "FAULT_INJECT"],
            metadata_json={"seeded": True},
        )
        db.add(device)
        await db.flush()

        db.add(
            GateDevice(
                gate_id=gate.id,
                device_id=device.id,
                is_primary=True,
                role_label="primary",
            )
        )
        await db.commit()
        logger.info(
            "Seeded demo owner=%s password=%s org=%s device=%s",
            DEMO_EMAIL,
            DEMO_PASSWORD,
            org.slug,
            device.external_id,
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(seed())


if __name__ == "__main__":
    main()
