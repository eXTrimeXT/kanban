from . import AppError
class ValidationError(AppError): 
    status_code = 400
    code = "ValidationError"