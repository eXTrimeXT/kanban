from fastapi import FastAPI, APIRouter

from .task_boards.routes.task_boards import router as task_boards_router
from .task_boards.routes.task_board_user import router as task_board_user_router
from .task_column.routes.task_columns import router as task_column_router
from .tasks.routes.tasks import router as task_router
from .tasks.routes.task_user import router as task_user_router



def register_task_routes(app: FastAPI) -> None:
    """"""
    # app.include_router(task_boards_router, prefix="/task_boards", tags=["task_boards"])
    # app.include_router(task_board_user_router, prefix="/task_board_user", tags=["task_board_user"])
    app.include_router(task_column_router, prefix="/project", tags=["task_columns"])
    app.include_router(task_router, prefix="/task", tags=["task"])
    app.include_router(task_user_router, prefix="/task/assignments", tags=["task_user"])
