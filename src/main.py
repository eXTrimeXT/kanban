from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
import logging
from .config.settings import settings

from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .middleware.LoggingMiddleware import LoggingMiddleware, setup_logging




from src.app.apps.zup.zup_routes import register_zup_routers, zup_app

from src.app.apps.user_auth.user_auth_routes import register_auth, base_users_app

# from src.app.apps.kanban.init_routes import register_kanban_routes, kanban_app

# from src.app.apps.kanban2._files.routes._init_routes import register_kanban2_routes, kanban2_app

from .app.apps.kanban2.__init_routes__ import register_kanban_routes, kanban_app


import src.app._init_models



# Создание FastAPI приложения
app = FastAPI(
    title= f"ABOBA {settings.HOST}",
    description="Secure REST `API` for SAP HANA Database with CSRF protection",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)




# register_zup_routers(app)
app.mount("/zup", zup_app)

# register_kanban_routes(app)
app.mount("/kanban", kanban_app)

# app.mount("/kaban", kanban2_app)
# register_auth(app)
app.mount("/user",base_users_app)

app.add_middleware(LoggingMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В production укажите конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*", "X-CSRF-Token"],  
)