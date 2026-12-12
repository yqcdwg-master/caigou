from fastapi import APIRouter

from caigou.api.health import router as health_router
from caigou.api.me import router as me_router


api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(me_router)

