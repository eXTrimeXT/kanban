from . import AppError
class NotFoundError(AppError): 
    status_code = 404
    code = "NotFoundError"