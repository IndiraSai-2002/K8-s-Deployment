import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.app import create_server, get_app_info, record_visit, render_page


class AppUnitTests(unittest.TestCase):
    def test_environment_configuration_is_loaded(self):
        with patch.dict(
            os.environ,
            {"APP_TITLE": "Configured title", "APP_VERSION": "9.0.0"},
        ):
            info = get_app_info()
        self.assertEqual(info["title"], "Configured title")
        self.assertEqual(info["version"], "9.0.0")

    def test_visit_is_written_to_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            info = {"podName": "test-pod"}
            self.assertEqual(record_visit(info, directory), 1)
            self.assertEqual(record_visit(info, directory), 2)
            self.assertTrue((Path(directory) / "visits.log").exists())

    def test_page_escapes_configuration(self):
        info = {
            "title": "<script>",
            "message": "safe",
            "version": "1",
            "supportEmail": "test@example.com",
            "podName": "pod",
            "namespace": "test",
        }
        page = render_page(info, 1)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)


class AppIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_health_endpoint(self):
        with urllib.request.urlopen(f"{self.base_url}/healthz") as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.load(response), {"status": "ok"})

    def test_unknown_route_returns_404(self):
        with self.assertRaises(urllib.error.HTTPError) as context:
            urllib.request.urlopen(f"{self.base_url}/missing")
        self.assertEqual(context.exception.code, 404)
        context.exception.close()


if __name__ == "__main__":
    unittest.main()
