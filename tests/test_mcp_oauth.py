import base64
import hashlib

from app.services import database, mcp_oauth


def test_grant_is_bound_to_library_and_resource(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    users = database.get_users_db()
    try:
        users.executemany("INSERT INTO users (id, username, password_hash, role) VALUES (?, ?, '', 'member')",
                          [("member-a", "alice"), ("member-b", "bob")])
        users.commit()
    finally:
        users.close()

    resource = "https://nodecast.example/mcp"
    verifier = "a" * 43
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    shared = {"client_id": mcp_oauth.CHATGPT_CLIENT, "resource": resource}
    code = mcp_oauth.issue_code(user_id="member-a", redirect_uri=mcp_oauth.CHATGPT_REDIRECT,
                                challenge=challenge, scope="nodecast:read", **shared)
    args = {"grant_type": "authorization_code", "secret": code,
            "redirect_uri": mcp_oauth.CHATGPT_REDIRECT, **shared}
    assert mcp_oauth.exchange(verifier="b" * 43, **args) is None
    tokens = mcp_oauth.exchange(verifier=verifier, **args)
    assert mcp_oauth.exchange(verifier=verifier, **args) is None

    token = tokens["access_token"]
    assert mcp_oauth.get_grant(token, resource) == {"user_id": "member-a", "scope": "nodecast:read"}
    assert mcp_oauth.get_grant(token, "https://other.example/mcp") is None
    mcp_oauth.revoke_connections("member-b")
    assert mcp_oauth.get_grant(token, resource) is not None

    refresh = {"grant_type": "refresh_token", "secret": tokens["refresh_token"], **shared}
    assert mcp_oauth.exchange(scope="nodecast:write", **refresh) is None
    rotated = mcp_oauth.exchange(**refresh)
    assert mcp_oauth.exchange(**refresh) is None
    assert mcp_oauth.get_grant(token, resource) is None
    mcp_oauth.revoke_connections("member-a")
    assert mcp_oauth.get_grant(rotated["access_token"], resource) is None
    assert mcp_oauth.exchange(**(refresh | {"secret": rotated["refresh_token"]})) is None
