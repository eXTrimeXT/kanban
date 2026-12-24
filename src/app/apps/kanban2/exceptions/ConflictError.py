from . import AppError
class ConflictError(AppError): 
    status_code = 409
    code = "ConflictError"