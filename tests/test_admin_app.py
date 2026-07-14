import unittest
from unittest.mock import patch

from starlette.testclient import TestClient

from app.main import create_app


class AdminAppTest(unittest.TestCase):
    def test_root_redirects_to_admin_and_admin_serves_vue_spa(self) -> None:
        client = TestClient(create_app())

        root = client.get("/", follow_redirects=False, headers={"host": "127.0.0.1:8000"})
        self.assertEqual(root.status_code, 307)
        self.assertEqual(root.headers["location"], "/admin")

        admin = client.get("/admin", headers={"host": "127.0.0.1:8000"})
        self.assertEqual(admin.status_code, 200)
        self.assertIn('<div id="app"></div>', admin.text)
        self.assertIn('type="module"', admin.text)
        self.assertIn("/admin-vue/assets/", admin.text)
        self.assertIn("物流企微后台 Vue", admin.text)

    def test_dispatch_map_route_is_available_from_full_app(self) -> None:
        client = TestClient(create_app())

        response = client.get("/api/admin/dispatch-map", headers={"host": "127.0.0.1:8000"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("points", payload)
        self.assertIn("lines", payload)
        self.assertEqual(payload["mode"], "matches")
        self.assertIn("amap_js_key_configured", payload)

        cargo = client.get(
            "/api/admin/dispatch-map?mode=cargo", headers={"host": "127.0.0.1:8000"}
        )
        self.assertEqual(cargo.status_code, 200)
        self.assertEqual(cargo.json()["mode"], "cargo")

        drivers = client.get(
            "/api/admin/dispatch-map?mode=drivers", headers={"host": "127.0.0.1:8000"}
        )
        self.assertEqual(drivers.status_code, 200)
        self.assertEqual(drivers.json()["mode"], "drivers")

    def test_map_config_route_reports_domain_and_amap_keys(self) -> None:
        client = TestClient(create_app())

        response = client.get("/api/admin/map/config", headers={"host": "127.0.0.1:8000"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["status"], {"ready", "warning", "missing"})
        self.assertIn("callback_url", payload)
        self.assertIn("items", payload)
        keys = {item["key"] for item in payload["items"]}
        self.assertIn("amap_web_key", keys)
        self.assertIn("amap_js_key", keys)
        self.assertIn("public_base_url", keys)

    def test_map_config_route_ready_when_public_domain_and_amap_keys_exist(self) -> None:
        client = TestClient(create_app())

        with patch("app.api.routes.admin.settings.public_base_url", "https://wecom.gpt-bus.xyz"):
            with patch("app.api.routes.admin.settings.amap_web_key", "web-key"):
                with patch("app.api.routes.admin.settings.amap_js_key", "js-key"):
                    with patch("app.api.routes.admin.settings.amap_security_js_code", "sec"):
                        response = client.get(
                            "/api/admin/map/config",
                            headers={
                                "host": "127.0.0.1:8000",
                                "x-forwarded-proto": "https",
                                "x-forwarded-host": "wecom.gpt-bus.xyz",
                            },
                        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(payload["callback_url"], "https://wecom.gpt-bus.xyz/api/wecom/callback")
        self.assertTrue(payload["amap_web_key_configured"])
        self.assertTrue(payload["amap_js_key_configured"])
        self.assertTrue(payload["amap_security_js_code_configured"])

    def test_project_health_route_lists_gaps_and_next_actions(self) -> None:
        client = TestClient(create_app())

        response = client.get("/api/admin/project-health", headers={"host": "127.0.0.1:8000"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("completion_score", payload)
        self.assertGreaterEqual(payload["completion_score"], 0)
        self.assertIn("items", payload)
        self.assertIn("next_actions", payload)
        keys = {item["key"] for item in payload["items"]}
        self.assertIn("wecom_config", keys)
        self.assertIn("attachments", keys)
        self.assertIn("security", keys)

    def test_runtime_health_route_reports_core_dependencies(self) -> None:
        client = TestClient(create_app())

        response = client.get("/api/admin/runtime-health", headers={"host": "127.0.0.1:8000"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["status"], {"ready", "warning", "down"})
        self.assertIn("items", payload)
        keys = {item["key"] for item in payload["items"]}
        self.assertIn("database", keys)
        self.assertIn("redis", keys)
        self.assertIn("celery_worker", keys)
        self.assertIn("wecom_sync", keys)
        for item in payload["items"]:
            self.assertIn("next_step", item)
            self.assertIn("command", item)

    def test_alerts_route_reports_operational_alerts(self) -> None:
        client = TestClient(create_app())

        response = client.get("/api/admin/alerts", headers={"host": "127.0.0.1:8000"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["status"], {"ready", "warning", "critical"})
        self.assertIn("items", payload)
        self.assertGreaterEqual(len(payload["items"]), 1)
        first = payload["items"][0]
        self.assertIn("severity", first)
        self.assertIn("source", first)
        self.assertIn("next_step", first)

    def test_message_parser_debug_route_returns_classification(self) -> None:
        client = TestClient(create_app())

        response = client.post(
            "/api/admin/message-parser/debug",
            json={"text": "临汾到郑州 10吨钢卷 明天装车"},
            headers={"host": "127.0.0.1:8000"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["classification"], "cargo")
        self.assertEqual(payload["parsed_result"]["from_city"], "临汾")
        self.assertEqual(payload["parsed_result"]["to_city"], "郑州")
        self.assertEqual(payload["parsed_result"]["goods_name"], "钢卷")
        self.assertEqual(payload["parsed_result"]["weight_ton"], 10.0)
