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


@pytest.mark.parametrize("width", [390, 1280])
def test_first_run_and_mcp_settings(installation, width):
    with playwright.sync_playwright() as runner, runner.chromium.launch() as browser:
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.goto(installation)
        playwright.expect(page.get_by_text("Create your owner account")).to_be_visible()
        assert page.get_by_role("radio").count() == 0
        page.get_by_label("Username").fill("test-owner")
        page.get_by_label("Password", exact=True).fill("Synthetic browser passphrase 39")
        page.get_by_label("Installation setup code").fill(setup_security.setup_token())
        page.get_by_role("button", name="Create account").click()
        page.wait_for_url("**/recovery/setup")
        owner = database.get_user_by_username("test-owner")
        assert database.has_library(owner)
        with database.get_users_db() as db:
            db.execute("UPDATE users SET recovery_setup_complete=1 WHERE id=?", (owner["id"],))
        page.goto(installation)
        page.wait_for_url(installation + "/")
        page.goto(installation + "/mcp/setup")
        assert page.locator("#mcp-url").input_value() == "https://nodecast.example/mcp"
        assert page.locator("#mcp-audience").input_value() == "owner"
        tailscale = page.get_by_role("button", name="Tailscale Funnel")
        cloudflare = page.get_by_role("button", name="Cloudflare Tunnel")
        tailscale.click()
        playwright.expect(tailscale).to_have_attribute("aria-expanded", "true")
        playwright.expect(page.locator("#tailscale-guide")).to_contain_text("tailscale funnel --bg")
        cloudflare.click()
        playwright.expect(tailscale).to_have_attribute("aria-expanded", "false")
        playwright.expect(page.locator("#tailscale-guide")).to_be_hidden()
        playwright.expect(page.locator("#cloudflare-guide")).to_be_visible()
        cloudflare.click()
        playwright.expect(page.locator("#cloudflare-guide")).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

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
        playwright.expect(reader.get_by_text("Connection unavailable")).to_be_visible()

        page.get_by_label("Who can connect?").select_option("everyone")
        page.get_by_role("checkbox", name="Claude").check()
        page.get_by_role("button", name="Save MCP settings").click()
        playwright.expect(page.get_by_role("status").filter(has_text="MCP settings saved")).to_be_visible()
        reader.reload()
        assert reader.locator("#mcp-url").input_value() == "https://nodecast.example/mcp"
        reader.get_by_role("button", name="Copy", exact=True).first.click()
        playwright.expect(reader.get_by_role("status")).to_have_text("Copied to clipboard.")
        assert reader.evaluate("navigator.clipboard.readText()") == "https://nodecast.example/mcp"
        assert reader.request.post(installation + "/mcp/setup/clients",
                                   headers={"Origin": installation}, form={}).status == 403
