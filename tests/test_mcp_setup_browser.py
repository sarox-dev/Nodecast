"""Browser checks for first-run accounts and MCP setup."""
import socket
import threading
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api")
import uvicorn

from app import main
from app.services import database, setup_security


@pytest.fixture
def installation(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(database, "USERS_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(database, "USERS_DATA_DIR", tmp_path / "users")
    monkeypatch.setattr(setup_security, "CONTENTS_DIR", tmp_path)
    monkeypatch.setattr(main, "start_auto_processor", lambda: None)
    monkeypatch.setenv("NODECAST_BIND_HOST", "127.0.0.1")
    monkeypatch.setenv("NODECAST_MCP_OAUTH_ENABLED", "true")
    monkeypatch.setenv("NODECAST_PUBLIC_ORIGIN", "https://nodecast.example")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(main.app, log_level="error"))
        thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 8
            while not server.started and time.monotonic() < deadline:
                time.sleep(.025)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=8)


@pytest.mark.parametrize("mode, width", [("solo", 390), ("shared", 1280)])
def test_first_run_and_mcp_settings(installation, mode, width):
    with playwright.sync_playwright() as runner, runner.chromium.launch() as browser:
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.goto(installation)
        page.get_by_role("radio", name="Only me" if mode == "solo" else "Multiple people").check()
        page.get_by_label("Username").fill("test-owner")
        page.get_by_label("Password", exact=True).fill("Synthetic browser passphrase 39")
        page.get_by_label("Installation setup code").fill(setup_security.setup_token())
        page.get_by_role("button", name="Create account").click()
        page.wait_for_url("**/recovery/setup")
        owner = database.get_user_by_username("test-owner")
        assert database.has_library(owner) == (mode == "solo")
        assert database.get_account_mode() == mode

        # Completing recovery itself has dedicated coverage.
        with database.get_users_db() as db:
            db.execute("UPDATE users SET recovery_setup_complete=1 WHERE id=?", (owner["id"],))
        page.goto(installation)
        page.wait_for_url(installation + ("/" if mode == "solo" else "/admin"))
        page.goto(installation + "/mcp/setup")
        playwright.expect(page.get_by_role("heading", name="MCP connections")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if mode == "solo":
            playwright.expect(page.get_by_text("This installation is local")).to_be_visible()
            assert page.request.get(installation + "/.well-known/oauth-authorization-server").status == 404
        else:
            page.get_by_text("Cloudflare Tunnel", exact=True).click()
            playwright.expect(page.get_by_text("Create a named tunnel", exact=False)).to_be_visible()
            page.get_by_role("checkbox", name="Claude").check()
            page.get_by_role("button", name="Save allowed clients").click()
            playwright.expect(page.get_by_role("status").filter(has_text="Allowed clients saved")).to_be_visible()

            member = page.request.post(installation + "/api/admin/users", data={
                "username": "test-member", "password": "Synthetic member passphrase 39",
            })
            assert member.ok
            reader = browser.new_page(viewport={"width": 390, "height": 850},
                                      permissions=["clipboard-read", "clipboard-write"])
            reader.goto(installation + "/mcp/setup")
            reader.get_by_label("Username").fill("test-member")
            reader.get_by_label("Password", exact=True).fill("Synthetic member passphrase 39")
            reader.get_by_role("button", name="Sign in", exact=True).click()
            reader.wait_for_url("**/mcp/setup")
            assert reader.locator("#mcp-url").input_value() == "https://nodecast.example/mcp"
            reader.get_by_role("button", name="Copy", exact=True).first.click()
            playwright.expect(reader.get_by_role("status")).to_have_text("Copied to clipboard.")
            assert reader.evaluate("navigator.clipboard.readText()") == "https://nodecast.example/mcp"
            assert reader.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert reader.request.post(installation + "/mcp/setup/clients",
                                       headers={"Origin": installation}, form={}).status == 403
