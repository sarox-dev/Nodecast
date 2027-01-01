"""ChatGPT OAuth discovery and Nodecast Library consent endpoints."""
from html import escape
import os
import re
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from app.services.auth import get_user_from_cookie
from app.services.database import get_account_mode, get_user_by_id, list_web_session_accounts
from app.services import mcp_oauth as oauth


router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory="app/templates")
NO_CACHE = {"Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer"}
PKCE_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
PKCE_VERIFIER = re.compile(r"[A-Za-z0-9.~_-]{43,128}")
OPAQUE_SECRET = re.compile(r"[A-Za-z0-9_-]{43}")
AUTH_FIELDS = ("client_id", "redirect_uri", "response_type", "resource", "state",
               "code_challenge", "code_challenge_method", "scope")


def public_issuer():
    issuer = oauth.issuer()
    if not issuer:
        raise HTTPException(404, "MCP OAuth is disabled", headers=NO_CACHE)
    return issuer


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource():
    issuer = public_issuer()
    return {"resource": issuer + "/mcp", "authorization_servers": [issuer],
            "scopes_supported": sorted(oauth.SCOPES), "bearer_methods_supported": ["header"]}


@router.get("/.well-known/oauth-authorization-server")
def authorization_server():
    issuer = public_issuer()
    return {
        "issuer": issuer, "authorization_endpoint": issuer + "/mcp/oauth/authorize",
        "token_endpoint": issuer + "/mcp/oauth/token",
        "authorization_response_iss_parameter_supported": True,
        "client_id_metadata_document_supported": True,
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": sorted(oauth.SCOPES),
    }


def fields(data, keys):
    result = {}
    for key in keys:
        values = data.getlist(key)
        if len(values) > 1 or any(not isinstance(value, str) or len(value) > 2048 for value in values):
            raise HTTPException(400, "Invalid OAuth request", headers=NO_CACHE)
        result[key] = values[0] if values else ""
    return result


def authorization_params(data, issuer):
    params = fields(data, AUTH_FIELDS)
    client = oauth.clients().get(params["client_id"])
    if (not client or params["redirect_uri"] != client[1]
            or params["resource"] != issuer + "/mcp" or params["response_type"] != "code"
            or params["code_challenge_method"] != "S256" or not PKCE_CHALLENGE.fullmatch(params["code_challenge"])
            or not params["state"]):
        raise HTTPException(400, "Invalid MCP authorization request", headers=NO_CACHE)
    scopes = set(params["scope"].split()) if params["scope"] else oauth.SCOPES
    if not scopes <= oauth.SCOPES:
        raise HTTPException(400, "Unsupported Nodecast scope", headers=NO_CACHE)
    params["scope"] = " ".join(sorted(scopes))
    return params


async def eligible_accounts(request):
    principal = await get_user_from_cookie(request)
    if not principal:
        return []
    if principal.get("session_secret"):
        accounts = await run_in_threadpool(list_web_session_accounts, principal["session_secret"])
    else:
        account = await run_in_threadpool(get_user_by_id, principal["user_id"])
        accounts = [account] if account else []
    return [account for account in accounts if account["role"] == "member" and not account.get("disabled")]


def page(title, content):
    return HTMLResponse(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
        f'content="width=device-width, initial-scale=1"><title>{title}</title>'
        '<link rel="stylesheet" href="/static/css/base.css">'
        '<link rel="stylesheet" href="/static/css/theme-default.css">'
        '<link rel="stylesheet" href="/static/css/mcp-setup.css">'
        f'<main class="mcp-page"><section class="mcp-panel" aria-label="{title}">'
        f'<h1>{title}</h1>{content}</section></main></html>',
        headers={
            **NO_CACHE,
            # Keep Origin on same-origin form POSTs without leaking OAuth parameters cross-origin.
            "Referrer-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'",
        },
    )


