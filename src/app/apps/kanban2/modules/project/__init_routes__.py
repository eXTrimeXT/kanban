from fastapi import FastAPI, APIRouter

from .project.routes.ptest import router as t1

# from .project.routes._project import router as project_router

from .attachment.routes.project_attachments import router as project_attachments_router

def register_project_routes(app: FastAPI) -> None:
    # app.include_router(project_router, prefix="/project", tags=["Project routes"])
    # app.include_router(project_attachments_router, prefix="/project_attachments", tags=["Project Attachments routes"])
    app.include_router(t1, prefix="/project", tags=["project"])