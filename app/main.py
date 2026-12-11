"""FastAPI application entry point for EduCore."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, Dict

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exception_handlers import register_exception_handlers
from app.core.security import hash_password
from app.db.session import SessionLocal, get_db
from app.models.user import User, UserRole

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("educore")
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def seed_default_admin_if_enabled() -> None:
    """Optionally seed an initial admin account when SEED_DEFAULT_ADMIN=true."""
    settings = get_settings()
    if not settings.SEED_DEFAULT_ADMIN:
        return

    db = SessionLocal()
    try:
        existing_admin = (
            db.query(User)
            .filter(User.username == settings.DEFAULT_ADMIN_USERNAME.lower())
            .first()
        )
        if existing_admin is None:
            admin_user = User(
                username=settings.DEFAULT_ADMIN_USERNAME.lower(),
                email=settings.DEFAULT_ADMIN_EMAIL.lower(),
                password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                role=UserRole.ADMIN,
                student_id=None,
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            logger.info("Seeded default admin account '%s'.", admin_user.username)
    except Exception:
        db.rollback()
        logger.exception("Failed to seed default admin account.")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    """Application startup and shutdown lifecycle hook."""
    seed_default_admin_if_enabled()
    yield


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Production-grade REST API for Student and Course Management featuring "
            "MySQL relational integrity, SQLAlchemy ORM transactions, Alembic migrations, "
            "bcrypt password hashing, and JWT role-based access control."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    if settings.cors_origins_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @application.get(
        "/health",
        tags=["System"],
        status_code=status.HTTP_200_OK,
        summary="Service and database health check",
    )
    def health_check(db: Session = Depends(get_db)) -> Dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "service": "educore", "database": "connected"}

    if FRONTEND_DIR.is_dir():
        application.mount(
            "/static",
            StaticFiles(directory=str(FRONTEND_DIR)),
            name="frontend-static",
        )

        @application.get(
            "/",
            include_in_schema=False,
            status_code=status.HTTP_200_OK,
        )
        def serve_frontend() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "index.html")

    return application


app = create_application()