@router.get("/mcp/oauth/authorize")
async def authorize(request: Request):
    issuer = public_issuer()
    params = authorization_params(request.query_params, issuer)
    accounts = await eligible_accounts(request)
    if not accounts:
        next_path = "/mcp/oauth/authorize?" + urlencode(params)
        href = escape("/login?" + urlencode({"mcp_return": next_path}), quote=True)
        return page("Connect to Nodecast",
                    f'<p>Sign in with the Library account you want to connect.</p><a href="{href}">Sign in</a>')
    client = escape(oauth.clients().get(params["client_id"], ("MCP client", ""))[0])
    options = "".join(
        f'<option value="{escape(account["id"], quote=True)}">{escape(account["username"])}</option>'
        for account in accounts
    )
    hidden = "".join(
        f'<input type="hidden" name="{key}" value="{escape(value, quote=True)}">'
        for key, value in params.items()
    )
    actions = "read and save notes in" if oauth.SCOPES <= set(params["scope"].split()) else (
        "save notes in" if "nodecast:write" in params["scope"].split() else "read from"
    )
    return page("Connect to Nodecast",
                f'<p>Allow {client} to {actions} the selected Library.</p>'
                '<form method="post" action="/mcp/oauth/authorize">'
                f'{hidden}<label>Library account <select name="user_id">{options}</select></label>'
                '<button name="decision" value="allow">Connect</button>'
                '<button name="decision" value="deny">Cancel</button></form>')


def require_same_origin(request, issuer):
    if request.headers.get("origin") != issuer:
        raise HTTPException(403, "Invalid consent origin", headers=NO_CACHE)


@router.post("/mcp/oauth/authorize")
async def consent(request: Request):
    issuer = public_issuer()
    require_same_origin(request, issuer)
    async with request.form() as form:
        params = authorization_params(form, issuer)
        decision = fields(form, ("decision", "user_id"))
    if decision["decision"] == "deny":
        response = {"error": "access_denied"}
    else:
        accounts = await eligible_accounts(request)
        if decision["decision"] != "allow" or decision["user_id"] not in {account["id"] for account in accounts}:
            raise HTTPException(403, "Select a signed-in Library account", headers=NO_CACHE)
        code = await run_in_threadpool(
            oauth.issue_code, user_id=decision["user_id"], client_id=params["client_id"],
            resource=params["resource"], redirect_uri=params["redirect_uri"],
            challenge=params["code_challenge"], scope=params["scope"],
        )
        response = {"code": code} if code else {"error": "access_denied"}
    response.update(state=params["state"], iss=issuer)
    return RedirectResponse(params["redirect_uri"] + "?" + urlencode(response), status_code=303, headers=NO_CACHE)


def token_error(error):
    return JSONResponse({"error": error}, status_code=400, headers=NO_CACHE)


@router.post("/mcp/oauth/token")
async def token(request: Request):
    issuer = public_issuer()
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
        return token_error("invalid_request")
    async with request.form() as form:
        data = fields(form, ("grant_type", "client_id", "resource", "code", "refresh_token",
                             "code_verifier", "redirect_uri", "scope"))
    client = oauth.clients().get(data["client_id"])
    if not client:
        return token_error("invalid_client")
    grant = data["grant_type"]
    resource = data["resource"] or (issuer + "/mcp" if grant == "refresh_token" else "")
    if resource != issuer + "/mcp":
        return token_error("invalid_target")
    if grant == "authorization_code":
        secret = data["code"]
        if (data["redirect_uri"] != client[1] or not PKCE_VERIFIER.fullmatch(data["code_verifier"])
                or data["scope"]):
            return token_error("invalid_grant")
    elif grant == "refresh_token":
        secret = data["refresh_token"]
    else:
        return token_error("unsupported_grant_type")
    if not OPAQUE_SECRET.fullmatch(secret):
        return token_error("invalid_grant")
    result = await run_in_threadpool(
        oauth.exchange, grant_type=grant, client_id=data["client_id"], resource=resource,
        secret=secret, verifier=data["code_verifier"], redirect_uri=data["redirect_uri"], scope=data["scope"],
    )
    return JSONResponse(result, headers=NO_CACHE) if result else token_error("invalid_grant")


