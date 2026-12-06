import os
import sys
from urllib.parse import parse_qs, urlencode

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app as fastapi_app  # noqa: E402


async def app(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        raw_qs = scope.get("query_string", b"").decode("latin-1")
        params = parse_qs(raw_qs, keep_blank_values=True)
        path = scope.get("path", "/")

        vexact = params.pop("__vexact", [None])[0]
        vpath = params.pop("__vpath", [None])[0]

        if path in ("/api/index", "/api/index.py", "/"):
            if vexact:
                scope = dict(scope)
                scope["path"] = vexact
                scope["raw_path"] = vexact.encode("utf-8")
            elif vpath is not None:
                restored = f"/api/{vpath.lstrip('/')}"
                scope = dict(scope)
                scope["path"] = restored
                scope["raw_path"] = restored.encode("utf-8")

        if vexact is not None or vpath is not None:
            if scope is scope:
                scope = dict(scope)
            cleaned_qs = urlencode([(k, val) for k, vals in params.items() for val in vals]).encode("latin-1")
            scope["query_string"] = cleaned_qs

    await fastapi_app(scope, receive, send)
