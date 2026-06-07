import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.common.constants import CLI_APP_NAME, CLI_APP_VERSION

# Suppress overly verbose uvicorn logs if necessary, 
# though we mostly rely on our PipelineLogger for domain logic.
logging.basicConfig(level=logging.INFO)


def create_app() -> FastAPI:
    """Factory to create and configure the FastAPI application."""
    
    app = FastAPI(
        title=f"{CLI_APP_NAME} API",
        version=CLI_APP_VERSION,
        description="REST API for the Enterprise Data Engineering, Governance & Lineage Platform.",
    )

    # Configure CORS (allow all for local dev, restrict in production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(router)

    @app.get("/health")
    def health_check() -> dict[str, str]:
        """Simple health check endpoint."""
        return {"status": "healthy", "version": CLI_APP_VERSION}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    # Typically run via `uvicorn src.api.main:app --reload`
    uvicorn.run("src.api.main:app", host="0.0.0.0", port=8000, reload=True)
