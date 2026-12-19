from fastapi import APIRouter

from app.api.v1.endpoints.engineering_agent import router as agent_router
from app.api.v1.endpoints.experiments import router as experiments_router
from app.api.v1.endpoints.health import router as health_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(experiments_router)
api_router.include_router(agent_router)
