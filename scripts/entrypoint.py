"""Production container entrypoint: wait for DB, run migrations, seed, and launch Uvicorn."""

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import create_db_engine
from app.models.course import Course, DurationUnit

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | educore.entrypoint | %(message)s",
)
logger = logging.getLogger("educore.entrypoint")


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 2.0) -> None:
    """Wait until the configured database accepts connections."""
    settings = get_settings()
    engine = create_db_engine(settings.DATABASE_URL, echo=False)
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Database connection established on attempt %d.", attempt)
            engine.dispose()
            return
        except Exception as exc:
            logger.warning(
                "Database not ready (attempt %d/%d): %s",
                attempt,
                max_attempts,
                exc,
            )
            time.sleep(delay_seconds)
    engine.dispose()
    raise RuntimeError("Database did not become ready within timeout.")


def run_migrations() -> None:
    """Apply Alembic migrations to head."""
    logger.info("Running Alembic migrations (alembic upgrade head)...")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)


def seed_sample_courses_if_enabled() -> None:
    """Optionally seed initial courses when SEED_SAMPLE_COURSES=true and catalog is empty."""
    if os.getenv("SEED_SAMPLE_COURSES", "false").lower() != "true":
        return

    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        if db.query(Course).count() > 0:
            return
        sample_courses = [
            Course(
                course_name="Backend Engineering with Python & FastAPI",
                course_code="CS-BE-101",
                course_duration=6,
                duration_unit=DurationUnit.MONTHS,
                description="Production REST APIs, SQLAlchemy ORM, MySQL, JWT auth, and testing.",
            ),
            Course(
                course_name="Relational Database Architecture",
                course_code="DB-SQL-201",
                course_duration=12,
                duration_unit=DurationUnit.WEEKS,
                description="Normalization, indexing, query optimization, and ACID transactions.",
            ),
            Course(
                course_name="Cloud Native Microservices",
                course_code="CLD-MS-301",
                course_duration=4,
                duration_unit=DurationUnit.MONTHS,
                description="Containerized services, observability, and distributed systems.",
            ),
        ]
        db.add_all(sample_courses)
        db.commit()
        logger.info("Seeded %d sample courses.", len(sample_courses))
    except Exception:
        db.rollback()
        logger.exception("Failed to seed sample courses.")
    finally:
        db.close()


def main() -> int:
    """Wait for database, run migrations, seed optional demo courses, and start Uvicorn."""
    os.chdir(Path(__file__).resolve().parent.parent)
    wait_for_database()
    run_migrations()
    seed_sample_courses_if_enabled()

    host = os.getenv("HOST", "0.0.0.0")
    port = os.getenv("PORT", "8000")
    workers = os.getenv("UVICORN_WORKERS", "1")
    logger.info("Starting Uvicorn server on %s:%s (workers=%s)...", host, port, workers)
    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            host,
            "--port",
            port,
            "--workers",
            workers,
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
