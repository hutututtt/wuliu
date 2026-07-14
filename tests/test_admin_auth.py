import base64
import unittest

from fastapi import FastAPI
from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from app.api.routes.wecom import _safe_callback_event
from app.core import admin_auth


def basic_header(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return f"Basic {token}"


def make_test_client() -> TestClient:
    async def endpoint():
        return PlainTextResponse("ok")

    app = FastAPI()
    app.middleware("http")(admin_auth.admin_basic_auth_middleware)

    app.add_api_route("/admin", endpoint)
    app.add_api_route("/api/admin/customers", endpoint)
    app.add_api_route("/api/wecom/config/status", endpoint)
    app.add_api_route("/api/wecom/callback", endpoint)
    return TestClient(app)


class AdminAuthTest(unittest.TestCase):
    def test_wecom_callback_stays_public_but_admin_wecom_routes_are_protected(self) -> None:
        self.assertFalse(admin_auth._needs_auth("/api/wecom/callback"))
        self.assertTrue(admin_auth._needs_auth("/api/wecom/config/status"))
        self.assertTrue(admin_auth._needs_auth("/api/wecom/kf/sync"))
        self.assertTrue(admin_auth._needs_auth("/api/admin/customers"))
        self.assertTrue(admin_auth._needs_auth("/admin"))
        self.assertFalse(admin_auth._needs_auth("/health"))

    def test_basic_authorization_requires_exact_username_and_password(self) -> None:
        original_username = admin_auth.settings.admin_username
        original_password = admin_auth.settings.admin_password
        try:
            admin_auth.settings.admin_username = "admin"
            admin_auth.settings.admin_password = "secret"

            self.assertTrue(admin_auth._is_authorized(basic_header("admin", "secret")))
            self.assertFalse(admin_auth._is_authorized(basic_header("admin", "wrong")))
            self.assertFalse(admin_auth._is_authorized(basic_header("other", "secret")))
            self.assertFalse(admin_auth._is_authorized("Bearer secret"))
            self.assertFalse(admin_auth._is_authorized("Basic not-base64"))
        finally:
            admin_auth.settings.admin_username = original_username
            admin_auth.settings.admin_password = original_password

    def test_local_host_detection_allows_only_development_hosts(self) -> None:
        self.assertTrue(admin_auth._is_local_host("127.0.0.1:8000"))
        self.assertTrue(admin_auth._is_local_host("localhost:8000"))
        self.assertTrue(admin_auth._is_local_host("[::1]:8000"))
        self.assertFalse(admin_auth._is_local_host("wecom.gpt-bus.xyz"))
        self.assertFalse(admin_auth._is_local_host("example.com:443"))

    def test_public_admin_routes_fail_closed_when_password_is_missing(self) -> None:
        original_password = admin_auth.settings.admin_password
        try:
            admin_auth.settings.admin_password = ""
            client = make_test_client()

            local_response = client.get("/admin", headers={"host": "127.0.0.1:8000"})
            public_response = client.get("/admin", headers={"host": "wecom.gpt-bus.xyz"})
            public_wecom_response = client.get(
                "/api/wecom/config/status", headers={"host": "wecom.gpt-bus.xyz"}
            )
            callback_response = client.get(
                "/api/wecom/callback", headers={"host": "wecom.gpt-bus.xyz"}
            )

            self.assertEqual(local_response.status_code, 200)
            self.assertEqual(public_response.status_code, 503)
            self.assertEqual(public_wecom_response.status_code, 503)
            self.assertEqual(callback_response.status_code, 200)
        finally:
            admin_auth.settings.admin_password = original_password

    def test_public_admin_routes_require_basic_auth_when_password_is_configured(self) -> None:
        original_username = admin_auth.settings.admin_username
        original_password = admin_auth.settings.admin_password
        try:
            admin_auth.settings.admin_username = "admin"
            admin_auth.settings.admin_password = "secret"
            client = make_test_client()

            missing = client.get("/api/admin/customers", headers={"host": "wecom.gpt-bus.xyz"})
            wrong = client.get(
                "/api/admin/customers",
                headers={
                    "host": "wecom.gpt-bus.xyz",
                    "authorization": basic_header("admin", "wrong"),
                },
            )
            ok = client.get(
                "/api/admin/customers",
                headers={
                    "host": "wecom.gpt-bus.xyz",
                    "authorization": basic_header("admin", "secret"),
                },
            )

            self.assertEqual(missing.status_code, 401)
            self.assertEqual(wrong.status_code, 401)
            self.assertEqual(ok.status_code, 200)
        finally:
            admin_auth.settings.admin_username = original_username
            admin_auth.settings.admin_password = original_password

    def test_wecom_callback_event_status_is_sanitized(self) -> None:
        event = _safe_callback_event(
            {
                "Event": "kf_msg_or_event",
                "CreateTime": "1782131064",
                "Token": "sensitive-token",
                "OpenKfId": "wk_x",
                "FromUserName": "wm_x",
                "Encrypt": "encrypted-payload",
            }
        )

        self.assertEqual(event["event"], "kf_msg_or_event")
        self.assertEqual(event["open_kfid"], "wk_x")
        self.assertEqual(event["from_user"], "wm_x")
        self.assertNotIn("Token", event)
        self.assertNotIn("Encrypt", event)


if __name__ == "__main__":
    unittest.main()
