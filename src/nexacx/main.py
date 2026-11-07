from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from src.nexacx.config import settings
from src.nexacx.db.session import get_db, engine , Base
from src.nexacx.db.models import User  
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup Actions ---
    print("Initializing database connections and agent resources...")
    async with engine.begin() as conn:
        pass

    
    yield
    # --- Shutdown Actions ---
    print("Cleaning up resources...")
    await engine.dispose()  


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    # openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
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