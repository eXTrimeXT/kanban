from fastapi import FastAPI, APIRouter

from .user_profile.routes.UserProfile import router as UserProfile_router
# from .user_profile.routes.Users_test import router as UserProfile_router_test
from .user_auth.routes.user_auth import router as auth_router

def register_user_profile_routes(app: FastAPI) -> None:
    app.include_router(UserProfile_router, prefix="/user_profile", tags=["user_profile"])
    # app.include_router(UserProfile_router_test, prefix="/user_profile_test", tags=["user_profile_test"])
    app.include_router(auth_router, prefix="/auth", tags=["auth"])
