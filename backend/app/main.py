"""Main FastAPI application entry point for EvidenceQA."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import init_db
from .routers import (
    analytics,
    auth,
    documents,
    evaluation,
    qa,
    retrieval,
    settings as settings_router,
    verification,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="EvidenceQA API",
        description=(
            "Retrieval-Augmented Extractive Question Answering with "
            "Evidence-Based Hallucination Detection."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": f"Internal server error: {str(exc)}" if cfg.debug else "Internal server error."},
        )

    @app.get("/api/health", tags=["System"])
    def api_health():
        from .services.retrieval import SKLEARN_AVAILABLE

        return {
            "status": "ok",
            "app": cfg.app_name,
            "version": "1.0.0",
            "local_ai_dependencies": False,
            "supported_formats": ["pdf", "docx", "txt", "text"],
            "max_upload_size_mb": cfg.max_upload_size_mb,
            "retrieval_algorithms": ["tfidf", "bm25"],
            "tfidf_backend": "sklearn" if SKLEARN_AVAILABLE else "pure_python",
        }

    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(retrieval.router)
    app.include_router(qa.router)
    app.include_router(verification.router)
    app.include_router(evaluation.router)
    app.include_router(analytics.router)
    app.include_router(settings_router.router)

    return app


app = create_app()
