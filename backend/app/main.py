from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import admin, auth, dashboards, datasets, forecasting, health, quality, queries, workspaces
from app.core.config import get_settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    prefix = settings.API_V1_PREFIX
    application.include_router(health.router, prefix=prefix)
    application.include_router(auth.router, prefix=prefix)
    application.include_router(admin.router, prefix=prefix)
    application.include_router(workspaces.router, prefix=prefix)
    application.include_router(datasets.router, prefix=prefix)
    application.include_router(quality.router, prefix=prefix)
    application.include_router(queries.router, prefix=prefix)
    application.include_router(dashboards.router, prefix=prefix)
    application.include_router(forecasting.router, prefix=prefix)
    return application


app = create_app()
