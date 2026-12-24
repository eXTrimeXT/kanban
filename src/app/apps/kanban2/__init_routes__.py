from fastapi import FastAPI, APIRouter

from .middleware.auth_middleware import AuthMiddleware


from .modules.task.__init_routes__ import register_task_routes

from .modules.project.__init_routes__ import register_project_routes

from .modules.user.__init_routes__ import register_user_profile_routes

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .exceptions import AppError 

def register_kanban_routes(app: FastAPI) -> None:
    register_task_routes(app)
    register_project_routes(app)
    register_user_profile_routes(app)
    

kanban_app = FastAPI(title="Kanban app")


excluded_paths = [
    "/docs",
    "/openapi.json", 
    "/redoc",
    "/auth/login",      # Эндпоинт логина
    "/auth/refresh",    # Эндпоинт обновления токена
    "/health",                 # Health check (если есть)
]
kanban_app.add_middleware(AuthMiddleware, excluded_paths=excluded_paths,prefix = '/kanban')

@kanban_app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    # exc — это ваш кастомный объект, у него есть status_code и message
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message}
    )

register_kanban_routes(kanban_app)