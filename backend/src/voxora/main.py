"""FastAPI application factory."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import calls, health, recordings, spike, sse
from .observability.logger import setup_logging
from .observability.otel import setup_otel
from .observability.sentry import setup_sentry
from .persistence.session import engine
from .webhooks import runtime, vobiz


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    setup_logging()
    setup_sentry()
    setup_otel(app=app, engine=engine)
    yield
    await engine.dispose()


app = FastAPI(
    title="Voxora API",
    description="Outbound Voice AI SaaS Platform for India",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://app.voxora.in"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health.router)
app.include_router(calls.router)
app.include_router(sse.router)
app.include_router(recordings.router)
app.include_router(spike.router)
app.include_router(vobiz.router)
app.include_router(runtime.router)
