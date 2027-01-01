"""Persistent OAuth grants bound to one Nodecast Library and MCP resource."""
from contextlib import closing, contextmanager
import base64
import hashlib
import os
import secrets
import time
from urllib.parse import urlsplit

from app.services.database import get_users_db


CHATGPT_CLIENT = "https://chatgpt.com/oauth/client.json"
CHATGPT_REDIRECT = "https://chatgpt.com/connector_platform_oauth_redirect"
SCOPES = frozenset({"nodecast:read", "nodecast:write"})
ACCESS_SECONDS = 3600
REFRESH_SECONDS = 30 * 24 * 3600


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
        db.execute("DELETE FROM mcp_oauth_codes WHERE expires_at <= ?", (now,))
        inserted = db.execute("""INSERT INTO mcp_oauth_codes
            (code_hash, user_id, token_version, client_id, resource, redirect_uri, challenge, scope, expires_at)
            SELECT ?, id, token_version, ?, ?, ?, ?, ?, ? FROM users
            WHERE id=? AND role='member' AND disabled=0""",
            (digest(code), client_id, resource, redirect_uri, challenge, scope, now + 300, user_id))
    return code if inserted.rowcount == 1 else None


def exchange(*, grant_type, client_id, resource, secret, verifier="", redirect_uri="", scope=""):
    now = int(time.time())
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32)
    with write_grant() as db:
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
        if not user or user["role"] != "member" or user["disabled"] or user["token_version"] != row["token_version"]:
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
        row = db.execute("""SELECT g.user_id, g.scope FROM mcp_oauth_grants g JOIN users u ON g.user_id=u.id
            WHERE g.access_hash=? AND g.resource=? AND g.access_expires_at>?
            AND u.role='member' AND u.disabled=0 AND u.token_version=g.token_version""",
            (digest(access_token), resource, int(time.time()))).fetchone()
    return dict(row) if row else None


def revoke_connections(user_id: str):
    with write_grant() as db:
        db.execute("DELETE FROM mcp_oauth_grants WHERE user_id=?", (user_id,))
        db.execute("DELETE FROM mcp_oauth_codes WHERE user_id=?", (user_id,))
