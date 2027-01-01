from app.services import database, mcp_oauth


def test_existing_installation_can_add_members_after_owner_library(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    monkeypatch.setenv("NODECAST_ACCOUNT_MODE", "personal")
    database.set_global_setting("account_mode", "solo")
    owner = database.create_user_in_db("existing-owner", "hash", role="owner")
    member = database.create_user_in_db("added-member", "hash")
    assert database.has_library(database.get_user_by_id(owner))
    assert database.has_library(database.get_user_by_id(member))
    assert mcp_oauth.client_settings()["audience"] == "owner"
    database.set_global_setting("account_mode", "shared")
    assert mcp_oauth.client_settings()["audience"] == "everyone"


def test_new_owner_has_mcp_access_without_opening_it_to_members(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    owner = database.create_registered_user("owner", "hash", owner=True)
    member = database.create_user_in_db("member", "hash")
    settings = mcp_oauth.client_settings()
    assert settings["audience"] == "owner"
    assert mcp_oauth.can_connect(database.get_user_by_id(owner), settings)
    assert not mcp_oauth.can_connect(database.get_user_by_id(member), settings)
