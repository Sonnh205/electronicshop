class AppException(Exception):
    code = 400

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class NotFound(AppException):
    code = 404


class PermissionDenied(AppException):
    code = 403


class ValidationError(AppException):
    code = 422