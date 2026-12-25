from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.services.tools.base import IntegrationNotSetUp
from app.core.logging import setup_logging
from app.core.rate_limit import init_rate_limiting, close_rate_limiting
from app.api.router import api_router

# Initialize logging
setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_rate_limiting()
    yield
    # Shutdown
    await close_rate_limiting()

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    description="Backend API for Echo AI Personal Operating System",
    lifespan=lifespan
)

# Set up CORS middleware
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

@app.exception_handler(IntegrationNotSetUp)
async def integration_not_set_up(request: Request, error: IntegrationNotSetUp):
    return JSONResponse(status_code=503, content={"detail": str(error)})

app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/")
async def root():
    return {"message": "Welcome to Echo AI"}
