"""Errors the frontend tells apart by a code (docs/iracing-api.md lists them)."""

from fastapi import HTTPException
from fastapi.responses import ORJSONResponse


class CodedError(HTTPException):
    """``detail`` stays a plain string, as in every other error; the code and its data go beside it."""

    def __init__(self, status_code: int, code: str, detail: str, **params):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code
        self.params = params


async def coded_error_response(_, error: CodedError) -> ORJSONResponse:
    return ORJSONResponse({"detail": error.detail, "code": error.code, "params": error.params}, status_code=error.status_code)
