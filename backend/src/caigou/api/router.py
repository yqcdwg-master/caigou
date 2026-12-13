from fastapi import APIRouter

from caigou.api.attachments import router as attachments_router
from caigou.api.audit_events import router as audit_events_router
from caigou.api.base_data import router as base_data_router
from caigou.api.fx_rates import router as fx_rates_router
from caigou.api.health import router as health_router
from caigou.api.iam_users import router as iam_users_router
from caigou.api.me import router as me_router
from caigou.api.suppliers import router as suppliers_router


api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(attachments_router)
api_router.include_router(audit_events_router)
api_router.include_router(me_router)
api_router.include_router(iam_users_router)
api_router.include_router(suppliers_router)
api_router.include_router(base_data_router)
api_router.include_router(fx_rates_router)
