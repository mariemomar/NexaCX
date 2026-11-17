import asyncio
import uuid
from sqlalchemy.future import select
from src.nexacx.db.session import AsyncSessionLocal
from src.nexacx.db.models.tenant import Tenant

async def backfill_widget_keys():
    async with AsyncSessionLocal() as session:
        # Find all tenants where widget_key is missing or null
        result = await session.execute(
            select(Tenant).where(Tenant.widget_key.is_(None))
        )
        tenants = result.scalars().all()
        
        if not tenants:
            print("No tenants found requiring a widget_key backfill.")
            return

        print(f"Found {len(tenants)} tenants without a widget_key. Generating keys...")

        for tenant in tenants:
            tenant.widget_key = f"wk_{uuid.uuid4().hex}"
            print(f"Assigned widget_key to tenant: {tenant.name} ({tenant.id})")

        await session.commit()
        print("Successfully backfilled all tenant widget keys!")

if __name__ == "__main__":
    asyncio.run(backfill_widget_keys())