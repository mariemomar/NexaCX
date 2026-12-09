import asyncio
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "src.nexacx.db"

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .session import AsyncSessionLocal
from .models import Role, Tenant, User , Permission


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

async def seed_permissions_and_roles():
    # Define core system permissions
    permissions_data = [
        {"name": "team:invite", "description": "Can invite new members to the workspace"},
        {"name": "team:remove", "description": "Can remove members from the workspace"},
        {"name":"customers:read" , "description" : "Can view customer profiles"},
        {"name":"customers:write" , "description": "Can create or update customer profiles"},
        {"name":"orders:read" , "description": "Can view order details"},
        {"name":"orders:write" , "description": "Can create or update order"},
        {"name":"billing:write" , "description": "Can create a billing"},
        {"name":"billing:read" , "description": "Can view billing details"},
        {"name":"knowledge:read" , "description": "Can view documents details"},
        {"name":"knowledge:write" , "description": "Can upload or update documents"},
        {"name":"audit:read" , "description": "Can view the workspace audit trail"},

        ]

    # Insert permissions if they don't exist
    async with AsyncSessionLocal() as session:
        async with session.begin():
            permission_objects = {}
            for perm_data in permissions_data:
                result = await session.execute(
                    select(Permission).where(Permission.name == perm_data["name"])
                )
                permission = result.scalars().first()
                
                if not permission:
                    permission = Permission(
                        name=perm_data["name"],
                        description=perm_data["description"]
                    )
                    session.add(permission)
                    await session.flush()  # Flush to assign IDs
                
                permission_objects[perm_data["name"]] = permission

            # 2. Ensure Roles Exist (Manager, Agent)
            roles_config = {
                "Manager": ["team:invite", "team:remove" , "customers:read" , "customers:write" , "orders:read" , "orders:write" , "billing:read","billing:write", "knowledge:write" , "knowledge:read", "audit:read"],
                "Agent": ["customers:read" , "customers:write" , "orders:read" , "orders:write" ,"billing:read","billing:write" , "knowledge:read"]
            }

            for role_name, allowed_perms in roles_config.items():
                result = await session.execute(
                    select(Role).options(selectinload(Role.permissions)).where(Role.name == role_name)
                )
                role = result.scalars().first()

                if not role:
                    role = Role(name=role_name, description=f"Default {role_name} role")
                    session.add(role)
                    await session.flush()

                # 3. Assign Permissions to the Role
                role.permissions = [
                    permission_objects[p_name] for p_name in allowed_perms 
                    if p_name in permission_objects
                ]

            await session.commit()
            print("Permissions and roles seeded successfully!")



if __name__ == "__main__":
    asyncio.run(seed_permissions_and_roles())
