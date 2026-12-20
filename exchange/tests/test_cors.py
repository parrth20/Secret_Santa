"""Only the allowed frontend origin gets CORS headers; preflights skip login."""
from django.test import TestCase, override_settings

FRONTEND = "https://main.example.amplifyapp.com"


@override_settings(CORS_ALLOWED_ORIGINS=[FRONTEND])
class CorsTests(TestCase):
    def test_preflight_from_frontend_is_allowed_without_login(self):
        r = self.client.options("/api/groups", HTTP_ORIGIN=FRONTEND,
                                HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(r["Access-Control-Allow-Origin"], FRONTEND)
        self.assertIn("Authorization", r["Access-Control-Allow-Headers"])

    def test_normal_request_gets_header_but_still_needs_login(self):
        r = self.client.get("/api/groups", HTTP_ORIGIN=FRONTEND)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r["Access-Control-Allow-Origin"], FRONTEND)

    def test_other_sites_get_no_cors_header(self):
        r = self.client.options("/api/groups", HTTP_ORIGIN="https://evil.example")
        self.assertNotIn("Access-Control-Allow-Origin", r)
