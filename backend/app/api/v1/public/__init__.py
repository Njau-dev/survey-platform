from fastapi import APIRouter

from app.api.v1.public import surveys


router = APIRouter()
router.include_router(surveys.router)
