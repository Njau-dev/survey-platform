from fastapi import APIRouter

from app.api.v1 import health
from app.api.v1.admin import router as admin_router
from app.api.v1.public import router as public_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(admin_router)
api_router.include_router(public_router)

# Remaining admin routers are included as their endpoints are implemented.
