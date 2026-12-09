from contextlib import asynccontextmanager
import os
from pathlib import Path
import uuid
from fastapi import FastAPI, Depends
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore
from src.nexacx.config import settings
from src.nexacx.db.session import get_db, engine, AsyncSessionLocal 
from src.nexacx.db.models.base import Base
from src.nexacx.db.models import User , Role 
from src.nexacx.db.models.audit import AuditEvent
from src.nexacx.security.jwt import verify_token
from src.nexacx.workflows.checkpointer import create_postgres_checkpointer
from src.nexacx.workflows.refund_workflow_node import build_refund_workflow_node
from src.nexacx.workflows.builder import build_nexacx_graph
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.api.v1.router import api_router
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver



async def seed_initial_roles():
    default_roles = ["Manager" , "Agent"]
    async with AsyncSessionLocal() as session:
        async with session.begin():
            for role_name in default_roles:
                result = await session.execute(select(Role).where(Role.name == role_name))
                existing_role = result.scalars().first()
                if not existing_role:
                    new_role = Role(
                        name = role_name , 
                        description = f"\\default {role_name} Role"
                    )
                    session.add(new_role)
                    print(f"seeded role: {role_name}")
            await session.commit()

def _to_psycopg_uri(uri: str) -> str:
    # Convert SQLAlchemy async URI if needed
    if uri.startswith("postgresql+asyncpg://"):
        return "postgresql://" + uri.removeprefix("postgresql+asyncpg://")
    return uri

CHECKPOINT_DB_URI = _to_psycopg_uri(os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:password@localhost:5432/nexacx_checkpoint"))

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup Actions ---
    print("Initializing database connections and agent resources...")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        table_names = list(Base.metadata.tables.keys())
        print(f"Successfully created/verified tables: {table_names}")

    await seed_initial_roles()

    qdrant_store = QdrantKnowledgeStore(
        url=os.getenv("QDRANT_URL", "http://localhost:6333"),
        collection_name=os.getenv("QDRANT_COLLECTION", "nexacx_knowledge_base"),
        dense_dim=1024,
    )
    await qdrant_store.ensure_collection()
    app.state.qdrant_store = qdrant_store

    async with create_postgres_checkpointer(CHECKPOINT_DB_URI) as checkpointer:
        app.state.checkpointer = checkpointer
        app.state.nexacx_graph = build_nexacx_graph(
            db=None,
            qdrant_store=qdrant_store,
            checkpointer=checkpointer,
        )
        yield

    await engine.dispose()

    
    # --- Shutdown Actions ---
    print("Cleaning up resources...")
    await engine.dispose()  


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    # openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.middleware("http")
async def audit_mutations(request, call_next):
    response = await call_next(request)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith(settings.API_V1_STR):
        authorization = request.headers.get("authorization", "")
        if authorization.lower().startswith("bearer "):
            try:
                claims = verify_token(authorization[7:].strip(), "access")
                tenant_id, actor_id = uuid.UUID(claims["tenant_id"]), uuid.UUID(claims["sub"])
                async with AsyncSessionLocal() as session:
                    session.add(AuditEvent(
                        tenant_id=tenant_id, actor_id=actor_id,
                        action=f"http.{request.method.lower()}",
                        resource_type=request.url.path.removeprefix(settings.API_V1_STR).strip("/") or "api",
                        outcome="success" if response.status_code < 400 else "failure",
                        details={"status_code": response.status_code},
                        ip_address=request.client.host if request.client else None,
                    ))
                    await session.commit()
            except Exception:
                # Audit persistence must not alter the result of the protected request.
                pass
    return response

@app.get("/admin/audit", include_in_schema=False)
async def audit_console():
    return await frontend()

@app.get("/", include_in_schema=False)
async def frontend():
    index_file = Path(__file__).parent / "static" / "app" / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return HTMLResponse(
        "<main style='font:16px system-ui;max-width:640px;margin:12vh auto;padding:24px;color:#203229'>"
        "<h1>NexaCX web app</h1><p>The React production build has not been generated yet.</p>"
        "<p>In <code>frontend</code>, run <code>npm install</code> and <code>npm run build</code>, "
        "or run <code>npm run dev</code> and open <a href='http://localhost:5173'>localhost:5173</a>.</p></main>",
        status_code=503,
    )

# Configure CORS Middleware (adjust origins for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health Check"])
async def database_health_check(db: AsyncSession = Depends(get_db)):

    try:
        # Execute a simple query to check database connectivity
        result = await db.execute(text("SELECT 1"))
        if result.scalar() == 1:
            return {"status": "healthy"}
        else:
            return {"status": "unhealthy", "details": "Unexpected response from database."}
    except Exception as e:
        return {"status": "unhealthy", "details": str(e)}


@app.get("/{frontend_path:path}", include_in_schema=False)
async def frontend_routes(frontend_path: str):
    # Serve Vite assets directly and send client-side routes to the React entry point.
    asset_root = (Path(__file__).parent / "static" / "app").resolve()
    requested = (asset_root / frontend_path).resolve()
    try:
        requested.relative_to(asset_root)
    except ValueError:
        requested = asset_root / "index.html"
    if requested.is_file():
        return FileResponse(requested)
    if (asset_root / "index.html").is_file():
        return FileResponse(asset_root / "index.html")
    return await frontend()
