"""Nodecast Streamable HTTP tools for OAuth-authorized Library members."""
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.routes.capture import save_capture
from app.services.database import get_capture_ref
from app.services.memory_retrieval import query_memory
from app.services.raw_storage import load_raw_capture
from app.services import mcp_oauth as oauth

router = APIRouter(include_in_schema=False)
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
NO_CACHE = {"Cache-Control": "no-store"}


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=8)


class SaveArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=12000)
    source_url: HttpUrl | None = None
    capture_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{12,64}$")


class NoteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capture_id: str = Field(pattern=r"^[A-Za-z0-9_-]{12,64}$")


async def authorized_grant(request: Request) -> dict:
    issuer = oauth.issuer()
    if not issuer:
        raise HTTPException(404, "MCP OAuth is disabled", headers=NO_CACHE)
    origin = request.headers.get("origin")
    if origin is not None and origin != issuer:
        raise HTTPException(403, "Origin rejected", headers=NO_CACHE)
    scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and re.fullmatch(r"[A-Za-z0-9_-]{43}", supplied):
        grant = await run_in_threadpool(oauth.get_grant, supplied, issuer + "/mcp")
        if grant:
            return grant
    raise HTTPException(401, "Authorize this MCP client in Nodecast", headers={
        **NO_CACHE,
        "WWW-Authenticate": f'Bearer resource_metadata="{issuer}/.well-known/oauth-protected-resource/mcp"',
    })


def rpc(request_id, *, result=None, error=None, status=200):
    response = {"jsonrpc": "2.0", "id": request_id}
    if error is not None:
        code, message = error
        response["error"] = {"code": code, "message": message}
    else:
        response["result"] = result
    return JSONResponse(response, status_code=status, headers=NO_CACHE)


def tool_result(data, *, is_error=False):
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}], "isError": is_error}


def search_memory(user_id: str, args: SearchArgs) -> dict:
    packet = query_memory(user_id, args.query, limit=args.limit, synthesize=False)
    for source in packet["sources"]:
        source_id = source.get("source_id")
        capture = get_capture_ref(user_id, source_id) if source_id else None
        source["saved_by"] = capture["saved_by"] if capture else "unknown"
        source["save_channel"] = capture["save_channel"] if capture else "unknown"
    return {key: packet[key] for key in ("items", "evidence", "sources")}


def save_note(user_id: str, args: SaveArgs) -> dict:
    if args.source_url and (args.source_url.username or args.source_url.password):
        raise ValueError("Source URL must not contain credentials")
    body = {
        "capture_type": "snippet",
        "source": {"title": args.title, "url": str(args.source_url) if args.source_url else ""},
        "anchor": {"selected_text": args.text},
    }
    if args.capture_id:
        body["capture_id"] = args.capture_id
    saved = save_capture(body, user_id, saved_by="ai", save_channel="mcp")
    return {"id": saved.id, "saved_by": "ai", "save_channel": "mcp", "message": saved.message}


def get_note(user_id: str, args: NoteArgs) -> dict:
    capture = get_capture_ref(user_id, args.capture_id)
    if not capture or capture["saved_by"] != "ai":
        raise HTTPException(404, "AI note not found")
    package = load_raw_capture(user_id, args.capture_id)
    if not package or not package.anchor:
        raise HTTPException(404, "AI note not found")
    return {
        "id": args.capture_id,
        "title": package.source.title,
        "text": package.anchor.selected_text,
        "source_url": package.source.url,
        "saved_by": capture["saved_by"],
        "save_channel": capture["save_channel"],
    }


TOOLS = {
    "search_memory": (SearchArgs, search_memory, "Find evidence and sources in the Nodecast library.", True),
    "save_note": (SaveArgs, save_note, "Save an AI-selected note to the Nodecast library.", False),
    "get_note": (NoteArgs, get_note, "Read an AI note by capture ID, including before indexing.", True),
}


@router.get("/mcp")
def mcp_stream(_grant: dict = Depends(authorized_grant)):
    return Response(status_code=405, headers={**NO_CACHE, "Allow": "POST"})


@router.post("/mcp")
async def mcp(request: Request, grant: dict = Depends(authorized_grant)):
    version = request.headers.get("mcp-protocol-version")
    if version is not None and version not in VERSIONS:
        return rpc(None, error=(-32600, "Unsupported MCP protocol version"), status=400)
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return rpc(None, error=(-32600, "Content-Type must be application/json"), status=415)
    body = await request.body()
    if len(body) > 65536:
        return rpc(None, error=(-32600, "MCP request exceeds 64 KiB"), status=413)
    try:
        message = json.loads(body)
    except (ValueError, RecursionError):
        return rpc(None, error=(-32700, "Invalid JSON"), status=400)
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return rpc(None, error=(-32600, "Invalid JSON-RPC message"), status=400)
    method = message.get("method")
    if not isinstance(method, str):
        return rpc(None, error=(-32600, "Invalid JSON-RPC method"), status=400)
    if "id" not in message:
        return Response(status_code=202, headers=NO_CACHE)
    request_id = message["id"]
    if type(request_id) not in (str, int):
        return rpc(None, error=(-32600, "Invalid JSON-RPC request ID"), status=400)
    params = message.get("params", {})
    if not isinstance(params, dict):
        return rpc(request_id, error=(-32602, "Invalid parameters"))
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            return rpc(request_id, error=(-32602, "protocolVersion is required"))
        return rpc(request_id, result={
            "protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
            "serverInfo": {"name": "nodecast", "version": "0.1.0"},
            "capabilities": {"tools": {}},
        })
    if method == "ping":
        return rpc(request_id, result={})
    if method == "tools/list":
        return rpc(request_id, result={"tools": [
            {"name": name, "description": description, "inputSchema": schema.model_json_schema(),
             "securitySchemes": [{"type": "oauth2", "scopes": ["nodecast:read" if read_only else "nodecast:write"]}],
             "annotations": {"readOnlyHint": read_only, "destructiveHint": False, "openWorldHint": False}}
            for name, (schema, _, description, read_only) in TOOLS.items()
        ]})
    if method != "tools/call":
        return rpc(request_id, error=(-32601, "Method not found"))
    name = params.get("name")
    if not isinstance(name, str) or name not in TOOLS:
        return rpc(request_id, error=(-32602, "Unknown tool"))
    schema, handler, _, read_only = TOOLS[name]
    required_scope = "nodecast:read" if read_only else "nodecast:write"
    if required_scope not in grant["scope"].split():
        issuer = oauth.issuer()
        scopes = " ".join(sorted(set(grant["scope"].split()) | {required_scope}))
        raise HTTPException(403, "Insufficient Nodecast scope", headers={
            **NO_CACHE,
            "WWW-Authenticate": (f'Bearer error="insufficient_scope", scope="{scopes}", '
                                 f'resource_metadata="{issuer}/.well-known/oauth-protected-resource/mcp"'),
        })
    try:
        args = schema.model_validate(params.get("arguments", {}))
        result = await run_in_threadpool(handler, grant["user_id"], args)
    except (ValidationError, ValueError):
        return rpc(request_id, result=tool_result({"error": "Invalid tool arguments"}, is_error=True))
    except HTTPException as exc:
        error = "AI note not found" if name == "get_note" else "Capture could not be saved"
        return rpc(request_id, result=tool_result({"error": error, "status": exc.status_code}, is_error=True))
    return rpc(request_id, result=tool_result(result))
