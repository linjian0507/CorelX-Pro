"""CorelX-Pro Group D: MCP Streamable HTTP server with Bearer Token auth and /health endpoint."""
import asyncio
from contextlib import asynccontextmanager
import hmac
import json
import os

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
import uvicorn

from .catalog import catalog
from .config import parser, worker


def _build_mcp_server(w):
    server = Server("CorelX-Pro")

    @server.list_tools()
    async def list_tools():
        return [
            types.Tool(
                name=t["name"],
                description=t["description"],
                inputSchema=t["inputSchema"],
                annotations=types.ToolAnnotations(readOnlyHint=t["read_only"], openWorldHint=False),
            )
            for t in catalog()
        ]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        result = await asyncio.to_thread(w.call, name, {} if arguments is None else arguments)
        content = []
        inline_b64 = None
        if result.get("ok") and isinstance(result.get("data"), dict) and "_inline_image_base64" in result["data"]:
            data = dict(result["data"])
            inline_b64 = data.pop("_inline_image_base64")
            mime = data.get("mime_type", "image/png")
            result = {**result, "data": data}
            content.append(types.ImageContent(type="image", data=inline_b64, mimeType=mime))
        content.append(types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False)))
        return types.CallToolResult(isError=not result["ok"], structuredContent=result, content=content)

    return server


def create_app(w, token):
    mcp_server = _build_mcp_server(w)
    manager = StreamableHTTPSessionManager(app=mcp_server, json_response=True, stateless=False)

    async def health(_request):
        return JSONResponse({"ok": True, "service": "CorelX-Pro", "tools": len(catalog())})

    @asynccontextmanager
    async def lifespan(_app):
        async with manager.run():
            try:
                yield
            finally:
                w.close(wait=True)

    inner = Starlette(
        routes=[
            Route("/health", health, methods=["GET"]),
            Mount("/mcp", app=manager.handle_request),
        ],
        lifespan=lifespan,
    )

    async def auth_middleware(scope, receive, send):
        if scope["type"] != "http":
            return await inner(scope, receive, send)
        path = scope.get("path", "")
        if path == "/health":
            return await inner(scope, receive, send)
        if token:
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"")
            expected = b"Bearer " + token.encode("utf-8")
            if not hmac.compare_digest(auth, expected):
                resp = JSONResponse({"ok": False, "error": {"code": "UNAUTHORIZED", "message": "Valid Bearer token required."}}, status_code=401)
                return await resp(scope, receive, send)
        # Avoid Starlette Mount 307 redirect when client calls /mcp without trailing slash.
        if path == "/mcp":
            scope = dict(scope)
            scope["path"] = "/mcp/"
        return await inner(scope, receive, send)

    return auth_middleware


def main():
    p = parser("CorelX-Pro MCP Streamable HTTP server")
    p.add_argument("--host", default="127.0.0.1", help="Bind address (default 127.0.0.1).")
    p.add_argument("--port", type=int, default=8780, help="Bind port (default 8780).")
    p.add_argument("--token", default="", help="Bearer token (defaults to CORELX_MCP_TOKEN env var).")
    args = p.parse_args()
    token = args.token or os.environ.get("CORELX_MCP_TOKEN", "")
    w = worker(args)
    app = create_app(w, token)
    uvicorn.run(app, host=args.host, port=args.port, access_log=False, server_header=False)


if __name__ == "__main__":
    main()
