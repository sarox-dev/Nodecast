"""Persistent OAuth grants bound to one Nodecast Library and MCP resource."""
from contextlib import closing, contextmanager
import base64
import hashlib
import json
import os
import secrets
import time
from urllib.parse import urlsplit

from app.services.database import get_users_db, has_library


CHATGPT_CLIENT = "https://chatgpt.com/oauth/client.json"
CHATGPT_REDIRECT = "https://chatgpt.com/connector_platform_oauth_redirect"
CLAUDE_CLIENT = "nodecast-claude"
CLAUDE_REDIRECT = "https://claude.ai/api/mcp/auth_callback"
SCOPES = frozenset({"nodecast:read", "nodecast:write"})
ACCESS_SECONDS = 3600
REFRESH_SECONDS = 30 * 24 * 3600


def client_settings(db=None):
    if db is None:
        with closing(get_users_db()) as connection:
            return client_settings(connection)
    stored = dict(db.execute("SELECT key,value FROM global_settings WHERE key IN ('mcp_clients','mcp_audience','account_mode')").fetchall())
    settings = json.loads(stored["mcp_clients"]) if "mcp_clients" in stored else {
        "chatgpt": True, "claude": False, "custom_id": "", "custom_redirect": "",
    }
    default_audience = "owner" if stored.get("account_mode") == "solo" else "everyone"
    settings["audience"] = stored.get("mcp_audience", default_audience)
    return settings


def can_connect(account, settings):
    return has_library(account) and (account["role"] == "owner" or settings["audience"] == "everyone")


def clients(settings=None):
    settings = client_settings() if settings is None else settings
    registered = {}
    if settings["chatgpt"]:
        registered[CHATGPT_CLIENT] = ("ChatGPT", CHATGPT_REDIRECT)
    if settings["claude"]:
        registered[CLAUDE_CLIENT] = ("Claude", CLAUDE_REDIRECT)
    if settings["custom_id"]:
        registered[settings["custom_id"]] = ("Custom MCP client", settings["custom_redirect"])
    return registered


def save_client_settings(settings):
    with write_grant() as db:
        previous = clients(client_settings(db))
        current = clients(settings)
        audience = settings["audience"]
        if audience == "owner":
            db.execute("DELETE FROM mcp_oauth_codes WHERE user_id IN (SELECT id FROM users WHERE role != 'owner')")
            db.execute("DELETE FROM mcp_oauth_grants WHERE user_id IN (SELECT id FROM users WHERE role != 'owner')")
        db.execute("""INSERT INTO global_settings(key,value) VALUES ('mcp_audience',?)
                      ON CONFLICT(key) DO UPDATE SET value=excluded.value""", (audience,))
        for client_id, registration in previous.items():
            if current.get(client_id) != registration:
                db.execute("DELETE FROM mcp_oauth_codes WHERE client_id=?", (client_id,))
                db.execute("DELETE FROM mcp_oauth_grants WHERE client_id=?", (client_id,))
        db.execute("""INSERT INTO global_settings(key,value) VALUES ('mcp_clients',?)
                      ON CONFLICT(key) DO UPDATE SET value=excluded.value""", (json.dumps({key: value for key, value in settings.items() if key != "audience"}),))


def issuer() -> str:
    value = os.getenv("NODECAST_PUBLIC_ORIGIN", "").rstrip("/")
    if os.getenv("NODECAST_MCP_OAUTH_ENABLED", "").lower() != "true":
        return ""
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return ""
    return value if not any((parsed.path, parsed.query, parsed.fragment)) else ""


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


@contextmanager
def write_grant():
    with closing(get_users_db()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def issue_code(*, user_id, client_id, resource, redirect_uri, challenge, scope):
    code = secrets.token_urlsafe(32)
    now = int(time.time())
    with write_grant() as db:
        settings = client_settings(db)
        client = clients(settings).get(client_id)
        user = db.execute("SELECT role, disabled FROM users WHERE id=?", (user_id,)).fetchone()
        if not client or client[1] != redirect_uri or not can_connect(dict(user) if user else None, settings):
            return None
        db.execute("DELETE FROM mcp_oauth_codes WHERE expires_at <= ?", (now,))
        inserted = db.execute("""INSERT INTO mcp_oauth_codes
            (code_hash, user_id, token_version, client_id, resource, redirect_uri, challenge, scope, expires_at)
            SELECT ?, id, token_version, ?, ?, ?, ?, ?, ? FROM users
            WHERE id=?""",
            (digest(code), client_id, resource, redirect_uri, challenge, scope, now + 300, user_id))
    return code if inserted.rowcount == 1 else None


def exchange(*, grant_type, client_id, resource, secret, verifier="", redirect_uri="", scope=""):
    now = int(time.time())
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32)
    with write_grant() as db:
        settings = client_settings(db)
        if client_id not in clients(settings):
            return None
        if grant_type == "authorization_code":
            row = db.execute("""SELECT * FROM mcp_oauth_codes
                WHERE code_hash=? AND client_id=? AND resource=? AND redirect_uri=? AND expires_at>?""",
                (digest(secret), client_id, resource, redirect_uri, now)).fetchone()
            expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
            if not row or not secrets.compare_digest(expected, row["challenge"]):
                return None
        else:
            row = db.execute("""SELECT * FROM mcp_oauth_grants
                WHERE refresh_hash=? AND client_id=? AND resource=? AND refresh_expires_at>?""",
                (digest(secret), client_id, resource, now)).fetchone()
            if not row:
                return None
        user = db.execute("SELECT role, disabled, token_version FROM users WHERE id=?", (row["user_id"],)).fetchone()
        if not user or not can_connect(dict(user), settings) or user["token_version"] != row["token_version"]:
            return None
        granted = set(row["scope"].split())
        requested = set(scope.split()) if scope else granted
        if not requested or not requested <= granted:
            return None
        scope = " ".join(sorted(requested))
        if grant_type == "authorization_code":
            db.execute("DELETE FROM mcp_oauth_codes WHERE code_hash=?", (row["code_hash"],))
        else:
            db.execute("DELETE FROM mcp_oauth_grants WHERE refresh_hash=?", (row["refresh_hash"],))
        db.execute("DELETE FROM mcp_oauth_grants WHERE refresh_expires_at<=?", (now,))
        db.execute("""INSERT INTO mcp_oauth_grants
            (access_hash, refresh_hash, user_id, token_version, client_id, resource, scope, access_expires_at, refresh_expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (digest(access), digest(refresh), row["user_id"], row["token_version"], client_id, resource,
             scope, now + ACCESS_SECONDS, now + REFRESH_SECONDS))
    return {"access_token": access, "refresh_token": refresh, "token_type": "Bearer",
            "expires_in": ACCESS_SECONDS, "scope": scope}


def get_grant(access_token: str, resource: str):
    with closing(get_users_db()) as db:
        row = db.execute("""SELECT g.user_id, g.scope, g.client_id, u.role, u.disabled FROM mcp_oauth_grants g JOIN users u ON g.user_id=u.id
            WHERE g.access_hash=? AND g.resource=? AND g.access_expires_at>?
            AND u.token_version=g.token_version""",
            (digest(access_token), resource, int(time.time()))).fetchone()
        settings = client_settings(db)
        if row and can_connect(dict(row), settings) and row["client_id"] in clients(settings):
            return {"user_id": row["user_id"], "scope": row["scope"]}
    return None


def revoke_connections(user_id: str):
    with write_grant() as db:
        db.execute("DELETE FROM mcp_oauth_grants WHERE user_id=?", (user_id,))
        db.execute("DELETE FROM mcp_oauth_codes WHERE user_id=?", (user_id,))
