import asyncio
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "src.nexacx.db"

from sqlalchemy import select

from .session import AsyncSessionLocal
from .models import Role, Tenant, User


async def seed_database():
    print("🌱 Starting database seeding...")
    
    async with AsyncSessionLocal() as session:
        async with session.begin():
            # 1. Create a Test Tenant
            tenant = Tenant(name="Acme Crporation", status="active")
            session.add(tenant)
            await session.flush()
            print(f"Created Tenant: {tenant.name} (ID: {tenant.id})")

            user = User(
                email="admin@acme.co",
                hashed_password="$4m$6t$fakehashedpasswordstrigforsecuretesting",
                tenant_id=tenant.id
            )
            session.add(user)
            print(f"Created User: {user.email} linked to tenant {tenant.name}")

            role = Role(
                name="Admi",
                description="Administrator role with full access",
                users=[user],
            )
            session.add(role)
            print(f"Created Role: {role.name}, linked to user {user.email}")
            roles = await session.scalars(select(Role))
            print(f"Current Roles in DB: {roles.all()}")

    print("✨ Database seeded and relationships tested successfully!")

if __name__ == "__main__":
    asyncio.run(seed_database())