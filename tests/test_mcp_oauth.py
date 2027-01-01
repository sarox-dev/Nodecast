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


    new_code = mcp_oauth.issue_code(user_id="member-a", redirect_uri=mcp_oauth.CHATGPT_REDIRECT,
                                   challenge=challenge, scope="nodecast:read", **shared)
    disabled = mcp_oauth.client_settings() | {"chatgpt": False}
    mcp_oauth.save_client_settings(disabled)
    mcp_oauth.save_client_settings(disabled | {"chatgpt": True})
    assert mcp_oauth.exchange(**(args | {"secret": new_code}), verifier=verifier) is None


def test_oauth_form_policy_preserves_same_origin_submission():
    from app.api.routes.mcp_oauth import page

    response = page("Connect to Nodecast", "<form method='post'></form>")
    assert response.headers["referrer-policy"] == "same-origin"
    assert "form-action 'self'" in response.headers["content-security-policy"]


def test_registered_client_callback_is_exact(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from starlette.datastructures import QueryParams
    import pytest
    from app.api.routes.mcp_oauth import authorization_params

    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    issuer = "https://nodecast.example"
    params = {
        "client_id": mcp_oauth.CLAUDE_CLIENT,
        "redirect_uri": mcp_oauth.CLAUDE_REDIRECT,
        "resource": issuer + "/mcp",
        "response_type": "code",
        "code_challenge_method": "S256",
        "code_challenge": "a" * 43,
        "state": "test",
    }
    with pytest.raises(HTTPException):
        authorization_params(QueryParams(params), issuer)

    database.set_global_setting("mcp_clients", '{"chatgpt":true,"claude":true,"custom_id":"","custom_redirect":""}')
    assert authorization_params(QueryParams(params), issuer)["redirect_uri"] == mcp_oauth.CLAUDE_REDIRECT
    for wrong_callback in (mcp_oauth.CHATGPT_REDIRECT, mcp_oauth.CLAUDE_REDIRECT + "?extra=1"):
        with pytest.raises(HTTPException):
            authorization_params(QueryParams(params | {"redirect_uri": wrong_callback}), issuer)


def test_owner_only_revokes_member_grants_and_preserves_owner_access(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    owner = database.create_registered_user("owner", "hash", owner=True)
    member = database.create_user_in_db("member", "hash")
    verifier = "a" * 43
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    options = dict(client_id=mcp_oauth.CHATGPT_CLIENT, redirect_uri=mcp_oauth.CHATGPT_REDIRECT,
                   resource="https://nodecast.example/mcp")
    settings = mcp_oauth.client_settings()

    def authorize(user_id):
        return mcp_oauth.issue_code(user_id=user_id, challenge=challenge, scope="nodecast:read", **options)

    def grant(user_id):
        return mcp_oauth.exchange(grant_type="authorization_code", secret=authorize(user_id),
                                  verifier=verifier, **options)

    assert authorize(member) is None
    owner_grant = grant(owner)
    mcp_oauth.save_client_settings(settings | {"audience": "everyone"})
    member_grant = grant(member)
    unredeemed = authorize(member)
    assert mcp_oauth.get_grant(member_grant["access_token"], options["resource"])["user_id"] == member

    mcp_oauth.save_client_settings(settings)
    assert mcp_oauth.get_grant(owner_grant["access_token"], options["resource"])["user_id"] == owner
    assert mcp_oauth.get_grant(member_grant["access_token"], options["resource"]) is None
    assert mcp_oauth.exchange(grant_type="refresh_token", secret=member_grant["refresh_token"], **options) is None
    mcp_oauth.save_client_settings(settings | {"audience": "everyone"})
    assert mcp_oauth.exchange(grant_type="authorization_code", secret=unredeemed, verifier=verifier, **options) is None
