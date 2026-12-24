# src\app\zup\zup_routes.py
from fastapi import FastAPI, APIRouter
from .gps_auth.router import router as gps_auth_router

def register_auth(app: FastAPI) -> None:

    app.include_router(gps_auth_router, prefix="/gps_auth", tags=["gps_auth"])


base_users_app = FastAPI(title="Base users App")
register_auth(base_users_app)