@router.get("/mcp/setup")
async def setup(request: Request):
    principal = await get_user_from_cookie(request)
    if not principal:
        return RedirectResponse("/login?mcp_return=/mcp/setup", headers=NO_CACHE)
    account = await run_in_threadpool(get_user_by_id, principal["user_id"])
    if not account or account.get("disabled"):
        raise HTTPException(403, "Nodecast account is unavailable", headers=NO_CACHE)
    issuer = await run_in_threadpool(oauth.issuer)
    mode = await run_in_threadpool(get_account_mode)
    settings = await run_in_threadpool(oauth.client_settings)
    return templates.TemplateResponse(
        request, "mcp_setup.html",
        {"username": account["username"], "is_member": account["role"] == "member",
         "is_owner": account["role"] == "owner", "mode": mode, "clients": settings,
         "saved": request.query_params.get("saved") == "1", "claude_id": oauth.CLAUDE_CLIENT,
         "issuer": issuer, "port": os.getenv("APP_PORT", "5000")},
        headers={**NO_CACHE, "Content-Security-Policy": "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'",
                 "Referrer-Policy": "same-origin"},
    )


@router.post("/mcp/setup/clients")
async def save_clients(request: Request):
    principal = await get_user_from_cookie(request)
    account = await run_in_threadpool(get_user_by_id, principal["user_id"]) if principal else None
    if not account or account["role"] != "owner" or account.get("disabled") or not account["recovery_setup_complete"]:
        raise HTTPException(403, "Installation owner permission required", headers=NO_CACHE)
    if await run_in_threadpool(get_account_mode) == "solo":
        raise HTTPException(403, "Remote MCP is disabled for this installation", headers=NO_CACHE)
    origin = request.headers.get("origin")
    loopback = request.url.hostname in {"localhost", "127.0.0.1", "::1"}
    if not origin or (origin != oauth.issuer() and not (loopback and origin == str(request.base_url).rstrip("/"))):
        raise HTTPException(403, "Invalid settings origin", headers=NO_CACHE)
    async with request.form() as form:
        custom = fields(form, ("custom_id", "custom_redirect"))
        settings = {"chatgpt": form.get("chatgpt") == "on", "claude": form.get("claude") == "on",
                    **{key: value.strip() for key, value in custom.items()}}
    client_id, redirect = settings["custom_id"], settings["custom_redirect"]
    if client_id or redirect:
        try:
            target = urlsplit(redirect)
            valid_redirect = (target.scheme == "https" and target.hostname and not target.username
                              and not target.password and not target.fragment and not target.query
                              and not re.search(r"[\s\\]", redirect))
        except ValueError:
            valid_redirect = False
        if not client_id or re.search(r"\s", client_id) or client_id in {oauth.CHATGPT_CLIENT, oauth.CLAUDE_CLIENT} or not valid_redirect:
            raise HTTPException(422, "Enter a unique client ID and an exact HTTPS callback URL", headers=NO_CACHE)
    await run_in_threadpool(oauth.save_client_settings, settings)
    return RedirectResponse("/mcp/setup?saved=1", status_code=303, headers=NO_CACHE)


@router.get("/mcp/connections")
async def connections(request: Request):
    public_issuer()
    principal = await get_user_from_cookie(request)
    if not principal:
        return RedirectResponse("/login", headers=NO_CACHE)
    name = escape(principal["username"])
    return page("Nodecast MCP connections", f'<p>Signed in as {name}.</p>'
                '<form method="post" action="/mcp/connections/revoke">'
                '<button>Disconnect all MCP clients</button></form>')


@router.post("/mcp/connections/revoke")
async def revoke(request: Request):
    require_same_origin(request, public_issuer())
    principal = await get_user_from_cookie(request)
    if not principal:
        raise HTTPException(401, "Sign in to Nodecast", headers=NO_CACHE)
    await run_in_threadpool(oauth.revoke_connections, principal["user_id"])
    return page("MCP clients disconnected", '<p>Connections to this account have been revoked.</p>')
