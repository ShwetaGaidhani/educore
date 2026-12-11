"""API v1 router aggregating authentication, student, and course routes."""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, courses, students

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(students.router)
api_router.include_router(courses.router)
