"""Bound request-body bytes for the document upload route."""

import json

_TOO_LARGE_BODY = b'{"detail":"Upload request body exceeds the configured limit."}'


class RequestBodySizeLimitMiddleware:
    def __init__(self, app, *, max_body_bytes: int, path_prefix: str | tuple[str, ...]):
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.path_prefixes = (path_prefix,) if isinstance(path_prefix, str) else tuple(path_prefix)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope.get('path', '').startswith(self.path_prefixes):
            await self.app(scope, receive, send)
            return

        content_length = next(
            (value for key, value in scope.get('headers', []) if key.lower() == b'content-length'),
            b'',
        )
        if content_length.isdigit() and int(content_length) > self.max_body_bytes:
            await self._send_too_large(send)
            return

        state = {'size': 0, 'too_large': False, 'response_started': False, 'body_sent': False}

        async def limited_receive():
            message = await receive()
            if message['type'] == 'http.request' and not state['too_large']:
                state['size'] += len(message.get('body', b''))
                if state['size'] > self.max_body_bytes:
                    state['too_large'] = True
                    return {'type': 'http.request', 'body': b'', 'more_body': False}
            return message

        async def limited_send(message):
            if not state['too_large']:
                await send(message)
                return
            if message['type'] == 'http.response.start':
                state['response_started'] = True
                await send(
                    {
                        **message,
                        'status': 413,
                        'headers': [
                            (b'content-type', b'application/json'),
                            (b'content-length', str(len(_TOO_LARGE_BODY)).encode()),
                        ],
                    }
                )
            elif message['type'] == 'http.response.body' and state['response_started'] and not state['body_sent']:
                state['body_sent'] = True
                await send(
                    {
                        'type': 'http.response.body',
                        'body': _TOO_LARGE_BODY,
                        'more_body': False,
                    }
                )

        await self.app(scope, limited_receive, limited_send)

    @staticmethod
    async def _send_too_large(send):
        body = json.dumps({'detail': 'Upload request body exceeds the configured limit.'}).encode()
        await send(
            {
                'type': 'http.response.start',
                'status': 413,
                'headers': [(b'content-type', b'application/json'), (b'content-length', str(len(body)).encode())],
            }
        )
        await send({'type': 'http.response.body', 'body': body, 'more_body': False})
