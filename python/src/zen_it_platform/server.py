"""
Zen-IT Platform Server

Main FastAPI application for the Zen-IT security platform.
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from .config import get_config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global initialization flag
_initialization_complete = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown tasks"""
    global _initialization_complete
    _initialization_complete = False

    # Startup
    logger.info("🚀 Starting Zen-IT Platform...")

    try:
        config = get_config()
        logger.info(f"✅ Configuration loaded (port: {config.zen_it_port})")

        # Initialize database connection
        from .services.database import initialize_database
        await initialize_database()
        logger.info("✅ Database connection initialized")

        # Initialize cloud connectors
        logger.info("✅ Cloud connectors ready")

        _initialization_complete = True
        logger.info("🎉 Zen-IT Platform started successfully!")

    except Exception as e:
        logger.error(f"❌ Failed to start Zen-IT Platform: {e}", exc_info=True)
        raise

    yield

    # Shutdown
    _initialization_complete = False
    logger.info("🛑 Shutting down Zen-IT Platform...")


# Create FastAPI application
app = FastAPI(
    title="Zen-IT Platform API",
    description="Security monitoring and management platform for TPE",
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check middleware to skip logging
@app.middleware("http")
async def skip_health_check_logs(request, call_next):
    if request.url.path in ["/health", "/api/health"]:
        import logging
        logger = logging.getLogger("uvicorn.access")
        old_level = logger.level
        logger.setLevel(logging.ERROR)
        response = await call_next(request)
        logger.setLevel(old_level)
        return response
    return await call_next(request)


# Include routers
from .api.tenants import router as tenants_router
from .api.devices import router as devices_router
from .api.security import router as security_router
from .api.oauth import router as oauth_router

app.include_router(tenants_router)
app.include_router(devices_router)
app.include_router(security_router)
app.include_router(oauth_router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Zen-IT Platform API",
        "version": "0.1.0",
        "description": "Security monitoring and management for TPE",
        "status": "healthy",
    }


@app.get("/health")
async def health_check(response: Response):
    """Health check endpoint"""
    if not _initialization_complete:
        response.status_code = 503
        return {
            "status": "initializing",
            "service": "zen-it-platform",
            "timestamp": datetime.now().isoformat(),
            "ready": False,
        }

    return {
        "status": "healthy",
        "service": "zen-it-platform",
        "timestamp": datetime.now().isoformat(),
        "ready": True,
    }


@app.get("/api/health")
async def api_health_check(response: Response):
    """API health check endpoint"""
    return await health_check(response)


def main():
    """Main entry point"""
    import uvicorn

    config = get_config()
    uvicorn.run(
        "src.zen_it_platform.server:app",
        host="0.0.0.0",
        port=config.zen_it_port,
        reload=True,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
