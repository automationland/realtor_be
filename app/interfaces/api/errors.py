import logging

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger(__name__)

_CODES = {
    400: 'invalid_param',
    401: 'unauthorized',
    403: 'unauthorized',
    404: 'not_found',
    422: 'invalid_param',
    429: 'rate_limited',
}


def _body(code: str, message: str, field: str | None = None) -> dict:
    return {'error': {'code': code, 'message': message, 'field': field}}


def install(app: FastAPI, prefixes: tuple[str, ...]) -> None:
    def ours(request: Request) -> bool:
        return request.url.path.startswith(prefixes)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, e: HTTPException):
        if not ours(request):
            return await http_exception_handler(request, e)
        if isinstance(e.detail, dict):
            d = e.detail
            return JSONResponse(_body(d.get('code', 'internal'), d.get('message', ''), d.get('field')), e.status_code)
        return JSONResponse(_body(_CODES.get(e.status_code, 'internal'), str(e.detail)), e.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, e: RequestValidationError):
        if not ours(request):
            return await request_validation_exception_handler(request, e)
        err = e.errors()[0] if e.errors() else {}
        loc = [str(x) for x in err.get('loc', []) if x not in ('query', 'path', 'body')]
        return JSONResponse(_body('invalid_param', err.get('msg', 'invalid'), '.'.join(loc) or None), 422)
